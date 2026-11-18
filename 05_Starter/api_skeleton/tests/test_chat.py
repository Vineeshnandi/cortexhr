import os
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, headers={"X-API-Key": os.environ["CORTEXHR_API_KEY"]})


def chat(message, session="s1"):
    return client.post("/v1/chat", json={"message": message, "session_id": session})


def test_chat_returns_official_fields():
    r = chat("what is my leave balance")
    assert r.status_code == 200
    assert set(r.json()) == {"intent", "reply", "slots"}


def test_chat_greeting():
    body = chat("hello").json()
    assert body["intent"] == "greet" and "help" in body["reply"].lower()


def test_chat_answers_a_faq_question():
    body = chat("wat is the pf contribution").json()
    assert body["intent"] == "pf_info" and "12% of basic" in body["reply"]


def test_chat_unknown_text_gets_polite_fallback():
    body = chat("blah blah zzzz").json()
    assert body["intent"] == "unsure"
    assert "not sure" in body["reply"] and "payroll@znova-demo.example" in body["reply"]


def test_chat_personal_question_is_not_answered_yet():
    body = chat("what is my leave balance").json()
    assert "cannot look up" in body["reply"]


def test_chat_bad_input_returns_422():
    assert client.post("/v1/chat", json={"message": "", "session_id": "s1"}).status_code == 422
    assert client.post("/v1/chat", json={"message": "hi"}).status_code == 422
    assert client.post("/v1/chat", json={"message": "x" * 501, "session_id": "s1"}).status_code == 422
