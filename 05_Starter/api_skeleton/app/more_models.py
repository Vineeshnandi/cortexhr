"""Models added for the live release: attrition-v2, resume ranking, pay bands, headcount forecast.
Everything loads once, when the app starts. Settings come from environment variables."""
import json, os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, create_model

from app.ranker import W_NICE, W_REQ, W_TEXT, score_table

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = Path(os.environ.get("MODEL_DIR") or ROOT / "models")
DATA_DIR = Path(os.environ.get("DATA_DIR") or ROOT / "data")
META = json.loads((DATA_DIR / "deploy_meta.json").read_text())
router = APIRouter(prefix="/v1")

# ---------- attrition-v2 ----------
ATTR = joblib.load(MODEL_DIR / "attrition_v2.joblib")        # needs src/features.py (copied by prep_deploy.py)
ATTR_COLS = ATTR["meta"]["feature_columns"]
REPORT = pd.read_csv(DATA_DIR / "attrition_report.csv").set_index("employee_id")
CUTS = META["attrition_band_cuts"]
NOTE = ("Support signal for HR, never a decision: human review is required. Scores rank people; reasons, where given, "
        "show what the model used, not why someone might leave.")
NUM = ["job_level", "tenure_months", "total_experience_years", "previous_employers_count", "commute_distance_km", "annual_fixed_pay",
       "comp_ratio", "raises_received", "last_raise_pct", "months_since_last_raise", "promotions_received", "months_since_last_promotion",
       "internal_transfers", "last_performance_rating", "last_engagement_score", "manager_changes_12m", "training_hours_12m",
       "attendance_rate_3m", "late_arrivals_3m", "avg_overtime_hours_per_month_3m", "avg_hours_worked_3m", "wfh_share_3m",
       "unpaid_leave_days_6m", "paid_leave_days_6m", "dept_attrition_rate_prior_12m", "att_attendance_rate", "att_late_arrivals",
       "att_unpaid_absence_days", "att_overtime_hours", "pay_lop_days", "pay_overtime_hours_paid"]
CAT = ["department_id", "role_id", "work_location", "work_mode", "employment_type", "highest_education"]
AttritionIn = create_model(
    "AttritionIn",
    **{f: (float | None, Field(default=None, ge=0)) for f in NUM},
    pay_net_pay=(float | None, None),
    **{f: (str, Field(min_length=1, max_length=80)) for f in CAT})   # text fields are required

class AttritionScoreOut(BaseModel):
    risk_score_12m: float = Field(ge=0, le=1); risk_band: str; model_version: str; model_note: str

class RiskReportOut(BaseModel):
    employee_id: str; risk_score_12m: float = Field(ge=0, le=1); risk_band: str
    top_reason_1: str; top_reason_2: str; top_reason_3: str; model_version: str; model_note: str

def _band(p): return "High" if p >= CUTS["high"] else "Medium" if p >= CUTS["medium"] else "Low"

@router.post("/attrition/score", response_model=AttritionScoreOut)
def attrition_score(row: AttritionIn):
    d = {k: (np.nan if v is None else v) for k, v in row.model_dump().items()}
    d["no_raise_12m"] = int(d["months_since_last_raise"] > 12)             # same rule as training (missing counts as 0)
    X = pd.DataFrame([d]).reindex(columns=ATTR_COLS)
    p = round(float(ATTR["model"].predict_proba(X)[0, 1]), 3)
    return AttritionScoreOut(risk_score_12m=p, risk_band=_band(p), model_version=ATTR["meta"]["version"], model_note=NOTE)

@router.get("/attrition/risk/{employee_id}", response_model=RiskReportOut)
def attrition_risk(employee_id: str):
    if employee_id not in REPORT.index:
        raise HTTPException(404, f"No risk record for {employee_id}")
    r = REPORT.loc[employee_id]
    return RiskReportOut(employee_id=employee_id, risk_score_12m=float(r.risk_score_12m), risk_band=str(r.risk_band),
                         top_reason_1=str(r.top_reason_1), top_reason_2=str(r.top_reason_2), top_reason_3=str(r.top_reason_3),
                         model_version=str(r.model_version), model_note=str(r.model_note))

# ---------- resume ranking (rank-v1) ----------
_RES, _JOBS = pd.read_csv(DATA_DIR / "resumes.csv"), pd.read_csv(DATA_DIR / "job_descriptions.csv")
RANK = score_table(_RES, _JOBS)                                    # 185 resumes x 10 jobs, scored once
JOB_IDS, RESUME_IDS = set(_JOBS.job_id), set(_RES.resume_id)

class RankIn(BaseModel):
    job_id: str = Field(min_length=1, max_length=20)
    resume_ids: list[str] = Field(min_length=1, max_length=200)
    top_n: int = Field(default=5, ge=1, le=200)

