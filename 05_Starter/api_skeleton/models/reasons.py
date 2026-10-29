"""Reason codes and money at risk. Same logic as the Task 7 notebook, for one row at a time."""
import numpy as np


def attendance_reason(d, model_flag):
    """Returns (reason_code, reason_text, flagged). LONG_UNPAID_ABSENCE is not available here,
    because the API does not receive unpaid-absence fields."""
    if d["present_days"] > d["scheduled_days"]:
        return "IMPOSSIBLE_HOURS", f"Present days ({d['present_days']}) exceed scheduled days ({d['scheduled_days']})", True
    if d["avg_hours_worked"] > 14:
        return "IMPOSSIBLE_HOURS", f"Average day of {d['avg_hours_worked']:.1f} hours is not possible", True
    if d["present_days"] == 0 and d["scheduled_days"] > 0:
        return "NO_ATTENDANCE", "No presence recorded for the whole month", True
    if not model_flag:
        return "NO_ANOMALY", "No anomaly detected", False
    if d["late_arrivals"] >= 14:
        return "FREQUENT_LATE", f"{d['late_arrivals']} late arrivals this month", True
    return "PATTERN_SHIFT", "Attendance pattern differs sharply from other employees", True


def payroll_features(d):
    fx = d["monthly_fixed_gross"] or np.nan
    gp = d["gross_pay"] or np.nan
    ded_sum = d["pf_employee"] + d["esi_employee"] + d["professional_tax"] + d["tds"] + d["other_deductions"]
    return {
        "gross_vs_fixed": d["gross_pay"] / fx,
        "ded_ratio": d["total_deductions"] / gp,
        "net_ratio": d["net_pay"] / gp,
        "overtime_ratio": d["overtime_pay"] / fx,
        "variable_ratio": d["variable_pay"] / fx,
        "ded_sum_gap": d["total_deductions"] - ded_sum,
        "net_gap": d["gross_pay"] - d["total_deductions"] - d["net_pay"],
    }


def payroll_reason(d, f, model_flag):
    """Returns (reason_code, reason_text, money_at_risk, flagged).
    DUPLICATE_PAYMENT and FIXED_PAY_ABOVE_ROLE need other rows, so one payslip cannot show them."""
    rule_flag = d["net_pay"] <= 0 or abs(f["net_gap"]) > 1 or abs(f["ded_sum_gap"]) > 1
    if not (model_flag or rule_flag):
        return "NO_ANOMALY", "No anomaly detected", 0.0, False

    days = d["payable_days"] + d["lop_days"]
    earned = d["monthly_fixed_gross"] * d["payable_days"] / days if days > 0 else d["monthly_fixed_gross"]
    expected = earned + d["overtime_pay"] + d["variable_pay"]
    gvf = f["gross_vs_fixed"]
    has_ratio = not np.isnan(gvf)

    if d["gross_pay"] == 0:
        return "ZERO_PAY", "Active employee shows zero pay", round(earned, 2), True
    if d["net_pay"] < 0:
        return "NEGATIVE_NET_PAY", "Deductions exceed gross pay", round(-d["net_pay"], 2), True
    if has_ratio and gvf > 3:
        return "GROSS_ABOVE_NORM", f"Gross is {gvf:.1f}x the monthly fixed pay", round(max(d["gross_pay"] - expected, 0), 2), True
    if d["overtime_hours_paid"] > 50:
        share = (d["overtime_hours_paid"] - 50) / d["overtime_hours_paid"]
        return "OVERTIME_ABOVE_CAP", f"{d['overtime_hours_paid']:.0f} paid overtime hours exceeds the 50-hour cap", round(d["overtime_pay"] * share, 2), True
    if has_ratio and gvf < 0.9 and d["lop_days"] == 0:
        return "GROSS_BELOW_EXPECTED", "Gross is well below fixed pay with no leave without pay", round(max(expected - d["gross_pay"], 0), 2), True
    if abs(f["net_gap"]) > 1:
        return "NET_PAY_MISMATCH", f"Net pay differs from gross minus deductions by Rs {abs(f['net_gap']):,.0f}", round(abs(f["net_gap"]), 2), True
    if abs(f["ded_sum_gap"]) > 1:
        return "DEDUCTION_MISMATCH", "Total deductions do not equal the sum of the deductions", round(abs(f["ded_sum_gap"]), 2), True
    return "STATISTICAL_OUTLIER", "Unusual combination of pay ratios versus all other payslips", round(abs(d["gross_pay"] - expected), 2), True
