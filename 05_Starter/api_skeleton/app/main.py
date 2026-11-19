"""CortexHR API. Run from 05_Starter/api_skeleton:  uvicorn app.main:app --reload   then open /docs"""
from pathlib import Path

import joblib
import pandas as pd
import hmac, json, logging, os, time
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles

load_dotenv()  # local development only: reads a .env file if there is one
from pydantic import BaseModel, Field

from models.chat_logic import ChatBot
from models.reasons import attendance_reason, payroll_features, payroll_reason
from app.more_models import VERSIONS as MORE_VERSIONS, router as more_router

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"


def load_models():
    return {
        "attendance": joblib.load(MODEL_DIR / "attendance_iforest.joblib"),
        "payroll": joblib.load(MODEL_DIR / "payroll_iforest.joblib"),
    }


MODELS = load_models()  # runs once, when the app starts, not on every request
CHAT = ChatBot(MODEL_DIR / "chat_bundle.joblib")  # also loaded once

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("cortexhr")
STARTED = time.time()
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_key(request: Request, key: str | None = Depends(api_key_header)):
    expected = os.environ.get("CORTEXHR_API_KEY")  # set on the host, never in the repository
    if expected and not request.url.path.endswith("/v1/health") and not hmac.compare_digest((key or "").encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong X-API-Key")


app = FastAPI(title="CortexHR API", version="1.0.0", dependencies=[Depends(require_key)])


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        raise
    log.info("%s %s -> %s in %.0f ms", request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
    return response


class RiskOut(BaseModel):
    employee_id: str; risk_score_12m: float = Field(ge=0, le=1); risk_band: str; top_reason_1: str; top_reason_2: str; top_reason_3: str; model_version: str


class AttendanceIn(BaseModel):
    employee_id: str = Field(min_length=1)
    scheduled_days: int = Field(ge=0, le=31)
    present_days: int = Field(ge=0, le=31)
    wfh_days: int = Field(default=0, ge=0, le=31)
    late_arrivals: int = Field(default=0, ge=0, le=31)
    avg_hours_worked: float = Field(ge=0, le=24)
    overtime_hours: float = Field(default=0, ge=0, le=200)


class PayrollIn(BaseModel):
    employee_id: str = Field(min_length=1)
    monthly_fixed_gross: float = Field(ge=0)
    payable_days: float = Field(ge=0, le=31)
    lop_days: float = Field(default=0, ge=0, le=31)
    overtime_hours_paid: float = Field(default=0, ge=0, le=200)
    overtime_pay: float = Field(default=0, ge=0)
    variable_pay: float = Field(default=0, ge=0)
    gross_pay: float = Field(ge=0)
    pf_employee: float = Field(default=0, ge=0)
    esi_employee: float = Field(default=0, ge=0)
    professional_tax: float = Field(default=0, ge=0)
    tds: float = Field(default=0, ge=0)
    other_deductions: float = Field(default=0, ge=0)
    total_deductions: float = Field(ge=0)
    net_pay: float  # can be negative: that is one of the errors we look for


class AnomalyOut(BaseModel):
    anomaly_score: float; flagged: bool; reason_code: str; reason_text: str; money_at_risk: float | None = None; model_version: str


class AttendanceBatchIn(BaseModel):
    items: list[AttendanceIn] = Field(min_length=1, max_length=500)


class PayrollBatchIn(BaseModel):
    items: list[PayrollIn] = Field(min_length=1, max_length=500)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    session_id: str = Field(min_length=1, max_length=100)
    user_role: str = "EMPLOYEE"


class ChatOut(BaseModel):
    intent: str; reply: str; slots: dict = {}


def scale01(raw, bundle):
    lo, hi = bundle["score_min"], bundle["score_max"]
    return round(float(min(1.0, max(0.0, (raw - lo) / (hi - lo)))), 3)


def score_attendance(row: AttendanceIn) -> AnomalyOut:
    d = row.model_dump()
    d["attendance_rate"] = d["present_days"] / d["scheduled_days"] if d["scheduled_days"] else 0.0
    b = MODELS["attendance"]
    X = pd.DataFrame([d])[b["columns"]]
    raw = float(-b["model"].score_samples(X)[0])
    model_flag = bool(b["model"].predict(X)[0] == -1)
    code, text, flagged = attendance_reason(d, model_flag)
    return AnomalyOut(anomaly_score=scale01(raw, b), flagged=flagged, reason_code=code, reason_text=text,
                      money_at_risk=None, model_version=b["version"])


def score_payroll(row: PayrollIn) -> AnomalyOut:
    d = row.model_dump()
    f = payroll_features(d)
    b = MODELS["payroll"]
    X = pd.DataFrame([f])[b["columns"]].fillna(0)
    raw = float(-b["model"].score_samples(X)[0])
    model_flag = bool(b["model"].predict(X)[0] == -1)
    code, text, money, flagged = payroll_reason(d, f, model_flag)
    return AnomalyOut(anomaly_score=scale01(raw, b), flagged=flagged, reason_code=code, reason_text=text,
                      money_at_risk=money, model_version=b["version"])


@app.get("/v1/health")
def health():
    return {"status": "ok", "service": "cortexhr", "api_version": app.version, "uptime_seconds": round(time.time() - STARTED),
            "models": {"anomaly-attendance": MODELS["attendance"]["version"], "anomaly-payroll": MODELS["payroll"]["version"],
                       "chat": "chat-intent-v1", **MORE_VERSIONS}}


@app.post("/v1/anomaly/attendance", response_model=AnomalyOut)
def anomaly_attendance(row: AttendanceIn): return score_attendance(row)


@app.post("/v1/anomaly/payroll", response_model=AnomalyOut)
def anomaly_payroll(row: PayrollIn): return score_payroll(row)


@app.post("/v1/anomaly/attendance/batch", response_model=list[AnomalyOut])
def anomaly_attendance_batch(batch: AttendanceBatchIn): return [score_attendance(r) for r in batch.items]


@app.post("/v1/anomaly/payroll/batch", response_model=list[AnomalyOut])
def anomaly_payroll_batch(batch: PayrollBatchIn): return [score_payroll(r) for r in batch.items]




@app.post("/v1/chat", response_model=ChatOut)
def chat(msg: ChatIn):
    r = CHAT.reply(msg.message)
    return ChatOut(intent=r["intent"], reply=r["reply"], slots={})


MON_FILE = Path(__file__).resolve().parent.parent / "data" / "monitoring_latest.json"


@app.get("/v1/monitoring")
def monitoring():
    """Latest drift and fairness status, written by monitoring/monitor.py on a schedule."""
    if not MON_FILE.exists():
        raise HTTPException(404, "No monitoring report yet: the scheduled monitor has not run.")
    return json.loads(MON_FILE.read_text(encoding="utf-8"))


app.include_router(more_router)
app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")
