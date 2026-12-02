"""Dashboard, daily planner, revision and progress analytics. Every number here is computed from stored activity."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.database import now_iso
from backend.deps import DATE_RE, current_user, get_conn, owned, today_from
from backend.services import planner, summary

router = APIRouter(prefix="/api", tags=["study"])


# ============================================================== planner ===

def _plan_payload(conn, uid, day, today):
    prefs = planner.get_prefs(conn, uid)
    planner.generate_plan(conn, uid, day, today)
    tasks = planner.tasks_for(conn, uid, day)
    budget = int(prefs["weekday_minutes"][day.weekday()])
    planned = sum(t["est_minutes"] for t in tasks if t["status"] != "skipped")
    done = sum(t["est_minutes"] for t in tasks if t["status"] == "done")
    studied = conn.execute(
        "SELECT COALESCE(SUM(duration_sec),0) FROM learning_sessions WHERE user_id = ? AND date(started_at, 'localtime') = ?",
        (uid, day.isoformat())).fetchone()[0]
    message = None
    if budget == 0:
        message = "No study time is set for this day in your preferences, so nothing is planned."
    elif not tasks:
        sem = planner.current_semester(conn, uid)
        if not sem:
            message = "Set up your semester to get a study plan."
        elif not conn.execute("SELECT 1 FROM topics t JOIN subjects s ON s.id=t.subject_id WHERE s.semester_id=? LIMIT 1",
                              (sem["id"],)).fetchone():
            message = "Add your syllabus (units and topics) so ALIP can plan what to study."
        else:
            message = "Nothing needs attention right now. You're up to date."
    return {"date": day.isoformat(), "budget_minutes": budget, "planned_minutes": planned, "done_minutes": done,
            "studied_minutes": round(studied / 60), "tasks": tasks, "message": message,
            "is_past": day < today}


@router.get("/planner")
def get_plan(date: str | None = None, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    t = today_from(today)
    d = today_from(date) if date else t
    return _plan_payload(conn, user["id"], d, t)


@router.post("/planner/regenerate")
def regenerate_plan(date: str | None = None, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    t = today_from(today)
    d = today_from(date) if date else t
    if d < t:
        raise HTTPException(status_code=422, detail="Past days can't be re-planned.")
    planner.generate_plan(conn, user["id"], d, t, regenerate=True)
    return _plan_payload(conn, user["id"], d, t)


@router.get("/planner/week")
def week(start: str | None = None, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    t = today_from(today)
    s = today_from(start) if start else t - timedelta(days=t.weekday())
    prefs = planner.get_prefs(conn, user["id"])
    out = []
    for i in range(7):
        d = s + timedelta(days=i)
        rows = conn.execute("SELECT status, est_minutes FROM study_tasks WHERE user_id = ? AND scheduled_date = ?",
                            (user["id"], d.isoformat())).fetchall()
        out.append({"date": d.isoformat(), "budget_minutes": prefs["weekday_minutes"][d.weekday()],
                    "tasks": len(rows), "done": sum(1 for r in rows if r["status"] == "done"),
                    "minutes": sum(r["est_minutes"] for r in rows if r["status"] != "skipped")})
    return out


class TaskPatch(BaseModel):
    status: Literal["pending", "in_progress", "done", "skipped"] | None = None
    scheduled_date: str | None = Field(None, pattern=DATE_RE)
    est_minutes: int | None = Field(None, ge=5, le=480)


@router.patch("/planner/tasks/{task_id}")
def update_task(task_id: int, body: TaskPatch, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    task = owned(conn, "study_tasks", task_id, uid, "Task")
    t = today_from(today)
    if body.scheduled_date and body.scheduled_date != task["scheduled_date"]:
        if body.scheduled_date < t.isoformat():
            raise HTTPException(status_code=422, detail="Tasks can only be moved to today or a later day.")
        conn.execute("UPDATE study_tasks SET scheduled_date = ?, original_date = COALESCE(original_date, ?), status = 'pending', "
                     "position = 999 WHERE id = ?", (body.scheduled_date, task["scheduled_date"], task_id))
        if task["topic_id"]:
            planner.log_event(conn, uid, "task_rescheduled", task["topic_id"], detail=f"{task['scheduled_date']} -> {body.scheduled_date}")
    if body.status:
        conn.execute("UPDATE study_tasks SET status = ?, completed_at = ? WHERE id = ?",
                     (body.status, now_iso() if body.status == "done" else None, task_id))
        if task["topic_id"] and body.status in ("done", "skipped"):
            planner.log_event(conn, uid, f"task_{body.status}", task["topic_id"], detail=task["title"])
            if body.status == "done":
                planner.ensure_progress(conn, uid, task["topic_id"])
                conn.execute("UPDATE topic_progress SET last_studied_at = ? WHERE topic_id = ?", (now_iso(), task["topic_id"]))
                p = conn.execute("SELECT status FROM topic_progress WHERE topic_id = ?", (task["topic_id"],)).fetchone()
                if p["status"] == "not_started":
                    planner.set_status(conn, uid, task["topic_id"], "learning", "auto", "You completed a study task on it", t)
    if body.est_minutes:
        conn.execute("UPDATE study_tasks SET est_minutes = ? WHERE id = ?", (body.est_minutes, task_id))
    conn.commit()
    return planner._task_row(conn, conn.execute("SELECT * FROM study_tasks WHERE id = ?", (task_id,)).fetchone())


class TaskCreate(BaseModel):
    topic_id: int
    scheduled_date: str = Field(..., pattern=DATE_RE)
    kind: Literal["learn", "continue", "revise", "clarify", "practice"] = "learn"
    est_minutes: int = Field(30, ge=5, le=480)


@router.post("/planner/tasks", status_code=201)
def add_task(body: TaskCreate, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = owned(conn, "topics", body.topic_id, uid, "Topic")
    t = today_from(today)
    if body.scheduled_date < t.isoformat():
        raise HTTPException(status_code=422, detail="Tasks can only be added for today or later.")
    if conn.execute("SELECT 1 FROM study_tasks WHERE user_id=? AND topic_id=? AND scheduled_date=? AND status != 'skipped'",
                    (uid, topic["id"], body.scheduled_date)).fetchone():
        raise HTTPException(status_code=409, detail="This topic is already planned for that day.")
    tid = conn.execute(
        "INSERT INTO study_tasks (user_id, topic_id, subject_id, kind, title, reason, est_minutes, status, position, scheduled_date, "
        "manual, created_at) VALUES (?,?,?,?,?,?,?,'pending',998,?,1,?)",
        (uid, topic["id"], topic["subject_id"], body.kind, f"{planner.TASK_VERB[body.kind]}: {topic['title']}", "Added by you",
         body.est_minutes, body.scheduled_date, now_iso())).lastrowid
    conn.commit()
    return planner._task_row(conn, conn.execute("SELECT * FROM study_tasks WHERE id = ?", (tid,)).fetchone())


@router.delete("/planner/tasks/{task_id}")
def delete_task(task_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "study_tasks", task_id, user["id"], "Task")
    conn.execute("DELETE FROM study_tasks WHERE id = ?", (task_id,))
    conn.commit()
    return {"message": "Task removed."}


@router.get("/planner/suggestions")
def suggestions(today: str | None = None, limit: int = Query(15, ge=1, le=50), user=Depends(current_user), conn=Depends(get_conn)):
    """Ranked candidates with reasons (what the planner would pick next)."""
    return planner.candidates(conn, user["id"], today_from(today))[:limit]


# ============================================================= revision ===

@router.get("/revision")
def revision_overview(today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    t = today_from(today)
    planner.sync_due_revisions(conn, uid, t)
    base = """SELECT t.id AS topic_id, t.title, s.id AS subject_id, s.name AS subject_name, u.title AS unit_title,
                     COALESCE(p.status,'not_started') AS status, p.status_reason, r.due_date, r.interval_days, r.step,
                     r.review_count, r.last_reviewed_at, r.last_rating, r.reason
              FROM topics t JOIN subjects s ON s.id = t.subject_id JOIN units u ON u.id = t.unit_id
              LEFT JOIN topic_progress p ON p.topic_id = t.id LEFT JOIN revision_schedule r ON r.topic_id = t.id
              WHERE t.user_id = ? AND t.parent_id IS NULL AND s.semester_id = ?"""
    sem = planner.current_semester(conn, uid)
    if not sem:
        return {"due": [], "upcoming": [], "recent": [], "intervals": planner.get_prefs(conn, uid)["revision_intervals"]}
    due = conn.execute(base + " AND ((r.due_date IS NOT NULL AND r.due_date <= ?) OR p.status IN ('confused','needs_revision')) "
                       "ORDER BY CASE p.status WHEN 'confused' THEN 0 ELSE 1 END, r.due_date", (uid, sem["id"], t.isoformat())).fetchall()
    upcoming = conn.execute(base + " AND r.due_date > ? AND COALESCE(p.status,'') NOT IN ('confused','needs_revision') "
                            "ORDER BY r.due_date LIMIT 30", (uid, sem["id"], t.isoformat())).fetchall()
    recent = conn.execute(base + " AND r.last_reviewed_at IS NOT NULL ORDER BY r.last_reviewed_at DESC LIMIT 10",
                          (uid, sem["id"])).fetchall()

    def why(r):
        if r["status"] == "confused":
            return "You marked it as confusing"
        if r["status"] == "needs_revision" and r["status_reason"]:
            return r["status_reason"]
        if r["due_date"]:
            days = (planner.parse_date(r["due_date"]) - t).days
            return f"Revision was due {-days} day(s) ago" if days < 0 else "Revision is due today"
        return "Needs another look"

    def item(r):
        d = dict(r)
        d["why"] = why(r)
        return d

    return {"due": [item(r) for r in due], "upcoming": [dict(r) for r in upcoming], "recent": [dict(r) for r in recent],
            "intervals": planner.get_prefs(conn, uid)["revision_intervals"]}


class ReviewBody(BaseModel):
    rating: Literal["again", "hard", "good", "easy"]


@router.post("/revision/{topic_id}/review")
def review_topic(topic_id: int, body: ReviewBody, today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = owned(conn, "topics", topic_id, uid, "Topic")
    if topic["parent_id"]:
        topic = owned(conn, "topics", topic["parent_id"], uid, "Topic")
    t = today_from(today)
    result = planner.review(conn, uid, topic["id"], body.rating, t)
    conn.execute("UPDATE study_tasks SET status='done', completed_at=? WHERE user_id=? AND topic_id=? AND scheduled_date=? "
                 "AND kind IN ('revise','clarify') AND status IN ('pending','in_progress')", (now_iso(), uid, topic["id"], t.isoformat()))
    conn.commit()
    return result


# ============================================================= progress ===

@router.get("/progress")
def progress(today: str | None = None, days: int = Query(30, ge=7, le=180), user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    t = today_from(today)
    sem = planner.current_semester(conn, uid)
    if not sem:
        return None
    planner.sync_due_revisions(conn, uid, t)
    rows = summary.topic_rows(conn, uid, "AND t.subject_id IN (SELECT id FROM subjects WHERE semester_id = ?)", (sem["id"],))
    per_subject = summary.by_key(rows, "subject_id")
    per_unit = summary.by_key(rows, "unit_id")
    subjects = []
    for s in conn.execute("SELECT id, name, code, color FROM subjects WHERE semester_id = ? AND user_id = ? ORDER BY position, id",
                          (sem["id"], uid)):
        units = []
        for u in conn.execute("SELECT id, title FROM units WHERE subject_id = ? ORDER BY position, id", (s["id"],)):
            topics = [dict(r) for r in conn.execute(
                """SELECT t.id, t.title, COALESCE(p.status,'not_started') AS status, p.status_source, p.status_reason,
                          COALESCE(p.time_spent_sec,0) AS time_spent_sec, COALESCE(p.doubts_asked,0) AS doubts_asked,
                          COALESCE(p.revisions_done,0) AS revisions_done, p.assessment_correct, p.assessment_total,
                          p.last_studied_at, r.due_date
                   FROM topics t LEFT JOIN topic_progress p ON p.topic_id = t.id LEFT JOIN revision_schedule r ON r.topic_id = t.id
                   WHERE t.unit_id = ? AND t.parent_id IS NULL ORDER BY t.position, t.id""", (u["id"],))]
            units.append({"id": u["id"], "title": u["title"], "progress": per_unit.get(u["id"], summary.rollup(summary.empty_counts())),
                          "topics": topics})
        time_sec = conn.execute("SELECT COALESCE(SUM(duration_sec),0) FROM learning_sessions WHERE user_id = ? AND subject_id = ?",
                                (uid, s["id"])).fetchone()[0]
        subjects.append({**dict(s), "progress": per_subject.get(s["id"], summary.rollup(summary.empty_counts())),
                         "time_spent_min": round(time_sec / 60), "units": units})
    start = t - timedelta(days=days - 1)
    daily = {(start + timedelta(days=i)).isoformat(): {"minutes": 0, "sessions": 0, "events": 0} for i in range(days)}
    for r in conn.execute("SELECT date(started_at,'localtime') AS d, SUM(duration_sec) AS sec, COUNT(*) AS n FROM learning_sessions "
                          "WHERE user_id = ? AND duration_sec > 0 AND date(started_at,'localtime') >= ? GROUP BY d", (uid, start.isoformat())):
        if r["d"] in daily:
            daily[r["d"]]["minutes"] = round(r["sec"] / 60)
            daily[r["d"]]["sessions"] = r["n"]
    for r in conn.execute("SELECT date(created_at,'localtime') AS d, COUNT(*) AS n FROM activity_events WHERE user_id = ? "
                          "AND date(created_at,'localtime') >= ? GROUP BY d", (uid, start.isoformat())):
        if r["d"] in daily:
            daily[r["d"]]["events"] = r["n"]
    history = [dict(r) for r in conn.execute(
        """SELECT e.kind, e.detail, e.created_at, e.topic_id, t.title AS topic_title, s.name AS subject_name
           FROM activity_events e LEFT JOIN topics t ON t.id = e.topic_id LEFT JOIN subjects s ON s.id = e.subject_id
           WHERE e.user_id = ? ORDER BY e.id DESC LIMIT 60""", (uid,))]
    attempts = conn.execute("SELECT COALESCE(SUM(score),0) AS c, COALESCE(SUM(total),0) AS n, COUNT(*) AS k FROM assessment_attempts "
                            "WHERE user_id = ?", (uid,)).fetchone()
    total_min = round(conn.execute("SELECT COALESCE(SUM(duration_sec),0) FROM learning_sessions WHERE user_id = ?", (uid,)).fetchone()[0] / 60)
    return {
        "semester": {"id": sem["id"], "name": sem["name"]},
        "overall": summary.overall(rows),
        "subjects": subjects,
        "daily": [{"date": k, **v} for k, v in daily.items()],
        "history": history,
        "totals": {"study_minutes": total_min, "practice_attempts": attempts["k"],
                   "practice_accuracy": round(100 * attempts["c"] / attempts["n"]) if attempts["n"] else None,
                   "doubts_asked": conn.execute("SELECT COUNT(*) FROM tutor_messages WHERE user_id = ? AND role='user'", (uid,)).fetchone()[0],
                   "revisions": conn.execute("SELECT COUNT(*) FROM activity_events WHERE user_id = ? AND kind='revision_completed'", (uid,)).fetchone()[0]},
    }


# ============================================================ dashboard ===

@router.get("/dashboard")
def dashboard(today: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    t = today_from(today)
    sem = planner.current_semester(conn, uid)
    name = conn.execute("SELECT COALESCE(NULLIF(display_name,''), username) FROM users WHERE id = ?", (uid,)).fetchone()[0]
    if not sem:
        return {"name": name, "semester": None}
    planner.sync_due_revisions(conn, uid, t)
    plan = _plan_payload(conn, uid, t, t)
    rows = summary.topic_rows(conn, uid, "AND t.subject_id IN (SELECT id FROM subjects WHERE semester_id = ?)", (sem["id"],))
    per_subject = summary.by_key(rows, "subject_id")
    subjects = [{**dict(s), "progress": per_subject.get(s["id"], summary.rollup(summary.empty_counts()))}
                for s in conn.execute("SELECT id, name, code, color FROM subjects WHERE semester_id = ? ORDER BY position, id", (sem["id"],))]
    exams = [dict(r) for r in conn.execute(
        "SELECT e.id, e.title, e.kind, e.exam_date, e.subject_id, s.name AS subject_name FROM exams e LEFT JOIN subjects s ON s.id = e.subject_id "
        "WHERE e.user_id = ? AND e.semester_id = ? AND e.exam_date >= ? ORDER BY e.exam_date LIMIT 6", (uid, sem["id"], t.isoformat()))]
    for e in exams:
        e["days_left"] = (planner.parse_date(e["exam_date"]) - t).days
    revision_due = conn.execute(
        "SELECT COUNT(*) FROM topic_progress p JOIN topics t ON t.id = p.topic_id JOIN subjects s ON s.id = t.subject_id "
        "WHERE p.user_id = ? AND s.semester_id = ? AND p.status IN ('needs_revision','confused')", (uid, sem["id"])).fetchone()[0]
    classes = [dict(r) for r in conn.execute(
        "SELECT e.start_time, e.end_time, e.kind, e.label, e.room, s.name AS subject_name, s.id AS subject_id, s.color "
        "FROM timetable_entries e LEFT JOIN subjects s ON s.id = e.subject_id WHERE e.user_id = ? AND e.semester_id = ? AND e.day = ? "
        "ORDER BY e.start_time", (uid, sem["id"], t.weekday()))]
    week_start = t - timedelta(days=6)
    week_min = round(conn.execute("SELECT COALESCE(SUM(duration_sec),0) FROM learning_sessions WHERE user_id = ? AND date(started_at,'localtime') >= ?",
                                  (uid, week_start.isoformat())).fetchone()[0] / 60)
    recent = conn.execute(
        """SELECT t.id, t.title, s.name AS subject_name, p.status, p.last_opened_at FROM topic_progress p
           JOIN topics t ON t.id = p.topic_id JOIN subjects s ON s.id = t.subject_id
           WHERE p.user_id = ? AND p.last_opened_at IS NOT NULL AND s.semester_id = ? ORDER BY p.last_opened_at DESC LIMIT 4""",
        (uid, sem["id"])).fetchall()
    priorities = planner.candidates(conn, uid, t)[:5]
    return {
        "name": name,
        "semester": {"id": sem["id"], "name": sem["name"], "start_date": sem["start_date"], "end_date": sem["end_date"]},
        "plan": plan,
        "overview": summary.overall(rows),
        "subjects": subjects,
        "exams": exams,
        "revision_due": revision_due,
        "classes_today": classes,
        "week_study_minutes": week_min,
        "continue": [dict(r) for r in recent],
        "priorities": priorities,
    }
