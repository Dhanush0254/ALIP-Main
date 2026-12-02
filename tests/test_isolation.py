"""Every student's academic data is private: other users get 404 for every id-addressed route."""
from fastapi.testclient import TestClient

from backend.main import app as api_app
from conftest import DBMS_NOTES, apply_syllabus, create_semester, create_subject, make_user, upload_material


def test_users_cannot_read_or_modify_each_others_data():
    with TestClient(api_app) as a_client, TestClient(api_app) as b_client:
        a = make_user(a_client)
        make_user(b_client)
        ca, cb = a["client"], b_client
        sem = create_semester(ca)
        subj = create_subject(ca, sem["id"])
        detail = apply_syllabus(ca, subj["id"])
        unit = detail["units"][0]
        topic = unit["topics"][0]
        mat = upload_material(ca, DBMS_NOTES, "private.txt", topic_id=topic["id"]).json()[0]
        exam = ca.post("/api/exams", json={"semester_id": sem["id"], "title": "Mid", "exam_date": "2026-12-20"}).json()
        entry = ca.post("/api/timetable/entries", json={"semester_id": sem["id"], "day": 0, "start_time": "09:00",
                                                         "end_time": "10:00", "label": "DBMS"}).json()
        note = ca.post(f"/api/topics/{topic['id']}/saved", json={"title": "n", "content": "c"}).json()
        task = ca.post("/api/planner/tasks", json={"topic_id": topic["id"], "scheduled_date": "2099-01-01"}).json()

        denied = [
            cb.get(f"/api/semesters/{sem['id']}"), cb.patch(f"/api/semesters/{sem['id']}", json={"name": "x"}),
            cb.get(f"/api/subjects/{subj['id']}"), cb.delete(f"/api/subjects/{subj['id']}"),
            cb.get(f"/api/units/{unit['id']}"), cb.post(f"/api/units/{unit['id']}/topics", json={"title": "x"}),
            cb.get(f"/api/topics/{topic['id']}"), cb.get(f"/api/topics/{topic['id']}/lesson"),
            cb.get(f"/api/topics/{topic['id']}/resources/summary"), cb.post(f"/api/topics/{topic['id']}/status", json={"status": "understood"}),
            cb.get(f"/api/materials/{mat['id']}"), cb.get(f"/api/materials/{mat['id']}/file"), cb.delete(f"/api/materials/{mat['id']}"),
            cb.patch(f"/api/exams/{exam['id']}", json={"title": "x"}), cb.delete(f"/api/timetable/entries/{entry['id']}"),
            cb.delete(f"/api/saved/{note['id']}"), cb.patch(f"/api/planner/tasks/{task['id']}", json={"status": "done"}),
            cb.post("/api/tutor/ask", json={"message": "hi", "topic_id": topic["id"]}),
            cb.post(f"/api/revision/{topic['id']}/review", json={"rating": "good"}),
            upload_material(cb, b"Intruder notes about something.", "x.txt", topic_id=topic["id"]),
            cb.post("/api/exams", json={"semester_id": sem["id"], "title": "x", "exam_date": "2026-12-20"}),
        ]
        assert [r.status_code for r in denied] == [404] * len(denied)
        assert cb.get("/api/materials").json() == [] and cb.get("/api/semesters").json() == []
        assert cb.get("/api/dashboard").json()["semester"] is None
        # B's tutor never retrieves A's notes
        bsem = create_semester(cb)
        bsub = create_subject(cb, bsem["id"])
        ans = cb.post("/api/tutor/ask", json={"message": "levels of data abstraction", "subject_id": bsub["id"]}).json()
        assert ans["grounding"] == "none"
        # A's data is untouched
        assert ca.get(f"/api/materials/{mat['id']}").status_code == 200
