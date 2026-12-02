"""Study preferences, daily plan generation/adaptation, spaced revision, dashboard and progress analytics."""
from conftest import create_semester, create_subject

TODAY = "2026-12-01"  # a Tuesday


def _prefs(c, minutes=120, max_tasks=5):
    r = c.put("/api/preferences", json={"weekday_minutes": [minutes] * 7, "preferred_time": "evening", "session_minutes": 45,
                                        "max_tasks": max_tasks, "revision_intervals": [1, 3, 7, 14, 30], "goal": ""})
    assert r.status_code == 200
    return r.json()


def test_preferences_validation(user):
    c = user["client"]
    p = c.get("/api/preferences").json()
    assert len(p["weekday_minutes"]) == 7 and p["revision_intervals"] == [1, 3, 7, 14, 30]
    bad = {**p, "revision_intervals": [7, 3]}
    assert c.put("/api/preferences", json=bad).status_code == 422
    assert c.put("/api/preferences", json={**p, "weekday_minutes": [60] * 6}).status_code == 422


def test_plan_needs_setup_then_fits_budget_with_reasons(user):
    c = user["client"]
    assert "semester" in c.get("/api/planner", params={"today": TODAY}).json()["message"].lower()
    from conftest import apply_syllabus
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    assert "syllabus" in c.get("/api/planner", params={"today": TODAY}).json()["message"].lower()
    apply_syllabus(c, subj["id"])
    _prefs(c, minutes=90, max_tasks=5)
    p = c.post("/api/planner/regenerate", params={"today": TODAY}).json()
    assert p["budget_minutes"] == 90 and 0 < p["planned_minutes"] <= 100 and len(p["tasks"]) <= 5
    assert all(t["reason"] for t in p["tasks"])
    assert p["tasks"][0]["topic_title"] == "Introduction"           # syllabus order when nothing else is urgent


def test_plan_priorities_follow_signals(academic):
    c = academic["client"]
    _prefs(c, minutes=240, max_tasks=8)
    units = academic["subject"]["units"]
    confused = units[3]["topics"][0]
    c.post(f"/api/topics/{confused['id']}/status", json={"status": "confused"}, params={"date": TODAY})
    started = units[2]["topics"][0]
    c.post(f"/api/topics/{started['id']}/open", params={"date": TODAY})
    p = c.post("/api/planner/regenerate", params={"today": TODAY}).json()
    kinds = [(t["topic_id"], t["kind"]) for t in p["tasks"]]
    assert kinds[0] == (confused["id"], "clarify") and "confusing" in p["tasks"][0]["reason"]
    assert (started["id"], "continue") in kinds


def test_exam_urgency_boosts_subject(user):
    c = user["client"]
    from conftest import apply_syllabus
    sem = create_semester(c)
    a = create_subject(c, sem["id"], name="Database Management Systems")
    b = create_subject(c, sem["id"], name="Compiler Design")
    apply_syllabus(c, a["id"])
    apply_syllabus(c, b["id"])
    c.post("/api/exams", json={"semester_id": sem["id"], "subject_id": b["id"], "title": "CD Mid-1", "exam_date": "2026-12-04"})
    _prefs(c, minutes=60, max_tasks=2)
    p = c.post("/api/planner/regenerate", params={"today": TODAY}).json()
    assert p["tasks"][0]["subject_id"] == b["id"] and "in 3 days" in p["tasks"][0]["reason"]


def test_complete_skip_reschedule_and_regenerate_adapts(academic):
    c = academic["client"]
    _prefs(c, minutes=200, max_tasks=4)
    tasks = c.get("/api/planner", params={"today": TODAY}).json()["tasks"]
    done, skipped, moved = tasks[0], tasks[1], tasks[2]
    r = c.patch(f"/api/planner/tasks/{done['id']}", json={"status": "done"}, params={"today": TODAY}).json()
    assert r["status"] == "done" and r["completed_at"]
    c.patch(f"/api/planner/tasks/{skipped['id']}", json={"status": "skipped"}, params={"today": TODAY})
    assert c.patch(f"/api/planner/tasks/{moved['id']}", json={"scheduled_date": "2026-11-20"}, params={"today": TODAY}).status_code == 422
    c.patch(f"/api/planner/tasks/{moved['id']}", json={"scheduled_date": "2026-12-03"}, params={"today": TODAY})
    p = c.post("/api/planner/regenerate", params={"today": TODAY}).json()
    ids = {t["id"]: t for t in p["tasks"]}
    assert ids[done["id"]]["status"] == "done" and ids[skipped["id"]]["status"] == "skipped"   # history kept
    assert moved["id"] not in ids and moved["topic_id"] not in [t["topic_id"] for t in p["tasks"]]
    later = c.get("/api/planner", params={"today": TODAY, "date": "2026-12-03"}).json()
    assert any(t["id"] == moved["id"] and t["original_date"] == TODAY for t in later["tasks"])
    week = c.get("/api/planner/week", params={"today": TODAY}).json()
    assert len(week) == 7 and sum(d["tasks"] for d in week) >= len(p["tasks"])


