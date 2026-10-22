import pandas as pd

OBS_DATE = "2025-09-30"

ATT_COLS = ["attendance_rate", "late_arrivals", "unpaid_absence_days", "overtime_hours"]
PAY_COLS = ["lop_days", "overtime_hours_paid", "net_pay"]


def summarise_monthly(df, cols, prefix, obs_date=OBS_DATE, n_months=3):
    """Average of the last n_months up to obs_date, one row per employee."""
    df = df.copy()
    df["month"] = pd.to_datetime(df["month"])
    df = df[df["month"] <= pd.Timestamp(obs_date)]
    last = df.sort_values("month").groupby("employee_id").tail(n_months)
    out = last.groupby("employee_id")[cols].mean().add_prefix(prefix)
    return out.reset_index()


def add_monthly_features(df, att, pay):
    """Left-join attendance and payroll summaries onto the attrition rows."""
    out = df.merge(summarise_monthly(att, ATT_COLS, "att_"), on="employee_id", how="left")
    out = out.merge(summarise_monthly(pay, PAY_COLS, "pay_"), on="employee_id", how="left")
    return out


from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET = "left_within_12m"
LEAKS = ["exit_date", "resignation_date", "exit_reason", "exit_interview_done",
         "fnf_settlement_amount", "voluntary_left_within_12m"]
IDS_DATES = ["row_id", "employee_id", "observation_date", "source"]
DROP = [TARGET] + LEAKS + IDS_DATES


def _num_cols(df):
    return [c for c in df.select_dtypes("number").columns if c not in DROP]


def _cat_cols(df):
    return [c for c in df.select_dtypes(exclude="number").columns if c not in DROP]


def build_pipeline():
    """Numbers: fill missing (+ missing flag) and scale. Text: fill and one-hot encode."""
    num = Pipeline([
        ("fill", SimpleImputer(strategy="median", add_indicator=True)),
        ("scale", StandardScaler()),
    ])
    cat = Pipeline([
        ("fill", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    return Pipeline([
        ("columns", ColumnTransformer(
            [("num", num, _num_cols), ("cat", cat, _cat_cols)],
            remainder="drop",
        )),
    ])


def add_features(df, att, pay):
    """Monthly summaries plus one new feature: no raise in the last 12 months."""
    out = add_monthly_features(df, att, pay)
    out["no_raise_12m"] = (out["months_since_last_raise"] > 12).astype(int)
    return out