class RankRow(BaseModel):
    rank: int; resume_id: str; score: float; text_sim: float; req_cov: float; nice_cov: float; meets_min_years: bool

class RankOut(BaseModel):
    job_id: str; model_version: str; weights: dict[str, float]; results: list[RankRow]

@router.post("/resume/rank", response_model=RankOut)
def resume_rank(body: RankIn):
    if body.job_id not in JOB_IDS: raise HTTPException(404, f"Unknown job_id {body.job_id}")
    unknown = [r for r in body.resume_ids if r not in RESUME_IDS]
    if unknown: raise HTTPException(404, f"Unknown resume_id: {unknown[:10]}")
    t = RANK[(RANK.job_id == body.job_id) & RANK.resume_id.isin(body.resume_ids)].copy()
    t["rank"] = t.score.rank(ascending=False, method="min").astype(int)      # equal scores share a rank
    t = t.sort_values(["rank", "resume_id"]).head(body.top_n)
    return RankOut(job_id=body.job_id, model_version="rank-v1",
                   weights={"text": W_TEXT, "required_skills": W_REQ, "nice_to_have": W_NICE},
                   results=t[["rank", "resume_id", "score", "text_sim", "req_cov", "nice_cov", "meets_min_years"]].to_dict("records"))

# ---------- pay bands (paybands-v1) ----------
PAY = joblib.load(MODEL_DIR / "pay_bands_v1.joblib")
PAY_FEATURES = PAY["meta"]["features"]
KNOWN_ROLES = set(PAY["model"].named_steps["p"].named_transformers_["c"].categories_[0])   # first text column is role_id

class PayIn(BaseModel):
    role_id: str = Field(min_length=1, max_length=20)
    department_id: str = Field(min_length=1, max_length=20)
    work_location: str = Field(min_length=1, max_length=60)
    highest_education: str = Field(min_length=1, max_length=80)
    job_level: int = Field(ge=1, le=5)
    band_mid: float = Field(gt=0, le=1e8)
    prior_experience_years: float = Field(ge=0, le=60)
    skills_count: int = Field(ge=0, le=50)
    market_index: float | None = Field(default=None, ge=0.3, le=1.5)

class PayOut(BaseModel):
    low: float; mid: float; high: float; model_version: str; note: str

@router.post("/paybands/recommend", response_model=PayOut)
def paybands(body: PayIn):
    if body.role_id not in KNOWN_ROLES:
        raise HTTPException(404, f"Unknown role_id {body.role_id}: there is no pay history for it")
    d = body.model_dump()
    row = pd.DataFrame([{"role_id": d["role_id"], "department_id": d["department_id"], "work_location": d["work_location"],
                         "highest_education": d["highest_education"], "job_level": d["job_level"],
                         "log_band_mid": float(np.log(d["band_mid"])), "prior_experience_years": d["prior_experience_years"],
                         "skills_count": d["skills_count"], "market_index": d["market_index"] or META["default_market_index"]}])
    mid = float(np.exp(PAY["model"].predict(row[PAY_FEATURES])[0]))
    return PayOut(low=round(mid * float(np.exp(PAY["q10"])), -3), mid=round(mid, -3), high=round(mid * float(np.exp(PAY["q90"])), -3),
                  model_version=PAY["meta"]["version"],
                  note="Advice for a manager and HR, who make the final decision. Built from job-related inputs only.")

# ---------- headcount forecast ----------
FC = pd.read_csv(DATA_DIR / "headcount_forecast.csv")

class ForecastRow(BaseModel):
    forecast_id: str; metric: str; department_id: str; forecast_month: str
    forecast_value: float; lower_80: float; upper_80: float; method: str; trained_through: str; model_version: str

@router.get("/forecast/headcount", response_model=list[ForecastRow])
def forecast(department_id: str = Query("ALL", max_length=10),
             metric: str = Query("headcount_end", pattern="^(headcount_end|attrition_rate_monthly_pct)$")):
    t = FC[(FC.department_id == department_id) & (FC.metric == metric)]
    if t.empty: raise HTTPException(404, f"No forecast for {metric} in {department_id}")
    return t.to_dict("records")

VERSIONS = {"attrition": ATTR["meta"]["version"], "paybands": PAY["meta"]["version"], "resume-rank": "rank-v1",
            "forecast": " / ".join(sorted(FC.model_version.unique()))}


# ---------- monitoring (written by monitor.py on a schedule) ----------
@router.get("/monitoring")
def monitoring():
    f = DATA_DIR / "monitoring_latest.json"
    if not f.exists():
        raise HTTPException(404, "No monitoring result yet: monitor.py has not run")
    return json.loads(f.read_text())
