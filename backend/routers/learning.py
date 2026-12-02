"""Topic learning page, generated resources (cached), practice, saved explanations, study sessions and the tutor."""
import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.database import now_iso
from backend.deps import current_user, get_conn, owned, today_from
from backend.services import learning, llm, planner

router = APIRouter(prefix="/api", tags=["learning"])

Level = Literal["standard", "simple", "beginner", "detailed", "exam", "examples"]
ResourceKind = Literal["summary", "key_concepts", "flashcards", "mcq", "short_answer", "revision_notes"]


def _top_topic(conn, uid, topic_id):
    """Subtopics are learned on their parent's page."""
    t = owned(conn, "topics", topic_id, uid, "Topic")
    if t["parent_id"]:
        t = owned(conn, "topics", t["parent_id"], uid, "Topic")
    return t


def _ctx(conn, topic):
    unit = dict(conn.execute("SELECT id, title, position, subject_id FROM units WHERE id = ?", (topic["unit_id"],)).fetchone())
    subject = dict(conn.execute("SELECT id, name, code, color, semester_id FROM subjects WHERE id = ?", (topic["subject_id"],)).fetchone())
    semester = dict(conn.execute("SELECT id, name FROM semesters WHERE id = ?", (subject["semester_id"],)).fetchone())
    return {"topic": topic, "unit": unit, "subject": subject, "semester": semester}


def _progress(conn, uid, topic_id, today):
    planner.sync_due_revisions(conn, uid, today)
    p = planner.ensure_progress(conn, uid, topic_id)
    conn.commit()
    r = conn.execute("SELECT * FROM revision_schedule WHERE topic_id = ?", (topic_id,)).fetchone()
    p["revision"] = dict(r) if r else None
    return p


