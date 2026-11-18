import os
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, headers={"X-API-Key": os.environ["CORTEXHR_API_KEY"]})

OFFICIAL = {"anomaly_score", "flagged", "reason_code", "reason_text", "money_at_risk", "model_version"}

NORMAL_ATT = {"employee_id": "EMP-0001", "scheduled_days": 21, "present_days": 20,
              "wfh_days": 5, "late_arrivals": 1, "avg_hours_worked": 8.5, "overtime_hours": 0}

NEGATIVE_NET = {"employee_id": "EMP-0002", "monthly_fixed_gross": 50000, "payable_days": 30,
                "lop_days": 0, "gross_pay": 50000, "total_deductions": 80000, "net_pay": -30000}

ZERO_PAY = {"employee_id": "EMP-0003", "monthly_fixed_gross": 40000, "payable_days": 30,
            "lop_days": 0, "gross_pay": 0, "total_deductions": 0, "net_pay": 0}


def test_health_is_ok():
    r = client.get("/v1/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_attendance_returns_official_format():
    r = client.post("/v1/anomaly/attendance", json=NORMAL_ATT)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == OFFICIAL
    assert 0 <= body["anomaly_score"] <= 1
    assert body["money_at_risk"] is None  # attendance has no money amount


def test_attendance_impossible_days_are_flagged():
    row = {**NORMAL_ATT, "present_days": 25, "scheduled_days": 20}
    body = client.post("/v1/anomaly/attendance", json=row).json()
    assert body["flagged"] is True and body["reason_code"] == "IMPOSSIBLE_HOURS"


def test_payroll_negative_net_has_money_at_risk():
    body = client.post("/v1/anomaly/payroll", json=NEGATIVE_NET).json()
    assert set(body) == OFFICIAL
    assert body["flagged"] is True and body["reason_code"] == "NEGATIVE_NET_PAY"
    assert body["money_at_risk"] == 30000


def test_payroll_zero_pay_is_flagged():
    body = client.post("/v1/anomaly/payroll", json=ZERO_PAY).json()
    assert body["flagged"] is True and body["reason_code"] == "ZERO_PAY"


def test_bad_input_returns_422():
    bad_att = {**NORMAL_ATT, "present_days": -1}          # below the allowed minimum
    r1 = client.post("/v1/anomaly/attendance", json=bad_att)
    assert r1.status_code == 422
    assert "present_days" in str(r1.json()["detail"])

    bad_pay = {**NEGATIVE_NET, "gross_pay": "abc"}         # text instead of a number
    r2 = client.post("/v1/anomaly/payroll", json=bad_pay)
    assert r2.status_code == 422

    missing = {k: v for k, v in NORMAL_ATT.items() if k != "avg_hours_worked"}  # missing field
    assert client.post("/v1/anomaly/attendance", json=missing).status_code == 422


def test_batch_limit_is_enforced():
    ok = client.post("/v1/anomaly/attendance/batch", json={"items": [NORMAL_ATT] * 3})
    assert ok.status_code == 200 and len(ok.json()) == 3
    too_many = client.post("/v1/anomaly/attendance/batch", json={"items": [NORMAL_ATT] * 501})
    assert too_many.status_code == 422
    empty = client.post("/v1/anomaly/attendance/batch", json={"items": []})
    assert empty.status_code == 422
