"""Run once from 05_Starter/api_skeleton before deploying:  python prep_deploy.py"""
import json, shutil, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
CSV = HERE.parent.parent / "03_Data" / "csv"
REPORTS = HERE.parent / "reports"
DATA, EXAMPLES = HERE / "data", HERE / "examples"
DATA.mkdir(exist_ok=True); EXAMPLES.mkdir(exist_ok=True)

for src, name in {CSV / "resumes.csv": "resumes.csv", CSV / "job_descriptions.csv": "job_descriptions.csv",
                  REPORTS / "attrition_risk_report_2026.csv": "attrition_report.csv",
                  REPORTS / "headcount_forecast_2026-09.csv": "headcount_forecast.csv"}.items():
    shutil.copy(src, DATA / name)

# attrition_v2.joblib refers to code in src/features.py, so the API folder needs its own copy
(HERE / "src").mkdir(exist_ok=True); (HERE / "src" / "__init__.py").write_text("")
shutil.copy(HERE.parent / "src" / "features.py", HERE / "src" / "features.py")
sys.path.insert(0, str(HERE))
from src.features import add_features

rep = pd.read_csv(DATA / "attrition_report.csv")
sal = pd.read_csv(CSV / "salary_training.csv")
meta = {"attrition_band_cuts": {"high": float(rep.loc[rep.risk_band == "High", "risk_score_12m"].min()),
                                "medium": float(rep.loc[rep.risk_band == "Medium", "risk_score_12m"].min())},
        "default_market_index": round(float(sal[sal.hire_year == sal.hire_year.max()].market_index.median()), 4)}
(DATA / "deploy_meta.json").write_text(json.dumps(meta, indent=2)); print(meta)

def save(name, obj):
    (EXAMPLES / name).write_text(json.dumps(obj, indent=2)); print("wrote examples/" + name)

X = add_features(pd.read_csv(CSV / "attrition_scoring_2026.csv"), pd.read_csv(CSV / "attendance_monthly_features.csv"),
                 pd.read_csv(CSV / "payroll_monthly_features.csv"))
row = X[X.employee_id == "EMP-0002"].iloc[0].drop(["row_id", "employee_id", "observation_date", "no_raise_12m"], errors="ignore")
save("attrition_score.json", json.loads(row.dropna().to_json()))
r = sal[sal.hire_year == sal.hire_year.max()].iloc[0]
save("paybands.json", {"role_id": r.role_id, "department_id": r.department_id, "work_location": r.work_location,
                       "highest_education": r.highest_education, "job_level": int(r.job_level), "band_mid": int(r.band_mid_2026),
                       "prior_experience_years": float(r.prior_experience_years), "skills_count": int(r.skills_count)})
save("rank.json", {"job_id": "J01", "resume_ids": ["RES-0138", "RES-0123", "RES-0161", "RES-0151", "RES-0112"], "top_n": 5})