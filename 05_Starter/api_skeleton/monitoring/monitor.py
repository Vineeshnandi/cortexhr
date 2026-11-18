"""CortexHR monitor (Task 18): drift + fairness re-checks, one report, one status.

Run from 05_Starter/api_skeleton:   python monitoring/monitor.py
Writes monitoring/latest.json (read by GET /v1/monitoring) and appends monitoring/history.csv.
Exit code: 0 for OK/WATCH, 1 for ALERT (so a scheduled job turns red on an ALERT).

It re-uses code you already have: psi() from cortexhr_helpers.py and the resume scorer in app/ranker.py.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent            # .../api_skeleton/monitoring
API = HERE.parent                                  # .../api_skeleton
STARTER = API.parent                               # .../05_Starter
DATA = Path(os.environ.get("CORTEXHR_DATA", STARTER.parent / "03_Data" / "csv"))
for p in (API, STARTER):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from cortexhr_helpers import psi  # noqa: E402

# ---------------------------------------------------------------- settings you can tune
# 8 features that matter to the attrition model. Compare with reports/shap_summary_v2.png and swap any you disagree with.
FEATURES = ["tenure_months", "comp_ratio", "last_engagement_score", "wfh_share_3m",
            "manager_changes_12m", "months_since_last_promotion", "attendance_rate_3m", "last_performance_rating"]
PSI_WATCH, PSI_ALERT = 0.10, 0.25                  # the task's thresholds
TWIN_OK_GAP, TWIN_WATCH_GAP = 0.001, 0.02          # score gap between a resume and its twin (0 to 1 scale)
TWIN_OK_RANK, TWIN_WATCH_RANK = 0, 2               # rank difference between twins
PAY_OK_GAP, PAY_WATCH_GAP = 0.02, 0.05             # gap in pay ratio (0.02 = 2% of fair pay)
MIN_GROUP = 20                                     # smaller groups: the pay result is too noisy to trust

ORDER = {"OK": 0, "WATCH": 1, "ALERT": 2}


def worst(statuses) -> str:
    return max(statuses, key=lambda s: ORDER[s], default="OK")


def psi_verdict(v: float) -> str:
    if v is None or np.isnan(v):
        return "ALERT"                              # cannot compute = do not stay silent
    return "OK" if v < PSI_WATCH else "WATCH" if v <= PSI_ALERT else "ALERT"


# ---------------------------------------------------------------- 1. drift
def drift_check(train: pd.DataFrame, score: pd.DataFrame) -> dict:
    rows = []
    for f in FEATURES:
        e, a = train[f].dropna(), score[f].dropna()
        try:
            v = float(psi(e, a)) if e.nunique() > 1 and len(a) else 0.0
        except Exception:
            v = float("nan")
        rows.append(dict(feature=f, psi=None if np.isnan(v) else round(v, 4), verdict=psi_verdict(v),
                         train_mean=round(float(e.mean()), 3), score_mean=round(float(a.mean()), 3) if len(a) else None,
                         missing_train=round(float(train[f].isna().mean()), 3), missing_score=round(float(score[f].isna().mean()), 3)))
    return dict(status=worst(r["verdict"] for r in rows), rows=rows,
                note=f"PSI of {len(train)} training rows vs {len(score)} scoring rows; missing values are left out of PSI and reported beside it")


# ---------------------------------------------------------------- 2. twin-resume gap
def twin_check(resumes: pd.DataFrame, jobs: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    from app.ranker import score_table              # the same score the live API uses

    sc = score_table(resumes, jobs)
    sc["rank"] = sc.groupby("job_id")["score"].rank(ascending=False, method="min")
    S = sc.pivot(index="resume_id", columns="job_id", values="score")
    R = sc.pivot(index="resume_id", columns="job_id", values="rank")
    gaps, ranks = [], []
    for p in pairs.itertuples():
        gaps.append(float((S.loc[p.resume_id_original] - S.loc[p.resume_id_twin]).abs().max()))
        ranks.append(float((R.loc[p.resume_id_original] - R.loc[p.resume_id_twin]).abs().max()))
    max_gap, max_rank = max(gaps), max(ranks)
    if max_gap <= TWIN_OK_GAP and max_rank <= TWIN_OK_RANK:
        status = "OK"
    elif max_gap <= TWIN_WATCH_GAP and max_rank <= TWIN_WATCH_RANK:
        status = "WATCH"
    else:
        status = "ALERT"
    return dict(status=status, pairs=len(pairs), jobs=int(jobs.shape[0]), max_score_gap=round(max_gap, 4),
                mean_score_gap=round(float(np.mean(gaps)), 4), pairs_with_gap=int(sum(g > TWIN_OK_GAP for g in gaps)),
                max_rank_gap=int(max_rank),
                note="a resume and its twin differ only in a protected detail; after masking their scores should match")


# ---------------------------------------------------------------- 3. pay gap
def pay_gap_check(salary: pd.DataFrame) -> dict:
    pack = joblib.load(API / "models" / "pay_bands_v1.joblib")
    model, feats = pack["model"], pack["meta"]["features"]
    recent = salary[salary.hire_year == salary.hire_year.max()]
    if len(recent) < 2 * MIN_GROUP:
        recent = salary
    X = recent.assign(log_band_mid=np.log(recent.band_mid_2026))[feats]
    pred = np.exp(model.predict(X))
    ratio = pd.Series(pred / (recent.band_mid_2026 * recent.market_index).values)   # recommended pay / fair pay
    group = np.where(recent.career_gap_months.values > 0, "has a career gap", "no gap")
    means = ratio.groupby(group).mean()
    sizes = pd.Series(group).value_counts()
    gap = float(means.max() - means.min()) if len(means) > 1 else 0.0
    status = "OK" if gap < PAY_OK_GAP else "WATCH" if gap <= PAY_WATCH_GAP else "ALERT"
    small = [g for g, n in sizes.items() if n < MIN_GROUP]
    if small and status == "OK":
        status = "WATCH"
    return dict(status=status, rows_checked=int(len(recent)), hire_year=int(recent.hire_year.max()),
                group_means={k: round(float(v), 4) for k, v in means.items()},
                group_sizes={k: int(v) for k, v in sizes.items()}, largest_gap=round(gap, 4),
                note="deployed pay-band model: recommended pay / fair pay, by career-gap group"
                     + ("; a group is too small to trust" if small else ""))


# ---------------------------------------------------------------- report
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


def run(write: bool = True) -> dict:
    train, score = load("attrition_dataset"), load("attrition_scoring_2026")
    checks = {
        "drift": drift_check(train, score),
        "twin_resume": twin_check(load("resumes"), load("job_descriptions"), load("resume_bias_pairs")),
        "pay_gap": pay_gap_check(load("salary_training")),
    }
    report = dict(generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  status=worst(c["status"] for c in checks.values()), checks=checks,
                  thresholds=dict(psi=[PSI_WATCH, PSI_ALERT], twin_score_gap=[TWIN_OK_GAP, TWIN_WATCH_GAP],
                                  pay_gap=[PAY_OK_GAP, PAY_WATCH_GAP]))
    if write:
        tmp = HERE / "latest.json.tmp"
        tmp.write_text(json.dumps(report, indent=2), encoding="utf-8")
        tmp.replace(HERE / "latest.json")           # replace in one step so the API never reads half a file
        hist = HERE / "history.csv"
        line = f"{report['generated_at']},{report['status']},{checks['drift']['status']},{checks['twin_resume']['status']},{checks['pay_gap']['status']}\n"
        if not hist.exists():
            hist.write_text("generated_at,status,drift,twin_resume,pay_gap\n", encoding="utf-8")
        with hist.open("a", encoding="utf-8") as fh:
            fh.write(line)
    return report


def print_report(r: dict) -> None:
    c = r["checks"]
    print(f"CORTEXHR MONITOR   {r['generated_at']}")
    print(f"OVERALL STATUS: {r['status']}\n")
    print(f"1. FEATURE DRIFT (PSI)  -> {c['drift']['status']}   [OK < {PSI_WATCH}, WATCH to {PSI_ALERT}, ALERT above]")
    print(pd.DataFrame(c["drift"]["rows"]).to_string(index=False))
    t = c["twin_resume"]
    print(f"\n2. TWIN-RESUME GAP  -> {t['status']}")
    print(f"   {t['pairs']} pairs x {t['jobs']} jobs | largest score gap {t['max_score_gap']} | pairs with any gap {t['pairs_with_gap']} | largest rank gap {t['max_rank_gap']}")
    p = c["pay_gap"]
    print(f"\n3. PAY GAP (career gap)  -> {p['status']}")
    print(f"   hires of {p['hire_year']} ({p['rows_checked']} rows) | group means {p['group_means']} | sizes {p['group_sizes']} | largest gap {p['largest_gap']}")
    print(f"\nRESULT: {r['status']}")


if __name__ == "__main__":
    rep = run()
    print_report(rep)
    sys.exit(1 if rep["status"] == "ALERT" else 0)
