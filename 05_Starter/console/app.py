"""CortexHR Insights Console: a simple front end for the live CortexHR API.
Settings (environment variables, or Streamlit secrets): CORTEXHR_API_URL and CORTEXHR_API_KEY.
The key stays on the server that runs this app. It is never sent to the visitor's browser."""
import json
import os
import traceback
import uuid
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="CortexHR Insights Console", layout="wide")
SAMPLES = json.loads((Path(__file__).resolve().parent / "sample_data.json").read_text(encoding="utf-8"))


def setting(name):
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        return str(st.secrets[name]).strip()
    except Exception:
        return ""


API_URL = setting("CORTEXHR_API_URL").rstrip("/")
API_KEY = setting("CORTEXHR_API_KEY")


def friendly_422(detail):
    try:
        parts = [" > ".join(str(x) for x in e["loc"][1:]) + ": " + e["msg"] for e in detail[:3]]
        return "Please check your input. " + "; ".join(parts)
    except Exception:
        return "Please check your input: one of the values is not valid."


def call_api(method, path, payload=None):
    """Returns (data, error_message). It never raises: the console shows a friendly message instead."""
    if not API_URL:
        return None, "The console is not connected to the CortexHR service yet (the service address is not set)."
    headers = {"X-API-Key": API_KEY} if API_KEY else {}
    response, problem = None, ""
    for _ in range(2):                                   # one retry: a free host may be waking up
        try:
            response = requests.request(method, API_URL + path, json=payload, headers=headers, timeout=45)
            break
        except requests.exceptions.Timeout:
            problem = "The service is taking a long time to answer. It may be waking up from sleep: please wait a minute and try again."
        except requests.exceptions.ConnectionError:
            problem = "Could not reach the CortexHR service. Please check your internet connection and try again in a minute."
        except Exception:
            problem = "Something unexpected went wrong while contacting the service."
    if response is None:
        return None, problem
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code == 200:
        return body, None
    detail = body.get("detail") if isinstance(body, dict) else None
    if response.status_code == 401:
        msg = "The console is not allowed to use the service right now. Please tell the administrator."
    elif response.status_code == 404:
        msg = "Not found: " + detail if isinstance(detail, str) else "Not found. Please check the ID and try again."
    elif response.status_code == 422:
        msg = friendly_422(detail) if isinstance(detail, list) else "Please check your input and try again."
    else:
        msg = "The service had a problem (code " + str(response.status_code) + "). Please try again later."
    return None, msg


def review_label(note=""):
    st.warning(("**AI-generated, for human review.** " + note).strip())


def number(label, key, value, lo, hi, step):
    if isinstance(step, int):
        value = int(value)
    else:
        value = float(value)
    return st.number_input(label, min_value=lo, max_value=hi, value=value, step=step, key=key)


ATT_FIELDS = [("scheduled_days", 0, 31, 1), ("present_days", 0, 31, 1), ("wfh_days", 0, 31, 1),
              ("late_arrivals", 0, 31, 1), ("avg_hours_worked", 0.0, 24.0, 0.5), ("overtime_hours", 0.0, 200.0, 0.5)]
PAY_FIELDS = [("monthly_fixed_gross", 0.0, None, 100.0), ("payable_days", 0.0, 31.0, 1.0), ("lop_days", 0.0, 31.0, 1.0),
              ("overtime_hours_paid", 0.0, 200.0, 1.0), ("overtime_pay", 0.0, None, 100.0), ("variable_pay", 0.0, None, 100.0),
              ("gross_pay", 0.0, None, 100.0), ("pf_employee", 0.0, None, 100.0), ("esi_employee", 0.0, None, 100.0),
              ("professional_tax", 0.0, None, 100.0), ("tds", 0.0, None, 100.0), ("other_deductions", 0.0, None, 100.0),
              ("total_deductions", 0.0, None, 100.0), ("net_pay", None, None, 100.0)]


def sidebar():
    st.sidebar.header("Service status")
    if st.sidebar.button("Check now") or "status" not in st.session_state:
        with st.sidebar:
            with st.spinner("Contacting the service..."):
                health, e1 = call_api("GET", "/v1/health")
                mon, e2 = (None, None) if e1 else call_api("GET", "/v1/monitoring")
        st.session_state["status"] = (health, e1, mon, e2)
    health, e1, mon, e2 = st.session_state["status"]
    if e1:
        st.sidebar.error(e1)
        return
    st.sidebar.success("Service online (API version " + str(health.get("api_version", "?")) + ")")
    with st.sidebar.expander("Model versions"):
        st.json(health.get("models", {}))
    if mon:
        status = mon.get("status", "?")
        show = {"OK": st.sidebar.success, "WATCH": st.sidebar.warning, "ALERT": st.sidebar.error}.get(status, st.sidebar.info)
        show("Model monitor: " + str(status) + " (checked " + str(mon.get("generated_at", ""))[:10] + ")")
        moved = [r["feature"] for r in mon.get("drift", {}).get("features", [])
                 if r.get("verdict") != "OK" or r.get("missing_verdict") != "OK"]
        if moved:
            st.sidebar.caption("Input data that has shifted since the models were trained: " + ", ".join(moved)
                               + ". A shift does not mean a model is wrong, but people should look at it.")
    elif e2:
        st.sidebar.warning("The model monitor status is not available right now.")


