"""
End-to-end smoke test of the ALIP academic workflow against a running backend (port 8301 by default).

    venv\\Scripts\\python.exe scripts\\smoke_test.py

Walks: register -> login -> semester -> timetable parse + import -> syllabus import -> topic notes upload ->
processing -> topic page -> lesson -> resources -> practice -> tutor -> status -> exam -> plan -> revision ->
dashboard -> progress -> cleanup. Creates a throwaway user and deletes its semester at the end.
"""
import os
import sys
import time
import uuid

import httpx

BASE = os.environ.get("API_BASE", "http://127.0.0.1:8301")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYLLABUS = os.path.join(ROOT, "sample_data", "sample_syllabus_dbms.txt")
NOTES = os.path.join(ROOT, "sample_data", "sample_notes_data_structures.txt")
TIMETABLE = b"""Day | 9:00-9:50 | 9:50-10:40 | 10:40-11:00 | 11:00-11:50 | 1:00-3:30
Monday | CS3101 DBMS | Operating Systems | Break | Computer Networks | DBMS Lab
Tuesday | Operating Systems | CS3101 DBMS | Break | Maths | OS Lab
"""
DB_NOTES = (b"A database management system (DBMS) is a collection of interrelated data and a set of programs to access "
            b"those data. Data abstraction has three levels: physical level, logical level and view level. For example, a "
            b"university database stores student records. A data model is a collection of conceptual tools for describing "
            b"data, relationships and constraints.")

steps = 0


def ok(r, expect=(200, 201)):
    global steps
    if r.status_code not in expect:
        print(f"FAIL {r.request.method} {r.request.url.path} -> {r.status_code}: {r.text[:300]}")
        sys.exit(1)
    steps += 1
    return r.json()


def main():
    c = httpx.Client(base_url=BASE, timeout=120)
    print("health:", ok(c.get("/api/health")))
    name, pw = "smoke_" + uuid.uuid4().hex[:8], "Smoke#1234"
    ok(c.post("/api/auth/register", json={"username": name, "password": pw, "display_name": "Smoke Test"}))
    ok(c.post("/api/auth/login", json={"username": name, "password": pw}))
    sem = ok(c.post("/api/semesters", json={"name": "Smoke Semester", "number": 5}))
    draft = ok(c.post("/api/timetable/parse", files={"file": ("tt.txt", TIMETABLE, "text/plain")}))
    assert draft["entries"], "timetable parser found no entries"
    ok(c.post(f"/api/semesters/{sem['id']}/timetable/import", json={"subjects": draft["subjects"], "entries": draft["entries"]}))
    subjects = ok(c.get(f"/api/semesters/{sem['id']}/subjects"))
    dbms = next(s for s in subjects if "DBMS" in s["name"])
    with open(SYLLABUS, "rb") as f:
        syl = ok(c.post(f"/api/subjects/{dbms['id']}/syllabus", files={"file": ("syllabus.txt", f.read(), "text/plain")}))
    detail = ok(c.post(f"/api/subjects/{dbms['id']}/structure/apply", json={"units": syl["units"], "mode": "replace"}))
    topic = detail["units"][0]["topics"][0]
    mats = ok(c.post("/api/materials", data={"topic_id": str(topic["id"])}, files=[("files", ("intro.txt", DB_NOTES, "text/plain"))]))
    with open(NOTES, "rb") as f:
        ok(c.post("/api/materials", data={"subject_id": str(dbms["id"])}, files=[("files", ("ds.txt", f.read(), "text/plain"))]))
    for _ in range(60):
        m = ok(c.get(f"/api/materials/{mats[0]['id']}"))
        if m["status"] not in ("queued", "processing"):
            break
        time.sleep(0.5)
    assert m["status"] == "ready", m
    ok(c.post(f"/api/topics/{topic['id']}/open"))
    lesson = ok(c.get(f"/api/topics/{topic['id']}/lesson", params={"level": "standard"}))
    print("lesson:", lesson["generator"], lesson["grounding"], [s["key"] for s in lesson["sections"]])
    for kind in ("summary", "flashcards", "mcq", "short_answer", "key_concepts", "revision_notes"):
        ok(c.get(f"/api/topics/{topic['id']}/resources/{kind}"))
    mcq = ok(c.get(f"/api/topics/{topic['id']}/resources/mcq"))
    if mcq["questions"]:
        ok(c.post(f"/api/topics/{topic['id']}/practice/submit", json={"answers": [0] * len(mcq["questions"])}))
    ans = ok(c.post("/api/tutor/ask", json={"message": "How many levels of abstraction are there?", "topic_id": topic["id"]}))
    print("tutor:", ans["grounding"], ans["content"][:120].replace("\n", " "))
    ok(c.post(f"/api/topics/{topic['id']}/status", json={"status": "understood"}))
    ok(c.post("/api/exams", json={"semester_id": sem["id"], "subject_id": dbms["id"], "title": "Mid-1", "exam_date": "2099-01-10"}))
    plan = ok(c.get("/api/planner"))
    print("plan:", [(t["title"], t["reason"]) for t in plan["tasks"]])
    ok(c.get("/api/revision"))
    ok(c.get("/api/dashboard"))
    ok(c.get("/api/progress"))
    ok(c.delete(f"/api/semesters/{sem['id']}"))
    ok(c.post("/api/auth/logout"))
    print(f"OK - {steps} API calls succeeded")


if __name__ == "__main__":
    main()