def test_zero_budget_day_plans_nothing(academic):
    c = academic["client"]
    _prefs(c, minutes=0)
    p = c.post("/api/planner/regenerate", params={"today": TODAY}).json()
    assert p["tasks"] == [] and "No study time" in p["message"]


def test_manual_task_and_duplicates(academic):
    c = academic["client"]
    tid = academic["topic"]["id"]
    t = c.post("/api/planner/tasks", json={"topic_id": tid, "scheduled_date": "2026-12-05", "kind": "revise"}, params={"today": TODAY})
    assert t.status_code == 201 and t.json()["manual"] == 1
    assert c.post("/api/planner/tasks", json={"topic_id": tid, "scheduled_date": "2026-12-05"}, params={"today": TODAY}).status_code == 409
    assert c.delete(f"/api/planner/tasks/{t.json()['id']}").status_code == 200


def test_spaced_revision_ladder(academic):
    c = academic["client"]
    tid = academic["topic"]["id"]
    c.post(f"/api/topics/{tid}/status", json={"status": "understood"}, params={"date": TODAY})
    rev = c.get("/api/revision", params={"today": "2026-12-02"}).json()
    assert [d["topic_id"] for d in rev["due"]] == [tid] and rev["due"][0]["why"]
    r = c.post(f"/api/revision/{tid}/review", json={"rating": "good"}, params={"today": "2026-12-02"}).json()
    assert r["interval_days"] == 3 and r["due_date"] == "2026-12-05"
    r = c.post(f"/api/revision/{tid}/review", json={"rating": "easy"}, params={"today": "2026-12-05"}).json()
    assert r["interval_days"] == 14
    r = c.post(f"/api/revision/{tid}/review", json={"rating": "again"}, params={"today": "2026-12-19"}).json()
    assert r["interval_days"] == 1
    assert c.get(f"/api/topics/{tid}", params={"date": "2026-12-19"}).json()["progress"]["status"] == "needs_revision"
    assert c.post(f"/api/revision/{tid}/review", json={"rating": "perfect"}).status_code == 422


def test_custom_revision_intervals(academic):
    c = academic["client"]
    p = c.get("/api/preferences").json()
    c.put("/api/preferences", json={**p, "revision_intervals": [2, 5, 10]})
    tid = academic["topic"]["id"]
    st = c.post(f"/api/topics/{tid}/status", json={"status": "understood"}, params={"date": TODAY}).json()
    assert st["revision"]["due_date"] == "2026-12-03"


def test_dashboard_and_progress_reflect_real_activity(academic):
    c = academic["client"]
    d = c.get("/api/dashboard", params={"today": TODAY}).json()
    assert d["overview"]["total"] == 13 and d["overview"]["completion_pct"] == 0
    assert d["plan"]["tasks"] and d["priorities"][0]["reasons"]
    tid = academic["topic"]["id"]
    c.post(f"/api/topics/{tid}/status", json={"status": "understood"}, params={"date": TODAY})
    d = c.get("/api/dashboard", params={"today": TODAY}).json()
    assert d["overview"]["understood"] == 1 and d["overview"]["completion_pct"] == 8
    pr = c.get("/api/progress", params={"today": TODAY}).json()
    subj = pr["subjects"][0]
    assert subj["progress"]["understood"] == 1 and subj["units"][0]["topics"][0]["status"] == "understood"
    assert len(pr["daily"]) == 30 and pr["totals"]["study_minutes"] == 0


def test_dashboard_without_semester(user):
    d = user["client"].get("/api/dashboard").json()
    assert d["semester"] is None and d["name"] == user["name"]
