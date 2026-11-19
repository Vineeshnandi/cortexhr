"""Builds sample_data.json for the console from the project's own synthetic files.  Run once: python make_sample_data.py"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
API = HERE.parent / "api_skeleton"
CSV = HERE.parent.parent / "03_Data" / "csv"

rep = pd.read_csv(API / "data" / "attrition_report.csv").sort_values("risk_score_12m", ascending=False)
pick = pd.concat([rep[rep.risk_band == "High"].head(3), rep[rep.risk_band == "Medium"].iloc[[0, 40]], rep[rep.risk_band == "Low"].tail(2)])
employees = [{"employee_id": r.employee_id, "band": r.risk_band} for r in pick.itertuples()]

jobs_df = pd.read_csv(CSV / "job_descriptions.csv")
jobs = [{"job_id": r.job_id, "job_title": r.job_title} for r in jobs_df.itertuples()]

hist = pd.read_csv(CSV / "monthly_headcount_history.csv")
names = hist.drop_duplicates("department_id").set_index("department_id").department_name.to_dict()
departments = [{"department_id": "ALL", "department_name": "Company total"}] + [
    {"department_id": d, "department_name": names[d]} for d in sorted(names) if d not in ("ALL", "D00")]

resume_ids = pd.read_csv(CSV / "resumes.csv").resume_id.tolist()
ex = API / "examples"
neg = json.loads((ex / "payroll_negative_net.json").read_text())
payroll = {
    "Normal payslip": dict(neg, employee_id="EMP-0002", monthly_fixed_gross=40000.0, payable_days=30.0, lop_days=0.0, gross_pay=40000.0,
                           pf_employee=4800.0, professional_tax=200.0, other_deductions=0.0, total_deductions=5000.0, net_pay=35000.0),
    "Deductions larger than pay": neg,
    "Zero pay": dict(neg, employee_id="EMP-0003", monthly_fixed_gross=40000.0, gross_pay=0.0, pf_employee=0.0, professional_tax=0.0,
                     other_deductions=0.0, total_deductions=0.0, net_pay=0.0),
}
attendance = {"Normal month": json.loads((ex / "attendance_normal.json").read_text()),
              "Impossible: more days present than scheduled": json.loads((ex / "attendance_impossible.json").read_text())}
out = dict(employees=employees, jobs=jobs, departments=departments, resume_ids=resume_ids,
           default_resumes=["RES-0138", "RES-0123", "RES-0161", "RES-0151", "RES-0112", "RES-0003", "RES-0088", "RES-0059"],
           attendance_examples=attendance, payroll_examples=payroll)
(HERE / "sample_data.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print("wrote sample_data.json:", len(employees), "employees,", len(jobs), "jobs,", len(departments), "departments,", len(resume_ids), "resumes")
