from fastapi.testclient import TestClient

from app.main import app

anon = TestClient(app)  # no key on purpose
ATT = {"employee_id": "EMP-0001", "scheduled_days": 21, "present_days": 20, "avg_hours_worked": 8.5}


def test_health_is_public():
    assert anon.get("/v1/health").status_code == 200


def test_request_without_key_is_rejected():
    assert anon.post("/v1/anomaly/attendance", json=ATT).status_code == 401


def test_request_with_wrong_key_is_rejected():
    r = anon.post("/v1/anomaly/attendance", json=ATT, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401
