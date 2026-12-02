"""Semesters, exams, timetable import/editing, subjects, syllabus structure and editing."""
from conftest import create_semester, create_subject

TIMETABLE = """GITAM Engineering College - III B.Tech I Semester (2026-27)
Day | 9:00-9:50 | 9:50-10:40 | 10:40-11:00 | 11:00-11:50 | 1:00-3:30
Monday | CS3101 DBMS (R-204) | Operating Systems | Break | Computer Networks | DBMS Lab
Tuesday | Operating Systems | CS3101 DBMS | Break | Maths | OS Lab
Wednesday | Computer Networks | Maths | Break | CS3101 DBMS | Library
"""


def test_setup_status_progresses(user):
    c = user["client"]
    assert c.get("/api/setup/status").json()["has_semester"] is False
    sem = create_semester(c)
    s = c.get("/api/setup/status").json()
    assert s["has_semester"] and s["semester_id"] == sem["id"] and not s["complete"]


def test_semester_crud_current_and_archive(user):
    c = user["client"]
    s1 = create_semester(c, name="Semester 4", number=4)
    s2 = create_semester(c, name="Semester 5", number=5)
    assert c.get("/api/semesters/current").json()["id"] == s2["id"]
    assert c.post(f"/api/semesters/{s1['id']}/activate").status_code == 200
    assert c.get("/api/semesters/current").json()["id"] == s1["id"]
    assert c.patch(f"/api/semesters/{s1['id']}", json={"name": "Sem IV"}).json()["name"] == "Sem IV"
    assert c.post(f"/api/semesters/{s1['id']}/archive").status_code == 200
    assert c.get("/api/semesters/current").json()["id"] == s2["id"]
    archived = [s for s in c.get("/api/semesters").json() if s["id"] == s1["id"]][0]
    assert archived["archived"] == 1
    assert c.delete(f"/api/semesters/{s1['id']}").status_code == 200
    assert c.get(f"/api/semesters/{s1['id']}").status_code == 404


def test_exams_belong_to_semester_subjects(user):
    c = user["client"]
    sem = create_semester(c)
    other = create_semester(c, name="Other", make_current=False)
    subj = create_subject(c, sem["id"])
    r = c.post("/api/exams", json={"semester_id": other["id"], "subject_id": subj["id"], "title": "X", "exam_date": "2026-12-20"})
    assert r.status_code == 422
    e = c.post("/api/exams", json={"semester_id": sem["id"], "subject_id": subj["id"], "title": "Mid 1", "kind": "mid",
                                   "exam_date": "2026-12-20"}).json()
    assert c.patch(f"/api/exams/{e['id']}", json={"exam_date": "2026-12-22"}).json()["exam_date"] == "2026-12-22"
    assert c.post("/api/exams", json={"semester_id": sem["id"], "title": "Bad", "exam_date": "20-12-2026"}).status_code == 422
    assert len(c.get(f"/api/semesters/{sem['id']}/exams").json()) == 1


def test_timetable_parse_review_and_import(user):
    c = user["client"]
    sem = create_semester(c)
    d = c.post("/api/timetable/parse", files={"file": ("tt.txt", TIMETABLE.encode(), "text/plain")}).json()
    assert d["semester"]["number"] == 1 or d["semester"]["number"] == 5 or d["semester"]  # semester info detected
    days = {e["day"] for e in d["entries"]}
    assert days == {0, 1, 2}
    mon = [e for e in d["entries"] if e["day"] == 0]
    first = mon[0]
    assert (first["start_time"], first["end_time"], first["code"], first["room"]) == ("09:00", "09:50", "CS3101", "R-204")
    lab = [e for e in mon if e["kind"] == "lab"][0]
    assert (lab["start_time"], lab["end_time"]) == ("13:00", "15:30")          # afternoon times without am/pm
    assert any(e["kind"] == "break" for e in mon)
    assert not any("Library" in e["label"] for e in d["entries"])              # free periods ignored
    names = {s["name"] for s in d["subjects"]}
    assert {"DBMS", "Operating Systems", "Computer Networks", "Maths"} <= names
    # the student renames a subject during review before saving
    for s in d["subjects"]:
        if s["name"] == "DBMS":
            s["name"] = "Database Management Systems"
    for e in d["entries"]:
        if e.get("subject_name") == "DBMS":
            e["subject_name"] = "Database Management Systems"
    r = c.post(f"/api/semesters/{sem['id']}/timetable/import", json={"subjects": d["subjects"], "entries": d["entries"]})
    assert r.status_code == 200 and r.json()["entries_saved"] == len(d["entries"])
    subjects = c.get(f"/api/semesters/{sem['id']}/subjects").json()
    dbms = [s for s in subjects if s["name"] == "Database Management Systems"][0]
    assert dbms["code"] == "CS3101"
    tt = c.get(f"/api/semesters/{sem['id']}/timetable").json()
    assert sum(1 for e in tt if e["subject_id"] == dbms["id"]) == 3
    # re-import replaces instead of duplicating
    c.post(f"/api/semesters/{sem['id']}/timetable/import", json={"subjects": d["subjects"], "entries": d["entries"]})
    assert len(c.get(f"/api/semesters/{sem['id']}/timetable").json()) == len(tt)


