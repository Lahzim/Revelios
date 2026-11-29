"""Class access, disclosure and practice activity using an isolated database."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from db import store
from db.teacher_account import provision
from engine import core


@pytest.fixture
def classroom(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "class.sqlite"))
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.setenv("MEDLEARN_STUDENT_TOKENS", json.dumps({"s1": "one-student-token", "s2": "two-student-token"}))
    monkeypatch.setattr(store, "_conn", None)
    with TestClient(app) as client:
        yield client, {"X-Teacher-Key": provision("Dr Rivera")}, {"X-Teacher-Key": provision("Dr Lee")}
    store._conn.close()


def test_teacher_class_lifecycle(classroom):
    client, teacher, other = classroom
    student = {"X-Medlearn-Token": "one-student-token"}
    other_student = {"X-Medlearn-Token": "two-student-token"}
    payload = {"name": "Jo Lane", "age": 28, "presentation": "male", "personality": "anxious",
               "symptoms": "My wrist aches.\nIt began on Sunday."}
    dashboard = lambda headers: client.get("/teacher/workspace", headers=headers).json()
    assert client.get("/teacher/workspace", headers=student).status_code == 401
    assert client.post("/teacher/patients", headers=student, json=payload).status_code == 401
    assert client.post("/teacher/patients", headers=teacher, json={**payload, "age": 0}).status_code == 422
    patient = client.post("/teacher/patients", headers=teacher, json=payload)
    assert patient.status_code == 201
    pid = patient.json()["id"]
    assert dashboard(other)["patients"] == []
    assert dashboard(teacher)["patients"][0]["symptoms"] == payload["symptoms"]
    code = dashboard(teacher)["class_code"]
    assert client.get("/teacher/workspace", headers={"X-Teacher-Key": code}).status_code == 401
    join = {"display_name": "Ada", "class_code": code.lower()}
    assert client.put("/students/s1/class", json=join, headers=other_student).status_code == 403
    assert client.put("/students/s1/class", json={**join, "class_code": "invalid"}, headers=student).status_code == 404
    assert client.put("/students/s1/class", json=join, headers=student).status_code == 200
    cards = client.get("/students/s1/class", headers=student).json()["patients"]
    assert cards == [{"id": pid, "name": "Jo Lane", "age": 28, "presentation": "male"}]
    assert client.get("/students/s2/class", headers=other_student).json()["patients"] == []
    body = {"persona_id": pid, "case_id": "chest_tightness_draft", "mode": "voice"}
    assert client.post("/sessions", json={**body, "student_id": "s2"}, headers=other_student).status_code == 400
    result = client.post("/sessions", json={**body, "student_id": "s1"}, headers=student).json()
    assert result["instructions"] == "" and result["voice"] == "cedar"
    sid = result["session_id"]
    session = core.get_session(sid)
    assert session["case_id"] == pid
    prompt = core.patient_instructions(sid)
    assert all(word in prompt for word in ("Jo Lane", "28", "wrist aches", "Sunday", "uneasy"))
    assert all(word not in prompt for word in ("Sarah Carter", "tightness in my chest", "twenty a day", "husband Daniel"))
    assert client.post(f"/sessions/{sid}/end", headers=student, json={}).status_code == 200
    assert client.put("/students/s1/class", json=join, headers=student).status_code == 200
    row, = dashboard(teacher)["students"]
    assert (row["display_name"], row["sessions"], row["completed"]) == ("Ada", 1, 1)
    assert row["last_practice"] and dashboard(other)["students"] == []
    assert client.delete("/students/s1/class", headers=student).status_code == 200
    assert dashboard(teacher)["students"] == []
    assert client.post("/sessions", json={**body, "student_id": "s1"}, headers=student).status_code == 400
