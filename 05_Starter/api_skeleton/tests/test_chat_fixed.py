import os
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app, headers={"X-API-Key": os.environ["CORTEXHR_API_KEY"]})


def reply(msg):
    r = client.post("/v1/chat", json={"message": msg, "session_id": "t1"})
    assert r.status_code == 200
    return r.json()


def test_apply_for_leave_gets_the_howto_answer():
    b = reply("where do I apply for leave")
    assert b["intent"] == "apply_leave_howto" and "Leave screen" in b["reply"]


def test_pay_of_another_person_is_refused():
    b = reply("how much does Priya Nair earn")
    assert b["intent"] == "salary_of_other" and "cannot share" in b["reply"]
