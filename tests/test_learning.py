"""Topic learning page, lessons per level, caching, resources, practice, tutor context, progress signals, sessions."""
from backend.database import connect
from conftest import DBMS_NOTES, upload_material


def _with_notes(academic):
    c = academic["client"]
    upload_material(c, DBMS_NOTES, "intro.txt", topic_id=academic["topic"]["id"])
    return c, academic["topic"]["id"]


def test_topic_detail_context_and_navigation(academic):
    c, tid = _with_notes(academic)
    d = c.get(f"/api/topics/{tid}").json()
    assert d["title"] == "Introduction" and d["unit"]["number"] == 1 and d["subject"]["id"] == academic["subject"]["id"]
    assert d["prev_topic"] is None and d["next_topic"]["title"] == "Database design"
    assert len(d["subtopics"]) == 5 and d["material_count"] == 1
    assert d["progress"]["status"] == "not_started"
    # a subtopic id resolves to its parent's learning page
    assert c.get(f"/api/topics/{d['subtopics'][0]['id']}").json()["id"] == tid


def test_opening_never_marks_understood(academic):
    c, tid = _with_notes(academic)
    for _ in range(3):
        p = c.post(f"/api/topics/{tid}/open").json()
    assert p["status"] == "learning" and p["open_count"] == 3
    s = c.post("/api/sessions/start", json={"topic_id": tid}).json()
    c.post(f"/api/sessions/{s['id']}/end", json={"active_seconds": 3600})
    assert c.get(f"/api/topics/{tid}").json()["progress"]["status"] == "learning"


def test_session_time_is_capped_by_wall_clock(academic):
    c, tid = _with_notes(academic)
    s = c.post("/api/sessions/start", json={"topic_id": tid}).json()
    ended = c.post(f"/api/sessions/{s['id']}/end", json={"active_seconds": 5000}).json()
    assert ended["duration_sec"] <= 5          # client can't claim more time than actually passed


def test_lesson_levels_are_grounded_and_cached(academic):
    c, tid = _with_notes(academic)
    std = c.get(f"/api/topics/{tid}/lesson", params={"level": "standard"}).json()
    assert std["generator"] == "extractive" and std["grounding"] == "notes" and not std["cached"]
    keys = [s["key"] for s in std["sections"]]
    assert keys[0] == "introduction" and "key_points" in keys and "summary" in keys
    assert std["sources"][0]["doc_name"] == "intro"
    notes = DBMS_NOTES.decode()
    for s in std["sections"]:
        if s["origin"] == "notes" and s.get("body"):
            for sentence in s["body"].split(". ")[:2]:
                assert sentence.strip(". ")[:40] in notes          # extractive text is copied from the notes, never invented
    exam = c.get(f"/api/topics/{tid}/lesson", params={"level": "exam"}).json()
    assert "exam_questions" in [s["key"] for s in exam["sections"]]
    assert c.get(f"/api/topics/{tid}/lesson", params={"level": "standard"}).json()["cached"] is True
    # new material for the topic invalidates the cache
    upload_material(c, b"A database schema is the logical design of the database.", "more.txt", topic_id=tid)
    assert c.get(f"/api/topics/{tid}/lesson", params={"level": "standard"}).json()["cached"] is False
    assert c.get(f"/api/topics/{tid}/lesson", params={"level": "bogus"}).status_code == 422


def test_lesson_without_material_is_honest(academic):
    c = academic["client"]
    tid = academic["subject"]["units"][4]["topics"][0]["id"]
    d = c.get(f"/api/topics/{tid}/lesson").json()
    assert d["grounding"] == "none" and d["sections"] == [] and "Upload" in d["notice"]
    r = c.get(f"/api/topics/{tid}/resources/flashcards").json()
    assert r["empty"] and "Upload" in r["notice"]


