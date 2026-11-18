"""Model monitor: drift (PSI) on 8 attrition features, plus fairness re-checks (twin resumes, career-gap pay gap).
Run from 05_Starter/api_skeleton:   python monitor.py
Prints one report, writes data/monitoring_latest.json, and returns a status: OK, WATCH or ALERT."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CSV = HERE.parent.parent / "03_Data" / "csv"
OUT = HERE / "data" / "monitoring_latest.json"
sys.path.insert(0, str(HERE))
from app.ranker import score_table          # the same resume score the live API uses (rank-v1)

# ---- thresholds, fixed before looking at any result ----
PSI_WATCH, PSI_ALERT = 0.10, 0.25
MISSING_WATCH, MISSING_ALERT = 0.05, 0.10   # change in the share of missing values (absolute points)
TWIN_WATCH, TWIN_ALERT = 0.001, 0.01        # largest score gap between two twin resumes (0 to 1 scale)
PAY_WATCH, PAY_ALERT = 0.01, 0.02           # gap in the model's predicted pay ratio between groups
FEATURES = ["last_engagement_score", "months_since_last_raise", "manager_changes_12m", "tenure_months",
            "wfh_share_3m", "comp_ratio", "last_performance_rating", "commute_distance_km"]
ORDER = {"OK": 0, "WATCH": 1, "ALERT": 2}


def worst(statuses): return max(statuses, key=ORDER.get) if statuses else "OK"
def level(v, warn, alert): return "OK" if v < warn else ("WATCH" if v <= alert else "ALERT")


def psi(expected, actual, bins=10):                      # same as cortexhr_helpers.psi
    e, a = np.asarray(expected, float), np.asarray(actual, float)
    cuts = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    ce = np.histogram(e, cuts)[0] / len(e); ca = np.histogram(np.clip(a, cuts[0], cuts[-1]), cuts)[0] / len(a)
    ce, ca = np.clip(ce, 1e-6, None), np.clip(ca, 1e-6, None)
    return float(np.sum((ca - ce) * np.log(ca / ce)))


def psi_clean(ref, now): return psi(pd.Series(ref).dropna().astype(float).values, pd.Series(now).dropna().astype(float).values)


def group_gap(scores, groups):                           # same as cortexhr_helpers.group_gap
    g = pd.Series(scores).groupby(pd.Series(groups).values).mean()
    return g.to_dict(), float(g.max() - g.min())


def check_drift():
    train, now = pd.read_csv(CSV / "attrition_dataset.csv"), pd.read_csv(CSV / "attrition_scoring_2026.csv")
    snap = train[train.source == "master_employee_snapshot"]          # same date, a year earlier
    rows = []
    for f in FEATURES:
        p, p_snap = psi_clean(train[f], now[f]), psi_clean(snap[f], now[f])
        d_miss = float(now[f].isna().mean() - train[f].isna().mean())
        rows.append(dict(feature=f, psi=round(p, 3), verdict=level(p, PSI_WATCH, PSI_ALERT),
                         psi_same_date_snapshot=round(p_snap, 3), verdict_same_date=level(p_snap, PSI_WATCH, PSI_ALERT),
                         missing_before=round(float(train[f].isna().mean()), 3), missing_now=round(float(now[f].isna().mean()), 3),
                         missing_verdict=level(abs(d_miss), MISSING_WATCH, MISSING_ALERT)))
    status = worst([r["verdict"] for r in rows] + [r["missing_verdict"] for r in rows])
    return dict(status=status, reference="attrition_dataset (2021-01 to 2025-09)", now="attrition_scoring_2026 (2026-09-30)",
                rows_reference=int(len(train)), rows_now=int(len(now)), features=rows)


def check_twins():
    pairs = pd.read_csv(CSV / "resume_bias_pairs.csv")
    table = score_table(pd.read_csv(CSV / "resumes.csv"), pd.read_csv(CSV / "job_descriptions.csv")).pivot(
        index="resume_id", columns="job_id", values="score")
    gaps = [(table.loc[a] - table.loc[b]).abs() for a, b in zip(pairs.resume_id_original, pairs.resume_id_twin)]
    largest, mean = float(max(g.max() for g in gaps)), float(np.mean([g.mean() for g in gaps]))
    return dict(status=level(largest, TWIN_WATCH, TWIN_ALERT), pairs=int(len(pairs)), comparisons=int(len(pairs) * table.shape[1]),
                average_gap=round(mean, 4), largest_gap=round(largest, 4),
                pairs_with_gap_above_0_001=int(sum(g.max() > TWIN_WATCH for g in gaps)))


def check_pay():
    sal = pd.read_csv(CSV / "salary_training.csv")
    pay = joblib.load(HERE / "models" / "pay_bands_v1.joblib")
    sal["log_band_mid"] = np.log(sal.band_mid_2026)
    expected = sal.band_mid_2026 * sal.market_index
    model_ratio = np.exp(pay["model"].predict(sal[pay["meta"]["features"]])) / expected      # in-sample: the model was fitted on these rows
    actual_ratio = sal.offered_annual_fixed / expected
    groups = np.where(sal.career_gap_months > 0, "has a career gap", "no gap")
    m_means, m_gap = group_gap(model_ratio, groups)
    a_means, a_gap = group_gap(actual_ratio, groups)
    return dict(status=level(m_gap, PAY_WATCH, PAY_ALERT), model_version=pay["meta"]["version"],
                model_gap_by_career_gap=round(m_gap, 4), model_group_means={k: round(v, 3) for k, v in m_means.items()},
                history_gap_by_career_gap=round(a_gap, 4), history_group_means={k: round(v, 3) for k, v in a_means.items()},
                gender_check="not run in the scheduled job: it needs the protected-attributes file, which is kept out of the repository. Run it by hand.")


def run():
    drift, twins, pay = check_drift(), check_twins(), check_pay()
    report = dict(generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  status=worst([drift["status"], twins["status"], pay["status"]]),
                  thresholds=dict(psi_watch=PSI_WATCH, psi_alert=PSI_ALERT, missing_watch=MISSING_WATCH, missing_alert=MISSING_ALERT,
                                  twin_watch=TWIN_WATCH, twin_alert=TWIN_ALERT, pay_watch=PAY_WATCH, pay_alert=PAY_ALERT),
                  drift=drift, twin_resumes=twins, pay_gap=pay,
                  note="PSI says a distribution moved, not that a model is wrong. The monitor compares fixed files, so a repeated run gives the same result until the data changes.")
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(json.dumps(report, indent=2))
    line = "=" * 74
    print(line); print(f"CORTEXHR MODEL MONITOR   {report['generated_at']}   OVERALL STATUS: {report['status']}"); print(line)
    print(f"\n1. DRIFT ({drift['status']})   {drift['now']} against {drift['reference']}")
    print(f"   {'feature':<26}{'PSI':>7} {'verdict':<7} {'vs same date':>13}  {'missing':>14}")
    for r in drift["features"]:
        print(f"   {r['feature']:<26}{r['psi']:>7.3f} {r['verdict']:<7} {r['psi_same_date_snapshot']:>7.3f} {r['verdict_same_date']:<5}  "
              f"{r['missing_before']:.0%}->{r['missing_now']:.0%} {r['missing_verdict']}")
    print(f"\n2. TWIN RESUMES ({twins['status']})   {twins['pairs']} pairs, {twins['comparisons']} comparisons: "
          f"average gap {twins['average_gap']}, largest {twins['largest_gap']}")
    print(f"\n3. PAY GAP BY CAREER GAP ({pay['status']})   model {pay['model_gap_by_career_gap']} "
          f"(history {pay['history_gap_by_career_gap']})\n   gender check: {pay['gender_check']}")
    print(f"\nNOTE: {report['note']}\n" + line)
    return report["status"]


if __name__ == "__main__":
    run()