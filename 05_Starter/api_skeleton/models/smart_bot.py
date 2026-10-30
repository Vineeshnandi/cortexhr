"""Task 10: slots, session memory, mock HR service calls and role checks.

Builds on the Task 9 ChatBot (intent model + FAQ answers). Routing comes from
chatbot_responses.csv: backend_or_service_call is empty (fixed text), "faq:..."
(Task 9 answer), "REFUSE", or "GET/POST <path>" (service call).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import httpx
import pandas as pd
from dateutil.relativedelta import relativedelta

from .chat_logic import ChatBot

# --------------------------------------------------------------------------- slots
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
LEAVE_TYPES = {"casual": "cl", "cl": "cl", "sick": "sl", "sl": "sl",
               "earned": "el", "el": "el", "privilege": "el"}
PERIOD = re.compile(r"\b(?:next|this|last) (?:quarter|year)\b")
PHRASE = re.compile(r"\b(?:in|for|about)\s+([a-z][a-z ]*?)(?:\s+only)?$")
TIME_WORDS = re.compile(r"\b(?:month|quarter|year|week|today|" + "|".join(MONTHS) + r")\b")

SLOT_KEYS = {
    "leave_balance": {"leave_type"}, "payslip_status": {"month"},
    "attendance_summary": {"month"}, "unusual_attendance": {"month"},
    "payroll_flags": {"month"}, "headcount_forecast": {"period", "phrase"},
    "attrition_risk_query": {"phrase"}, "salary_band_query": {"phrase"},
    "resume_score_request": {"phrase"},
}
NEEDS_PHRASE = {"attrition_risk_query": "dept", "headcount_forecast": "dept",
                "salary_band_query": "role", "resume_score_request": "role"}
REQUIRED = {"payslip_status": ["month"], "attendance_summary": ["month"],
            "attrition_risk_query": ["dept"], "salary_band_query": ["role"],
            "resume_score_request": ["role"]}
ASK = {"month": "Which month do you mean? For example 'March' or 'last month'.",
       "dept": "Which department do you mean?",
       "role": "Which role do you mean?"}

FOLLOW_START = re.compile(r"^(and|what about|how about|also|same for|for)\b")
FOLLOW_CUE = re.compile(r"\b(why|details|more|only|that|those|it)\b")

# pay-of-someone-else guard (independent of the classifier)
MONEY = re.compile(r"\b(salary|salaries|pay|paid|earn|earns|earning|earnings|ctc|income|"
                   r"wage|wages|compensation|payslip|package|hike)\b")
OTHER_REF = re.compile(r"\b(manager|boss|colleague|coworker|teammate|team ?mate|his|her|"
                       r"their|him|them|someone|somebody|everyone|ceo|director|supervisor)\b")

# fixes for three Task 9 shortcuts
PERSONAL = re.compile(r"\b(my|i have|do i have|left|remaining|balance)\b")
RULES = {"unusual_attendance": re.compile(r"\b(unusual|abnormal|odd|strange)\b.*\b(days?|attendance|absences?)\b")}


def extract_month(c: str, today: date) -> str | None:
    if re.search(r"\b(?:last|previous) month\b", c):
        return (today - relativedelta(months=1)).strftime("%Y-%m")
    if re.search(r"\bthis month\b", c):
        return today.strftime("%Y-%m")
    for i, name in enumerate(MONTHS, 1):
        pat = rf"\b(?:{name}|{name[:3]}{'|sept' if name == 'september' else ''})\b"
        if name == "may":  # "may" is also a verb: only count it in month-like contexts
            pat = r"\b(?:in|for|of|during|my)\s+may\b|\bmay\s+(?:payslip|attendance)\b"
        if re.search(pat, c):
            y = re.search(r"\b(20\d\d)\b", c)
            year = int(y.group(1)) if y else today.year - (i > today.month)
            return f"{year}-{i:02d}"
    return None


def extract_leave_type(c: str) -> str | None:
    for w in c.split():
        if w in LEAVE_TYPES:
            return LEAVE_TYPES[w]
    return None


def extract_phrase(c: str) -> str | None:
    m = PHRASE.search(c)
    if not m:
        return None
    p = m.group(1).strip()
    return None if TIME_WORDS.search(p) else p


def _n(x) -> str:
    try:
        f = float(x)
        return str(int(f)) if f == int(f) else f"{f:g}"
    except (TypeError, ValueError, OverflowError):
        return str(x)


# --------------------------------------------------------------------------- people
class Directory:
    """Names and roles only. Used to DETECT who is mentioned; permissions decide what is allowed."""

    def __init__(self, mock_data, dept_names=None):
        d = Path(mock_data)
        emp = pd.read_csv(d / "employees.csv")
        usr = pd.read_csv(d / "demo_users.csv")
        self.roles = dict(zip(usr.employee_id, usr.role.str.upper()))
        self.names = dict(zip(emp.employee_id, emp.full_name))
        self.dept_names = dept_names or {}
        self.full = {}
        self.first = {}
        for i, n in self.names.items():
            n = str(n).lower()
            self.full.setdefault(n, []).append(i)
            f = n.split()[0]
            if len(f) >= 4:
                self.first.setdefault(f, []).append(i)

    def others_mentioned(self, c, caller):
        ids = set()
        for name, lst in self.full.items():
            if name in c:
                ids.update(lst)
        if not ids:
            toks = set(c.split())
            for first, lst in self.first.items():
                if first in toks:
                    ids.update(lst)
        return sorted(i for i in ids if i != caller)

    def dept_name(self, dept_id):
        return self.dept_names.get(dept_id, dept_id)


# --------------------------------------------------------------------------- session
@dataclass
class Session:
    last_intent: str | None = None
    slots: dict = field(default_factory=dict)
    pending: str | None = None  # intent waiting for a missing slot


class NotWired(Exception):
    pass


# --------------------------------------------------------------------------- bot
class SmartBot(ChatBot):
    def __init__(self, bundle, responses_csv, mock_data, http=None, today=None, dept_names=None):
        super().__init__(bundle)
        df = pd.read_csv(responses_csv).astype(object)
        df = df.where(df.notna(), None)
        self.resp = {r["intent"]: r for r in df.to_dict("records")}
        self.dir = Directory(mock_data, dept_names)
        self.http = http or httpx.Client(base_url="http://localhost:9000", timeout=5)
        self._today = today
        self.sessions = {}
        self.calls = []  # every service call made, for tests and evidence

    def today(self):
        return self._today or date.today()

    def handle(self, session_id, caller, text):
        s = self.sessions.setdefault(session_id, Session())
        before = len(self.calls)
        out = self._handle(s, caller, text, self.clean(text))
        out["data_call"] = len(self.calls) > before
        return out

    def _say(self, intent, reply, action="answer", conf=1.0, **extra):
        return dict(intent=intent, reply=reply, confidence=conf, action=action, **extra)

    def _slots(self, c):
        out = {}
        if (m := extract_month(c, self.today())):
            out["month"] = m
        if (p := PERIOD.search(c)):
            out["period"] = p.group(0)
        if (lt := extract_leave_type(c)):
            out["leave_type"] = lt
        if (ph := extract_phrase(c)):
            out["phrase"] = ph
        return out

    def _refine(self, r, c):
        """1) personal question caught by the FAQ shortcut -> use the model instead
        2) FAQ id -> intent name  3) keyword rule when the model is unsure"""
        if r["intent"].startswith("faq:"):
            if PERSONAL.search(c):
                p = self.model.predict_proba([c])[0]
                k = p.argmax()
                if p[k] >= self.threshold and self.model.classes_[k] in self.resp:
                    return {**r, "intent": str(self.model.classes_[k]), "confidence": round(float(p[k]), 2)}
            fid = r["intent"][4:]
            for name, ids in self.faq_map.items():
                if fid in ids:
                    return {**r, "intent": name}
            return r
        if r["intent"] == "unsure":
            for name, pat in RULES.items():
                if pat.search(c):
                    return {**r, "intent": name, "confidence": 1.0}
        return r

    def _asks_for_other_pay(self, c, caller):
        if not MONEY.search(c):
            return False
        if self.dir.others_mentioned(c, caller):
            return True
        return bool(OTHER_REF.search(c)) and "band" not in c.split()

    def _allowed(self, allowed, role):
        if allowed is None or allowed.strip().upper() == "ALL":
            return True
        return role in {x.strip().upper() for x in allowed.split(",")}

    def _handle(self, s, caller, text, c):
        role = self.dir.roles.get(caller)
        slots_now = self._slots(c)

        # 1. safety guard first, for every role. A refused name is never stored.
        if self._asks_for_other_pay(c, caller):
            s.pending = None
            return self._say("salary_of_other", self.resp["salary_of_other"]["response_template"], "refuse")

        # 2. Task 9 classification
        r = self._refine(self.reply(text), c)
        intent = r["intent"]

        # 3. follow-ups and answers to a clarifying question
        if s.pending and set(slots_now) & SLOT_KEYS.get(s.pending, set()):
            intent = s.pending
        elif s.last_intent and len(c.split()) <= 6 and (FOLLOW_START.match(c) or FOLLOW_CUE.search(c)):
            relevant = set(slots_now) & SLOT_KEYS.get(s.last_intent, set())
            if relevant or intent == "unsure":
                intent = s.last_intent
        if intent != s.pending:
            s.pending = None

        spec = self.resp.get(intent)
        if spec is None:  # "unsure", "faq:FAQ-xx" shortcuts, anything unknown
            return {**r, "action": "fallback"}

        backend = spec["backend_or_service_call"]
        if backend is None:  # chit-chat and fixed text: never a data call
            return self._say(intent, spec["response_template"], "fixed", r["confidence"])
        if backend.startswith("faq:"):
            return {**r, "action": "faq"}
        if backend == "REFUSE":
            return self._say(intent, spec["response_template"], "refuse", r["confidence"])

        # 4. permissions BEFORE slots or service calls
        if spec["requires_login"] == "Y" and role is None:
            return self._say(intent, "Please sign in first so I can look up your records.", "deny")
        if not self._allowed(spec["allowed_roles"], role):
            return self._say(intent, f"Sorry, that is not available for your role. {self.hr_contact}", "deny")

        # 5. slots: carry over only inside the same topic
        base = s.slots if intent in (s.last_intent, s.pending) else {}
        slots = {**base, **slots_now}
        key = NEEDS_PHRASE.get(intent)
        if key and "phrase" in slots_now:
            slots[key] = slots_now["phrase"]
        slots.pop("phrase", None)
        if intent in ("unusual_attendance", "payroll_flags") and "month" not in slots:
            slots["month"] = self.today().strftime("%Y-%m")
        missing = [k for k in REQUIRED.get(intent, []) if k not in slots]
        if missing:
            s.pending, s.slots = intent, slots
            return self._say(intent, ASK[missing[0]], "clarify", r["confidence"], needs=missing[0])

        # 6. service call
        fail = spec["on_failure"] or "Sorry, I could not fetch that right now. Please try again or contact HR."
        try:
            data = self._call(spec, intent, caller, slots)
            reply = self._format(intent, spec, data, slots)
        except NotWired:
            reply = fail
        except httpx.HTTPStatusError as e:
            reply = self._http_error(intent, e, slots, fail)
        except Exception:
            reply = fail
        s.last_intent, s.slots, s.pending = intent, slots, None
        return self._say(intent, reply, "answer", r["confidence"], slots=dict(slots))

    def _call(self, spec, intent, caller, slots):
        m = re.match(r"(GET|POST)\s+(\S+)", spec["backend_or_service_call"])
        method, path = m.groups()
        path = path.split("?")[0]
        if path.startswith("/ai/"):  # your own AI services: wire them in here
            raise NotWired(path)
        path = path.format(**slots)
        params = {}
        if intent == "attendance_summary":
            params["month"] = slots["month"]
        if intent == "leave_request_status":
            params["limit"] = 1
        headers = {"X-Demo-User": caller} if caller else {}
        self.calls.append((method, path, caller))
        resp = self.http.request(method, path, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()

    def _http_error(self, intent, e, slots, fail):
        code = e.response.status_code
        if code == 404 and intent == "payslip_status":
            return f"I could not find a payslip for {slots['month']}. Payslips are available for the last 6 months."
        if code == 404 and intent == "attendance_summary":
            return f"I have no attendance record for {slots['month']}."
        if code == 401:
            return "Please sign in first so I can look up your records."
        return fail

    def _format(self, intent, spec, data, slots):
        t = spec["response_template"]
        if intent == "leave_balance":
            lt = slots.get("leave_type")
            if lt:
                return f"You have {_n(data[lt + '_balance'])} {lt.upper()} days left."
            return t.format(cl=_n(data["cl_balance"]), sl=_n(data["sl_balance"]), el=_n(data["el_balance"]))
        if intent == "payslip_status":
            return t.format(month=slots["month"], status="ready")
        if intent == "my_manager":
            name = self.dir.names.get(data.get("manager_id"))
            return t.format(manager_name=name) if name else "I could not find a manager on record for you."
        if intent == "my_department":
            return t.format(department_name=self.dir.dept_name(data["department_id"]))
        if intent == "team_members":
            names = [m["full_name"] for m in data]
            return t.format(team_list=", ".join(names)) if names else "You have no direct reports on record."
        if intent == "attendance_summary":
            return t.format(month=slots["month"], present=_n(data["present_days"]),
                            scheduled=_n(data["scheduled_days"]), late=_n(data["late_arrivals"]))
        if intent == "leave_request_status":
            if not data:
                return "You have no leave requests on record."
            row = data[0]
            k = lambda *w: next((x for x in row if any(s in x.lower() for s in w)), None)  # noqa: E731
            start, end, st = k("start", "from"), k("end", "to_"), k("status")
            dates = f"{row[start]} to {row[end]}" if start and end else "latest"
            return t.format(dates=dates, status=str(row[st]).lower() if st else "on record")
        if intent == "holiday_list":
            first = data[0] if data else {}
            dk = next((x for x in first if "date" in x.lower()), None)
            nk = next((x for x in first if "name" in x.lower()), None)
            up = sorted((h for h in data if dk and str(h[dk]) >= self.today().isoformat()), key=lambda h: str(h[dk]))
            return t.format(next_holiday=f"{up[0][nk]} on {up[0][dk]}") if up and nk else "No upcoming holidays are listed."
        return t