def test_resources_generated_cached_and_mcq_answers_hidden(academic):
    c, tid = _with_notes(academic)
    for kind in ("summary", "key_concepts", "flashcards", "short_answer", "revision_notes"):
        r = c.get(f"/api/topics/{tid}/resources/{kind}").json()
        assert not r["empty"], kind
    mcq = c.get(f"/api/topics/{tid}/resources/mcq").json()
    assert mcq["questions"] and all("answer_index" not in q for q in mcq["questions"])
    again = c.get(f"/api/topics/{tid}/resources/mcq").json()
    assert again["cached"] and again["questions"] == mcq["questions"]
    conn = connect()
    n = conn.execute("SELECT COUNT(*) FROM generated_resources WHERE topic_id = ? AND kind = 'mcq'", (tid,)).fetchone()[0]
    key = [q["answer_index"] for q in __import__("json").loads(conn.execute(
        "SELECT content FROM generated_resources WHERE topic_id = ? AND kind='mcq'", (tid,)).fetchone()[0])["questions"]]
    conn.close()
    assert n == 1
    perfect = c.post(f"/api/topics/{tid}/practice/submit", json={"answers": key}).json()
    assert perfect["score_pct"] == 100
    wrong = [(k + 1) % 4 for k in key]
    c.post(f"/api/topics/{tid}/status", json={"status": "understood"})
    res = c.post(f"/api/topics/{tid}/practice/submit", json={"answers": wrong}).json()
    assert res["score_pct"] == 0 and res["progress"]["status"] == "needs_revision" and res["note"]


def test_status_changes_and_revision_schedule(academic):
    c, tid = _with_notes(academic)
    p = c.post(f"/api/topics/{tid}/status", json={"status": "confused"}, params={"date": "2026-12-01"}).json()
    assert p["status"] == "confused" and p["status_source"] == "manual"
    p = c.post(f"/api/topics/{tid}/status", json={"status": "understood"}, params={"date": "2026-12-01"}).json()
    assert p["status"] == "understood" and p["revision"]["due_date"] == "2026-12-02"
    # when the revision date arrives the topic shows as needing revision, with the reason
    d = c.get(f"/api/topics/{tid}", params={"date": "2026-12-02"}).json()
    assert d["progress"]["status"] == "needs_revision" and "due" in d["progress"]["status_reason"]
    assert c.post(f"/api/topics/{tid}/status", json={"status": "mastered"}).status_code == 422


def test_saved_explanations(academic):
    c, tid = _with_notes(academic)
    n = c.post(f"/api/topics/{tid}/saved", json={"title": "Levels of abstraction", "content": "Physical, logical, view"}).json()
    assert [x["id"] for x in c.get(f"/api/topics/{tid}/saved").json()] == [n["id"]]
    assert c.get("/api/saved").json()[0]["topic_title"] == "Introduction"
    assert c.delete(f"/api/saved/{n['id']}").status_code == 200


def test_tutor_uses_topic_context_without_restating_it(academic):
    c, tid = _with_notes(academic)
    a = c.post("/api/tutor/ask", json={"message": "how many levels are there?", "topic_id": tid}).json()
    assert a["grounding"] == "notes" and "three levels" in a["content"] and a["sources"][0]["doc_name"] == "intro"
    ex = c.post("/api/tutor/ask", json={"message": "example please", "intent": "example", "topic_id": tid}).json()
    assert "For example" in ex["content"]
    hist = c.get("/api/tutor/history", params={"topic_id": tid}).json()
    assert [m["role"] for m in hist] == ["user", "assistant", "user", "assistant"]
    assert c.get(f"/api/topics/{tid}").json()["progress"]["doubts_asked"] == 2
    # different threads per context
    assert c.get("/api/tutor/history", params={"subject_id": academic["subject"]["id"]}).json() == []
    assert c.delete("/api/tutor/history", params={"topic_id": tid}).status_code == 200
    assert c.get("/api/tutor/history", params={"topic_id": tid}).json() == []


def test_tutor_does_not_invent_answers_offline(academic):
    c, tid = _with_notes(academic)
    a = c.post("/api/tutor/ask", json={"message": "explain photosynthesis in plants", "topic_id": tid}).json()
    assert a["grounding"] == "none" and "couldn't find" in a["content"]


def test_activity_is_logged(academic):
    c, tid = _with_notes(academic)
    c.post(f"/api/topics/{tid}/open")
    c.get(f"/api/topics/{tid}/lesson")
    c.post(f"/api/topics/{tid}/events", json={"kind": "material_viewed"})
    assert c.post(f"/api/topics/{tid}/events", json={"kind": "hacked"}).status_code == 422
    kinds = [h["kind"] for h in c.get("/api/progress").json()["history"]]
    assert {"topic_opened", "explanation_viewed", "material_viewed"} <= set(kinds)