def tab_risk():
    st.subheader("Attrition risk: who may need support?")
    st.write("Choose an example employee or type an ID. The score ranks people by how much they look like past leavers. "
             "It is a prompt for a kind conversation, never a decision about a person.")
    options = [e["employee_id"] + " (" + e["band"] + " risk)" for e in SAMPLES["employees"]]
    choice = st.selectbox("Example employees", options, key="risk_pick")
    typed = st.text_input("Or type an employee ID", placeholder="for example EMP-0375", key="risk_typed")
    emp = typed.strip() or choice.split(" ")[0]
    if st.button("Show risk", key="risk_go"):
        with st.spinner("Asking the service..."):
            data, err = call_api("GET", "/v1/attrition/risk/" + quote(emp, safe=""))
        if err:
            st.error(err)
            return
        c1, c2, c3 = st.columns(3)
        c1.metric("Risk score", "%.2f" % data["risk_score_12m"])
        c2.metric("Risk band", data["risk_band"])
        c3.metric("Model version", data["model_version"])
        st.markdown("**Main reasons the model used**")
        for k in ("top_reason_1", "top_reason_2", "top_reason_3"):
            st.write("- " + data[k])
        st.caption("Bands: High = the top 10% of scores, Medium = the next 20%, Low = the rest. " + data["model_note"])
        review_label("Reasons show what the model used, not why someone might leave.")


def tab_anomaly():
    st.subheader("Anomaly check: does this attendance record or payslip look wrong?")
    kind = st.radio("What do you want to check?", ["Attendance month", "Payslip"], horizontal=True, key="an_kind")
    pool = SAMPLES["attendance_examples"] if kind == "Attendance month" else SAMPLES["payroll_examples"]
    name = st.selectbox("Start from an example", list(pool), key="an_ex_" + kind)
    ex = pool[name]
    prefix = kind + "-" + name + "-"
    values = {"employee_id": st.text_input("Employee ID", value=str(ex.get("employee_id", "EMP-0001")), key=prefix + "id")}
    cols = st.columns(3)
    fields = ATT_FIELDS if kind == "Attendance month" else PAY_FIELDS
    for i, (f, lo, hi, step) in enumerate(fields):
        with cols[i % 3]:
            values[f] = number(f.replace("_", " ").capitalize(), prefix + f, ex.get(f, 0), lo, hi, step)
    path = "/v1/anomaly/attendance" if kind == "Attendance month" else "/v1/anomaly/payroll"
    if st.button("Check", key="an_go"):
        with st.spinner("Asking the service..."):
            data, err = call_api("POST", path, values)
        if err:
            st.error(err)
            return
        if data["flagged"]:
            st.error("Flagged: " + data["reason_text"])
        else:
            st.success("Nothing unusual found.")
        c1, c2, c3 = st.columns(3)
        c1.metric("Reason code", data["reason_code"])
        c2.metric("Anomaly score (0 to 1)", "%.2f" % data["anomaly_score"])
        c3.metric("Money at risk (Rs)", "n/a" if data.get("money_at_risk") is None else "{:,.0f}".format(data["money_at_risk"]))
        st.caption("Model " + data["model_version"] + ". A row can be flagged by a rule even when the anomaly score is low.")
        review_label("A flag is a reason to look, not proof of an error.")


def tab_assistant():
    st.subheader("HR assistant: ask about HR policies")
    st.write("Ask in everyday words. This version answers common policy questions. It cannot look up your own leave balance "
             "or payslip, and it refuses to share anyone else's pay.")
    if "chat" not in st.session_state:
        st.session_state["chat"] = []
    if "sid" not in st.session_state:
        st.session_state["sid"] = "console-" + uuid.uuid4().hex[:12]
    samples = ["", "How do I apply for leave?", "What is the leave policy?", "What is the work from home policy?",
               "What is Priya Nair's salary?"]
    with st.form("chat_form", clear_on_submit=True):
        typed = st.text_input("Your question", placeholder="For example: How do I apply for leave?")
        sample = st.selectbox("Or pick a sample question", samples)
        sent = st.form_submit_button("Ask")
    if sent:
        msg = (typed or sample).strip()
        if not msg:
            st.info("Please type a question or pick a sample question.")
        else:
            with st.spinner("Asking the assistant..."):
                data, err = call_api("POST", "/v1/chat", {"message": msg[:500], "session_id": st.session_state["sid"],
                                                          "user_role": "EMPLOYEE"})
            st.session_state["chat"].append(("user", msg))
            st.session_state["chat"].append(("assistant", err if err else data["reply"]))
    for role, text in st.session_state["chat"]:
        with st.chat_message(role):
            st.write(text)
    if st.session_state["chat"]:
        review_label("The assistant can be wrong. Check important answers with HR.")