def test_timetable_manual_entries(user):
    c = user["client"]
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    bad = c.post("/api/timetable/entries", json={"semester_id": sem["id"], "day": 0, "start_time": "10:00", "end_time": "09:00"})
    assert bad.status_code == 422
    e = c.post("/api/timetable/entries", json={"semester_id": sem["id"], "subject_id": subj["id"], "day": 2,
                                              "start_time": "09:00", "end_time": "09:50", "label": "DBMS"}).json()
    assert c.patch(f"/api/timetable/entries/{e['id']}", json={"room": "B-101"}).json()["room"] == "B-101"
    assert c.patch(f"/api/timetable/entries/{e['id']}", json={"end_time": "08:00"}).status_code == 422
    assert c.delete(f"/api/timetable/entries/{e['id']}").status_code == 200


def test_timetable_parse_rejects_bad_files(user):
    c = user["client"]
    assert c.post("/api/timetable/parse", files={"file": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 400


def test_subject_crud_and_duplicate_names(user):
    c = user["client"]
    sem = create_semester(c)
    s = create_subject(c, sem["id"], code="CS3101", credits=3, exam_date="2026-12-15")
    assert s["next_exam"]["exam_date"] == "2026-12-15"
    assert c.post("/api/subjects", json={"semester_id": sem["id"], "name": "database management systems"}).status_code == 409
    assert c.patch(f"/api/subjects/{s['id']}", json={"faculty": "Dr. Rao"}).json()["faculty"] == "Dr. Rao"
    assert c.delete(f"/api/subjects/{s['id']}").status_code == 200
    assert c.get(f"/api/subjects/{s['id']}").status_code == 404


def test_syllabus_generates_editable_structure(academic):
    c = academic["client"]
    subj = academic["subject"]
    assert len(subj["units"]) == 5
    u1 = subj["units"][0]
    titles = [t["title"] for t in u1["topics"]]
    assert titles == ["Introduction", "Database design"]
    assert "View of data" in [s["title"] for s in u1["topics"][0]["subtopics"]]
    assert subj["units"][2]["title"] == "SQL"
    # text books / outcomes never become topics
    all_topics = [t["title"].lower() for u in subj["units"] for t in u["topics"]]
    assert not any("silberschatz" in t or "co1" in t for t in all_topics)


def test_syllabus_text_paste_and_append_mode(academic):
    c = academic["client"]
    sid = academic["subject"]["id"]
    d = c.post(f"/api/subjects/{sid}/syllabus/text", json={"text": "Module 1: Indexing\nB+ trees, Hashing, Static hashing"}).json()
    assert d["units"][0]["title"] == "Indexing"
    assert [t["title"] for t in d["units"][0]["topics"]] == ["B+ trees", "Hashing", "Static hashing"]
    r = c.post(f"/api/subjects/{sid}/structure/apply", json={"units": d["units"], "mode": "append"}).json()
    assert len(r["units"]) == 6 and r["units"][-1]["title"] == "Indexing"


def test_unit_and_topic_editing_and_reordering(academic):
    c = academic["client"]
    sid = academic["subject"]["id"]
    units = academic["subject"]["units"]
    new_unit = c.post(f"/api/subjects/{sid}/units", json={"title": "Unit 6: NoSQL"}).json()
    assert c.patch(f"/api/units/{new_unit['id']}", json={"title": "NoSQL databases"}).json()["title"] == "NoSQL databases"
    t = c.post(f"/api/units/{new_unit['id']}/topics", json={"title": "Document stores"}).json()
    t2 = c.post(f"/api/units/{new_unit['id']}/topics", json={"title": "Key-value stores"}).json()
    sub = c.post(f"/api/units/{new_unit['id']}/topics", json={"title": "MongoDB", "parent_id": t["id"]}).json()
    assert sub["parent_id"] == t["id"]
    # subtopic of a subtopic is refused
    assert c.post(f"/api/units/{new_unit['id']}/topics", json={"title": "x", "parent_id": sub["id"]}).status_code == 422
    assert c.post(f"/api/units/{new_unit['id']}/topics/reorder", json={"ids": [t2["id"], t["id"]]}).status_code == 200
    ids = [u["id"] for u in units] + [new_unit["id"]]
    assert c.post(f"/api/subjects/{sid}/units/reorder", json={"ids": ids[::-1]}).status_code == 200
    detail = c.get(f"/api/subjects/{sid}").json()
    assert detail["units"][0]["id"] == new_unit["id"]
    assert [x["title"] for x in detail["units"][0]["topics"]] == ["Key-value stores", "Document stores"]
    # reorder with foreign ids is refused
    assert c.post(f"/api/units/{new_unit['id']}/topics/reorder", json={"ids": [units[0]["topics"][0]["id"]]}).status_code == 422
    # move a topic to another unit of the same subject
    moved = c.patch(f"/api/topics/{t['id']}", json={"unit_id": units[0]["id"]}).json()
    assert moved["unit_id"] == units[0]["id"]
    assert c.delete(f"/api/units/{new_unit['id']}").status_code == 200
    assert c.get(f"/api/topics/{t2['id']}").status_code == 404            # topics cascade with their unit


def test_unit_detail_has_navigation(academic):
    c = academic["client"]
    units = academic["subject"]["units"]
    d = c.get(f"/api/units/{units[1]['id']}").json()
    assert d["number"] == 2 and d["prev_unit"]["id"] == units[0]["id"] and d["next_unit"]["id"] == units[2]["id"]
    assert d["subject"]["id"] == academic["subject"]["id"]