@router.get("/topics/{topic_id}")
def topic_detail(topic_id: int, date: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    today = today_from(date)
    ctx = _ctx(conn, topic)
    siblings = conn.execute(
        "SELECT t.id, t.title FROM topics t JOIN units u ON u.id = t.unit_id WHERE t.subject_id = ? AND t.parent_id IS NULL "
        "ORDER BY u.position, t.position, t.id", (topic["subject_id"],)).fetchall()
    ids = [s["id"] for s in siblings]
    i = ids.index(topic["id"])
    unit_number = conn.execute("SELECT COUNT(*) FROM units WHERE subject_id = ? AND (position < ? OR (position = ? AND id < ?))",
                               (topic["subject_id"], ctx["unit"]["position"], ctx["unit"]["position"], ctx["unit"]["id"])).fetchone()[0] + 1
    subtopics = [dict(r) for r in conn.execute("SELECT id, title, position FROM topics WHERE parent_id = ? ORDER BY position, id",
                                                (topic["id"],))]
    attempts = [dict(r) for r in conn.execute(
        "SELECT kind, score, total, created_at FROM assessment_attempts WHERE topic_id = ? ORDER BY id DESC LIMIT 5", (topic["id"],))]
    return {
        **topic,
        "subtopics": subtopics,
        "unit": {**ctx["unit"], "number": unit_number},
        "subject": ctx["subject"],
        "semester": ctx["semester"],
        "progress": _progress(conn, uid, topic["id"], today),
        "prev_topic": dict(siblings[i - 1]) if i > 0 else None,
        "next_topic": dict(siblings[i + 1]) if i + 1 < len(siblings) else None,
        "material_count": conn.execute(
            "SELECT COUNT(*) FROM documents WHERE kind='material' AND (topic_id = ? OR topic_id IN (SELECT id FROM topics WHERE parent_id = ?))",
            (topic["id"], topic["id"])).fetchone()[0],
        "unit_material_count": conn.execute(
            "SELECT COUNT(*) FROM documents WHERE kind='material' AND unit_id = ? AND topic_id IS NULL", (topic["unit_id"],)).fetchone()[0],
        "subject_material_count": conn.execute(
            "SELECT COUNT(*) FROM documents WHERE kind='material' AND subject_id = ?", (topic["subject_id"],)).fetchone()[0],
        "attempts": attempts,
        "llm_enabled": llm.available(),
        "saved_count": conn.execute("SELECT COUNT(*) FROM saved_notes WHERE topic_id = ?", (topic["id"],)).fetchone()[0],
    }


@router.post("/topics/{topic_id}/open")
def open_topic(topic_id: int, date: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    """Called when the learning page opens. Moves 'not started' to 'learning' — never to 'understood'."""
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    today = today_from(date)
    p = planner.ensure_progress(conn, uid, topic["id"])
    conn.execute(
        "UPDATE topic_progress SET open_count = open_count + 1, last_opened_at = ?, first_opened_at = COALESCE(first_opened_at, ?), "
        "updated_at = ? WHERE topic_id = ?", (now_iso(), now_iso(), now_iso(), topic["id"]))
    if p["status"] == "not_started":
        planner.set_status(conn, uid, topic["id"], "learning", "auto", "You opened this topic", today)
    planner.log_event(conn, uid, "topic_opened", topic["id"])
    conn.commit()
    return _progress(conn, uid, topic["id"], today)


class StatusBody(BaseModel):
    status: Literal["not_started", "learning", "understood", "confused", "needs_revision"]
    note: str = Field("", max_length=200)


@router.post("/topics/{topic_id}/status")
def set_topic_status(topic_id: int, body: StatusBody, date: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    today = today_from(date)
    reasons = {"understood": "You marked this topic as understood", "confused": "You marked this topic as confusing",
               "needs_revision": "You asked to revise this topic", "learning": "You marked this topic as in progress",
               "not_started": "You reset this topic"}
    planner.set_status(conn, uid, topic["id"], body.status, "manual", body.note or reasons[body.status], today)
    if body.status == "not_started":
        conn.execute("DELETE FROM revision_schedule WHERE topic_id = ?", (topic["id"],))
    planner.log_event(conn, uid, f"marked_{body.status}", topic["id"], detail=body.note)
    # finishing the matching plan task for today
    if body.status == "understood":
        conn.execute("UPDATE study_tasks SET status='done', completed_at=? WHERE user_id=? AND topic_id=? AND scheduled_date=? "
                     "AND kind IN ('learn','continue','clarify') AND status IN ('pending','in_progress')",
                     (now_iso(), uid, topic["id"], today.isoformat()))
    conn.commit()
    return _progress(conn, uid, topic["id"], today)


EVENT_KINDS = {"explanation_viewed", "example_requested", "simplification_requested", "resource_viewed", "material_viewed"}


class EventBody(BaseModel):
    kind: str = Field(..., max_length=40)
    detail: str = Field("", max_length=200)


@router.post("/topics/{topic_id}/events")
def topic_event(topic_id: int, body: EventBody, user=Depends(current_user), conn=Depends(get_conn)):
    if body.kind not in EVENT_KINDS:
        raise HTTPException(status_code=422, detail="Unknown activity.")
    topic = _top_topic(conn, user["id"], topic_id)
    planner.ensure_progress(conn, user["id"], topic["id"])
    if body.kind == "explanation_viewed":
        conn.execute("UPDATE topic_progress SET explanations_viewed = explanations_viewed + 1 WHERE topic_id = ?", (topic["id"],))
    planner.log_event(conn, user["id"], body.kind, topic["id"], detail=body.detail)
    conn.commit()
    return {"ok": True}


# -------------------------------------------------------------- lessons --

def _cached_lazy(conn, uid, topic, kind, variant, builder, force=False):
    """Return the stored resource when its source material hasn't changed; only call the generator otherwise.

    The cheap part (finding which chunks feed the topic) runs every time to compute the source hash; the expensive
    part (LLM call) runs only when the hash differs or `force` is set."""
    from backend.services import retrieval

    chunks = retrieval.topic_material_chunks(conn, uid, topic)
    subs = [r["title"] for r in conn.execute("SELECT title FROM topics WHERE parent_id = ? ORDER BY position", (topic["id"],))]
    engine = "llm" if llm.available() and (chunks or kind == "lesson") else "extractive"
    probe = retrieval.source_hash(chunks, topic["title"], topic.get("description"), ",".join(subs), variant, kind, engine)
    row = conn.execute("SELECT * FROM generated_resources WHERE topic_id = ? AND kind = ? AND variant = ?",
                       (topic["id"], kind, variant)).fetchone()
    if row and row["source_hash"] == probe and not force:
        cached = json.loads(row["content"])
        cached.update({"cached": True, "generated_at": row["created_at"]})
        return cached
    payload = builder()
    conn.execute(
        "INSERT INTO generated_resources (user_id, topic_id, kind, variant, content, source_hash, generator, created_at) "
        "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(topic_id, kind, variant) DO UPDATE SET content=excluded.content, "
        "source_hash=excluded.source_hash, generator=excluded.generator, created_at=excluded.created_at",
        (uid, topic["id"], kind, variant, json.dumps(payload), probe, payload.get("generator", ""), now_iso()),
    )
    conn.commit()
    payload.update({"cached": False, "generated_at": now_iso()})
    return payload


@router.get("/topics/{topic_id}/lesson")
def get_lesson(topic_id: int, level: Level = "standard", refresh: bool = False, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    ctx = _ctx(conn, topic)
    lesson = _cached_lazy(conn, uid, topic, "lesson", level, lambda: learning.build_lesson(conn, topic, level, ctx)[0], force=refresh)
    planner.ensure_progress(conn, uid, topic["id"])
    conn.execute("UPDATE topic_progress SET explanations_viewed = explanations_viewed + 1, last_studied_at = ? WHERE topic_id = ?",
                 (now_iso(), topic["id"]))
    planner.log_event(conn, uid, "explanation_viewed", topic["id"], detail=level)
    conn.commit()
    return lesson


def _public_resource(kind, content):
    """MCQ answers stay on the server until the attempt is submitted."""
    if kind != "mcq":
        return content
    out = dict(content)
    out["questions"] = [{"question": q["question"], "options": q["options"]} for q in content.get("questions", [])]
    return out


@router.get("/topics/{topic_id}/resources/{kind}")
def get_resource(topic_id: int, kind: ResourceKind, refresh: bool = False, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    content = _cached_lazy(conn, uid, topic, kind, "", lambda: learning.build_resource(conn, topic, kind)[0], force=refresh)
    planner.log_event(conn, uid, "resource_viewed", topic["id"], detail=kind)
    conn.commit()
    return _public_resource(kind, content)


class PracticeSubmit(BaseModel):
    answers: list[int | None] = Field(..., max_length=50)


@router.post("/topics/{topic_id}/practice/submit")
def submit_practice(topic_id: int, body: PracticeSubmit, date: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    topic = _top_topic(conn, uid, topic_id)
    today = today_from(date)
    row = conn.execute("SELECT content FROM generated_resources WHERE topic_id = ? AND kind = 'mcq' AND variant = ''",
                       (topic["id"],)).fetchone()
    if not row:
        raise HTTPException(status_code=409, detail="Open the practice questions first.")
    questions = json.loads(row["content"]).get("questions", [])
    if not questions:
        raise HTTPException(status_code=409, detail="There are no practice questions for this topic yet.")
    results, correct = [], 0
    for i, q in enumerate(questions):
        sel = body.answers[i] if i < len(body.answers) else None
        ok = sel is not None and sel == q["answer_index"]
        correct += ok
        results.append({**q, "selected": sel, "is_correct": ok})
    total = len(questions)
    conn.execute("INSERT INTO assessment_attempts (user_id, topic_id, subject_id, kind, score, total, details, created_at) "
                 "VALUES (?,?,?,?,?,?,?,?)", (uid, topic["id"], topic["subject_id"], "mcq", correct, total,
                                               json.dumps([r["is_correct"] for r in results]), now_iso()))
    p = planner.ensure_progress(conn, uid, topic["id"])
    conn.execute("UPDATE topic_progress SET assessment_correct = assessment_correct + ?, assessment_total = assessment_total + ? "
                 "WHERE topic_id = ?", (correct, total, topic["id"]))
    pct = round(100 * correct / total)
    note = None
    if pct < 50 and p["status"] in ("understood", "learning"):
        planner.set_status(conn, uid, topic["id"], "needs_revision", "assessment", f"Practice score {pct}% on {planner.nice(today)}", today)
        note = "This topic was moved to 'Needs revision' because of the practice score."
    planner.log_event(conn, uid, "practice_completed", topic["id"], detail=f"{correct}/{total}")
    conn.commit()
    return {"correct": correct, "total": total, "score_pct": pct, "results": results, "note": note,
            "progress": _progress(conn, uid, topic["id"], today)}


# --------------------------------------------------------- saved notes --

class SavedBody(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    content: str = Field(..., min_length=1, max_length=20000)


@router.get("/topics/{topic_id}/saved")
def list_saved(topic_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    topic = _top_topic(conn, user["id"], topic_id)
    return [dict(r) for r in conn.execute("SELECT * FROM saved_notes WHERE topic_id = ? AND user_id = ? ORDER BY id DESC",
                                          (topic["id"], user["id"]))]


@router.post("/topics/{topic_id}/saved", status_code=201)
def save_note(topic_id: int, body: SavedBody, user=Depends(current_user), conn=Depends(get_conn)):
    topic = _top_topic(conn, user["id"], topic_id)
    nid = conn.execute("INSERT INTO saved_notes (user_id, topic_id, title, content, created_at) VALUES (?,?,?,?,?)",
                       (user["id"], topic["id"], body.title.strip(), body.content, now_iso())).lastrowid
    planner.log_event(conn, user["id"], "explanation_saved", topic["id"], detail=body.title)
    conn.commit()
    return dict(conn.execute("SELECT * FROM saved_notes WHERE id = ?", (nid,)).fetchone())


@router.get("/saved")
def all_saved(user=Depends(current_user), conn=Depends(get_conn)):
    return [dict(r) for r in conn.execute(
        "SELECT n.*, t.title AS topic_title, s.name AS subject_name FROM saved_notes n JOIN topics t ON t.id = n.topic_id "
        "JOIN subjects s ON s.id = t.subject_id WHERE n.user_id = ? ORDER BY n.id DESC LIMIT 200", (user["id"],))]


@router.delete("/saved/{note_id}")
def delete_saved(note_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "saved_notes", note_id, user["id"], "Saved note")
    conn.execute("DELETE FROM saved_notes WHERE id = ?", (note_id,))
    conn.commit()
    return {"message": "Removed."}


# ------------------------------------------------------------ sessions --

class SessionStart(BaseModel):
    topic_id: int | None = None
    task_id: int | None = None
    kind: Literal["learn", "revise", "practice", "free"] = "learn"


MAX_SESSION_SEC = 4 * 3600


@router.post("/sessions/start", status_code=201)
def start_session(body: SessionStart, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    subject_id = None
    topic_id = body.topic_id
    if topic_id:
        topic = _top_topic(conn, uid, topic_id)
        topic_id, subject_id = topic["id"], topic["subject_id"]
    if body.task_id:
        task = owned(conn, "study_tasks", body.task_id, uid, "Task")
        topic_id = topic_id or task["topic_id"]
        subject_id = subject_id or task["subject_id"]
        conn.execute("UPDATE study_tasks SET status = 'in_progress' WHERE id = ? AND status = 'pending'", (body.task_id,))
    # close any session left open (tab closed) — counted up to its last activity only
    _close_stale(conn, uid)
    sid = conn.execute("INSERT INTO learning_sessions (user_id, topic_id, subject_id, task_id, kind, started_at) VALUES (?,?,?,?,?,?)",
                       (uid, topic_id, subject_id, body.task_id, body.kind, now_iso())).lastrowid
    if topic_id:
        planner.log_event(conn, uid, "session_started", topic_id, detail=body.kind)
    conn.commit()
    return dict(conn.execute("SELECT * FROM learning_sessions WHERE id = ?", (sid,)).fetchone())


def _close_stale(conn, uid):
    for s in conn.execute("SELECT * FROM learning_sessions WHERE user_id = ? AND ended_at IS NULL", (uid,)).fetchall():
        conn.execute("UPDATE learning_sessions SET ended_at = started_at, duration_sec = 0 WHERE id = ?", (s["id"],))


class SessionEnd(BaseModel):
    active_seconds: int | None = Field(None, ge=0, le=MAX_SESSION_SEC)
    complete_task: bool = False


@router.post("/sessions/{session_id}/end")
def end_session(session_id: int, body: SessionEnd, user=Depends(current_user), conn=Depends(get_conn)):
    """The client reports active (visible-tab) seconds; the server caps it by wall-clock time."""
    uid = user["id"]
    s = owned(conn, "learning_sessions", session_id, uid, "Session")
    if s["ended_at"]:
        return s
    started = datetime.fromisoformat(s["started_at"])
    wall = int((datetime.fromisoformat(now_iso()) - started).total_seconds())
    secs = max(0, min(wall, body.active_seconds if body.active_seconds is not None else wall, MAX_SESSION_SEC))
    conn.execute("UPDATE learning_sessions SET ended_at = ?, duration_sec = ? WHERE id = ?", (now_iso(), secs, session_id))
    if s["topic_id"]:
        planner.ensure_progress(conn, uid, s["topic_id"])
        conn.execute("UPDATE topic_progress SET time_spent_sec = time_spent_sec + ?, last_studied_at = ? WHERE topic_id = ?",
                     (secs, now_iso(), s["topic_id"]))
    if s["task_id"] and body.complete_task:
        conn.execute("UPDATE study_tasks SET status = 'done', completed_at = ? WHERE id = ?", (now_iso(), s["task_id"]))
    elif s["task_id"]:
        conn.execute("UPDATE study_tasks SET status = 'pending' WHERE id = ? AND status = 'in_progress'", (s["task_id"],))
    conn.commit()
    return dict(conn.execute("SELECT * FROM learning_sessions WHERE id = ?", (session_id,)).fetchone())


@router.get("/sessions")
def list_sessions(days: int = Query(14, ge=1, le=120), user=Depends(current_user), conn=Depends(get_conn)):
    rows = conn.execute(
        """SELECT ls.*, t.title AS topic_title, s.name AS subject_name FROM learning_sessions ls
           LEFT JOIN topics t ON t.id = ls.topic_id LEFT JOIN subjects s ON s.id = ls.subject_id
           WHERE ls.user_id = ? AND ls.started_at >= datetime('now', ?) AND ls.ended_at IS NOT NULL AND ls.duration_sec > 0
           ORDER BY ls.started_at DESC LIMIT 200""", (user["id"], f"-{days} days")).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- tutor --

class TutorAsk(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    intent: Literal["ask", "simplify", "example", "steps", "summary", "exam", "questions", "compare", "revise"] = "ask"
    topic_id: int | None = None
    unit_id: int | None = None
    subject_id: int | None = None


def _thread_ctx(conn, uid, topic_id, unit_id, subject_id):
    ctx, thread = {}, "general"
    if topic_id:
        topic = _top_topic(conn, uid, topic_id)
        ctx = _ctx(conn, topic)
        thread = f"topic:{topic['id']}"
    elif unit_id:
        unit = owned(conn, "units", unit_id, uid, "Unit")
        subject = dict(conn.execute("SELECT id, name, code, semester_id FROM subjects WHERE id = ?", (unit["subject_id"],)).fetchone())
        ctx = {"unit": unit, "subject": subject,
               "semester": dict(conn.execute("SELECT id, name FROM semesters WHERE id = ?", (subject["semester_id"],)).fetchone())}
        thread = f"unit:{unit_id}"
    elif subject_id:
        subject = owned(conn, "subjects", subject_id, uid, "Subject")
        ctx = {"subject": subject,
               "semester": dict(conn.execute("SELECT id, name FROM semesters WHERE id = ?", (subject["semester_id"],)).fetchone())}
        thread = f"subject:{subject_id}"
    else:
        sem = planner.current_semester(conn, uid)
        if sem:
            ctx = {"semester": sem}
    return ctx, thread


def _msg(row):
    d = dict(row)
    d["sources"] = json.loads(d["sources"] or "[]")
    return d


@router.post("/tutor/ask")
def tutor_ask(body: TutorAsk, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    ctx, thread = _thread_ctx(conn, uid, body.topic_id, body.unit_id, body.subject_id)
    history = [dict(r) for r in conn.execute(
        "SELECT role, content FROM tutor_messages WHERE user_id = ? AND thread = ? ORDER BY id DESC LIMIT 8", (uid, thread))][::-1]
    t_id = (ctx.get("topic") or {}).get("id")
    u_id = (ctx.get("unit") or {}).get("id")
    s_id = (ctx.get("subject") or {}).get("id")
    conn.execute("INSERT INTO tutor_messages (user_id, thread, topic_id, unit_id, subject_id, role, intent, content, created_at) "
                 "VALUES (?,?,?,?,?,?,?,?,?)", (uid, thread, t_id, u_id, s_id, "user", body.intent, body.message.strip(), now_iso()))
    answer = learning.tutor_answer(conn, uid, body.message.strip(), body.intent, ctx, history)
    mid = conn.execute(
        "INSERT INTO tutor_messages (user_id, thread, topic_id, unit_id, subject_id, role, intent, content, sources, grounding, generator, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (uid, thread, t_id, u_id, s_id, "assistant", body.intent, answer["content"], json.dumps(answer["sources"]),
         answer["grounding"], answer["generator"], now_iso()),
    ).lastrowid
    if t_id:
        planner.ensure_progress(conn, uid, t_id)
        conn.execute("UPDATE topic_progress SET doubts_asked = doubts_asked + 1 WHERE topic_id = ?", (t_id,))
        planner.log_event(conn, uid, "doubt_asked", t_id, detail=body.message[:200])
    conn.commit()
    out = _msg(conn.execute("SELECT * FROM tutor_messages WHERE id = ?", (mid,)).fetchone())
    out["widened"] = answer.get("widened", False)
    return out


@router.get("/tutor/history")
def tutor_history(topic_id: int | None = None, unit_id: int | None = None, subject_id: int | None = None,
                  user=Depends(current_user), conn=Depends(get_conn)):
    _, thread = _thread_ctx(conn, user["id"], topic_id, unit_id, subject_id)
    rows = conn.execute("SELECT * FROM tutor_messages WHERE user_id = ? AND thread = ? ORDER BY id DESC LIMIT 60",
                        (user["id"], thread)).fetchall()
    return [_msg(r) for r in rows][::-1]


@router.delete("/tutor/history")
def clear_tutor(topic_id: int | None = None, unit_id: int | None = None, subject_id: int | None = None,
                user=Depends(current_user), conn=Depends(get_conn)):
    _, thread = _thread_ctx(conn, user["id"], topic_id, unit_id, subject_id)
    conn.execute("DELETE FROM tutor_messages WHERE user_id = ? AND thread = ?", (user["id"], thread))
    conn.commit()
    return {"message": "Conversation cleared."}