def tab_screener():
    st.subheader("Resume screener: rank resumes for a job")
    st.write("Pick a job and some resumes. The score uses only work history and skills. It never uses name, gender, age, "
             "college or company.")
    job_label = st.selectbox("Job", [j["job_id"] + "  " + j["job_title"] for j in SAMPLES["jobs"]], key="sc_job")
    job_id = job_label.split(" ")[0]
    default = [r for r in SAMPLES["default_resumes"] if r in SAMPLES["resume_ids"]]
    chosen = st.multiselect("Resumes to rank (up to 200)", SAMPLES["resume_ids"], default=default, key="sc_res")
    top_n = st.slider("How many to show", 1, 20, 5, key="sc_top")
    if st.button("Rank resumes", key="sc_go"):
        if not chosen:
            st.info("Please pick at least one resume.")
            return
        with st.spinner("Scoring the resumes..."):
            data, err = call_api("POST", "/v1/resume/rank", {"job_id": job_id, "resume_ids": chosen, "top_n": top_n})
        if err:
            st.error(err)
            return
        st.dataframe(pd.DataFrame(data["results"]), hide_index=True)
        w = data["weights"]
        st.caption("Score = " + "%.0f" % (100 * w["text"]) + "% text match + " + "%.0f" % (100 * w["required_skills"])
                   + "% required skills + " + "%.0f" % (100 * w["nice_to_have"]) + "% nice-to-have skills. "
                   "meets_min_years is shown for the recruiter and is not part of the score. Equal scores share a rank. "
                   "Model " + data["model_version"] + ".")
        review_label("The ranking helps a recruiter read faster. It must not decide who is hired.")


def tab_forecast():
    st.subheader("Headcount forecast: the next six months")
    what = st.radio("What to forecast", ["Headcount", "Monthly attrition rate (company total)"], horizontal=True, key="fc_what")
    if what == "Headcount":
        dep_label = st.selectbox("Department", [d["department_id"] + "  " + d["department_name"] for d in SAMPLES["departments"]],
                                 key="fc_dep")
        dep, metric = dep_label.split(" ")[0], "headcount_end"
    else:
        dep, metric = "ALL", "attrition_rate_monthly_pct"
    if st.button("Show forecast", key="fc_go"):
        with st.spinner("Asking the service..."):
            data, err = call_api("GET", "/v1/forecast/headcount?department_id=" + quote(dep, safe="") + "&metric=" + metric)
        if err:
            st.error(err)
            return
        df = pd.DataFrame(data)
        chart = df.set_index("forecast_month")[["lower_80", "forecast_value", "upper_80"]]
        chart.columns = ["Lower end of 80% range", "Forecast", "Upper end of 80% range"]
        st.line_chart(chart)
        st.dataframe(df[["forecast_month", "forecast_value", "lower_80", "upper_80"]], hide_index=True)
        st.caption("Method: " + str(df["method"].iloc[0]) + ". Trained through " + str(df["trained_through"].iloc[0]) + ".")
        st.info("About 80 in 100 real values should fall inside the range, based on how past forecasts missed. "
                "The range widens over time, so treat the last month as the least reliable.")
        review_label("A forecast is an estimate, not a promise.")


def guarded(fn):
    def run():
        try:
            fn()
        except Exception:
            traceback.print_exc()
            st.error("Something unexpected went wrong in this tab. Please reload the page and try again.")
    return run


st.title("CortexHR Insights Console")
st.write("Try the CortexHR AI service in the tabs below. **Start with the first tab, Attrition risk:** it shows who may need "
         "support and why. Every result is AI-generated and must be checked by a person.")
sidebar()
names = ["Attrition risk", "Anomaly check", "HR assistant", "Resume screener", "Headcount forecast"]
for tab, fn in zip(st.tabs(names), [tab_risk, tab_anomaly, tab_assistant, tab_screener, tab_forecast]):
    with tab:
        guarded(fn)()
st.divider()
st.caption("Demo with synthetic data. Nothing here is real employee information, and nothing here makes a decision about a person.")
