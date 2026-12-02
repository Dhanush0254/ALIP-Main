"""
Study planning and spaced revision.

Progress is tracked on top-level topics (subtopics are learned inside their topic's lesson).

Spaced revision (transparent and configurable): when a topic is marked understood it is scheduled for revision
after intervals[0] days (default intervals 1, 3, 7, 14, 30). Each self-review moves it along the ladder:
    again -> back to step 0, due tomorrow, status 'needs_revision'
    hard  -> stay on the same step
    good  -> next step
    easy  -> skip one step
A topic whose revision date has arrived is shown as 'needs_revision' with the reason.

Daily plan: every candidate topic gets a priority score from signals the student can see —
    confused (3.0) > revision due / weak practice score (2.5) > started but unfinished (2.0) > not started (1.0)
    + exam urgency (up to +2..3 when the subject's exam is within 45 days)
    + syllabus order (earlier topics first) - recently skipped
Tasks are added in score order until the day's study minutes are used (never more than `max_tasks`), with at
most two tasks per subject so one subject doesn't take over the day. Each task keeps the reason it was chosen.
"""
import json
from datetime import date, datetime, timedelta

from backend.database import now_iso

STATUSES = ("not_started", "learning", "understood", "confused", "needs_revision")
DEFAULT_INTERVALS = [1, 3, 7, 14, 30]


def iso(d):
    return d.isoformat()


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def nice(d):
    """'2026-11-29' or a date -> '29 Nov' (how dates read in reasons shown to the student)."""
    d = parse_date(d) if isinstance(d, str) else d
    return f"{d.day} {d.strftime('%b')}"


# ------------------------------------------------------------ preferences --

def get_prefs(conn, user_id):
    row = conn.execute("SELECT * FROM study_preferences WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        conn.execute("INSERT INTO study_preferences (user_id, updated_at) VALUES (?, ?)", (user_id, now_iso()))
        conn.commit()
        row = conn.execute("SELECT * FROM study_preferences WHERE user_id = ?", (user_id,)).fetchone()
    d = dict(row)
    d["weekday_minutes"] = json.loads(d["weekday_minutes"])
    d["revision_intervals"] = json.loads(d["revision_intervals"])
    return d


def current_semester(conn, user_id):
    row = conn.execute(
        "SELECT * FROM semesters WHERE user_id = ? AND archived = 0 ORDER BY is_current DESC, id DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


# --------------------------------------------------------------- progress --

def ensure_progress(conn, user_id, topic_id):
    row = conn.execute("SELECT * FROM topic_progress WHERE topic_id = ? AND user_id = ?", (topic_id, user_id)).fetchone()
    if row:
        return dict(row)
    conn.execute("INSERT INTO topic_progress (topic_id, user_id, updated_at) VALUES (?, ?, ?)", (topic_id, user_id, now_iso()))
    return dict(conn.execute("SELECT * FROM topic_progress WHERE topic_id = ?", (topic_id,)).fetchone())


def log_event(conn, user_id, kind, topic_id=None, subject_id=None, detail=""):
    if topic_id and not subject_id:
        r = conn.execute("SELECT subject_id FROM topics WHERE id = ?", (topic_id,)).fetchone()
        subject_id = r["subject_id"] if r else None
    conn.execute(
        "INSERT INTO activity_events (user_id, topic_id, subject_id, kind, detail, created_at) VALUES (?,?,?,?,?,?)",
        (user_id, topic_id, subject_id, kind, detail[:500], now_iso()),
    )


def set_status(conn, user_id, topic_id, status, source, reason, today):
    prog = ensure_progress(conn, user_id, topic_id)
    fields = {"status": status, "status_source": source, "status_reason": reason, "updated_at": now_iso()}
    if status == "understood" and not prog.get("understood_at"):
        fields["understood_at"] = now_iso()
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE topic_progress SET {sets} WHERE topic_id = ? AND user_id = ?", (*fields.values(), topic_id, user_id))
    if status == "understood":
        sched = conn.execute("SELECT * FROM revision_schedule WHERE topic_id = ?", (topic_id,)).fetchone()
        intervals = get_prefs(conn, user_id)["revision_intervals"] or DEFAULT_INTERVALS
        if sched and sched["due_date"] <= iso(today) and source in ("manual", "auto"):
            step = min(sched["step"], len(intervals) - 1)
            conn.execute("UPDATE revision_schedule SET due_date = ?, reason = ? WHERE topic_id = ?",
                         (iso(today + timedelta(days=intervals[step])), "Marked understood again", topic_id))
        if not sched:
            conn.execute(
                "INSERT INTO revision_schedule (topic_id, user_id, step, interval_days, due_date, reason) VALUES (?,?,?,?,?,?)",
                (topic_id, user_id, 0, intervals[0], iso(today + timedelta(days=intervals[0])),
                 f"First revision {intervals[0]} day(s) after you understood it"),
            )
    elif status in ("confused", "needs_revision"):
        conn.execute(
            "UPDATE revision_schedule SET due_date = ?, reason = ? WHERE topic_id = ? AND due_date > ?",
            (iso(today), "Marked as " + status.replace("_", " "), topic_id, iso(today)),
        )


def sync_due_revisions(conn, user_id, today):
    """Topics understood earlier whose revision date has arrived become 'needs_revision'."""
    rows = conn.execute(
        """SELECT p.topic_id, r.due_date FROM topic_progress p JOIN revision_schedule r ON r.topic_id = p.topic_id
           WHERE p.user_id = ? AND p.status = 'understood' AND r.due_date <= ?""",
        (user_id, iso(today)),
    ).fetchall()
    for r in rows:
        conn.execute(
            "UPDATE topic_progress SET status='needs_revision', status_source='revision', status_reason=?, updated_at=? "
            "WHERE topic_id = ?",
            (f"Scheduled revision was due on {nice(r['due_date'])}", now_iso(), r["topic_id"]),
        )
    if rows:
        conn.commit()


RATINGS = ("again", "hard", "good", "easy")


def review(conn, user_id, topic_id, rating, today):
    intervals = get_prefs(conn, user_id)["revision_intervals"] or DEFAULT_INTERVALS
    sched = conn.execute("SELECT * FROM revision_schedule WHERE topic_id = ? AND user_id = ?", (topic_id, user_id)).fetchone()
    step = sched["step"] if sched else 0
    lapses = sched["lapses"] if sched else 0
    count = (sched["review_count"] if sched else 0) + 1
    if rating == "again":
        step, interval, lapses = 0, 1, lapses + 1
        reason = "You found it hard to recall, so it comes back tomorrow"
    elif rating == "hard":
        interval = max(1, intervals[min(step, len(intervals) - 1)] // 2 or 1)
        reason = f"Recall was difficult - reviewing again in {interval} day(s)"
    elif rating == "good":
        step = min(step + 1, len(intervals) - 1)
        interval = intervals[step]
        reason = f"Good recall - next revision in {interval} day(s)"
    else:
        step = min(step + 2, len(intervals) - 1)
        interval = intervals[step]
        reason = f"Easy recall - next revision in {interval} day(s)"
    due = iso(today + timedelta(days=interval))
    if sched:
        conn.execute(
            "UPDATE revision_schedule SET step=?, interval_days=?, due_date=?, last_reviewed_at=?, review_count=?, lapses=?, "
            "last_rating=?, reason=? WHERE topic_id = ?",
            (step, interval, due, now_iso(), count, lapses, rating, reason, topic_id),
        )
    else:
        conn.execute(
            "INSERT INTO revision_schedule (topic_id, user_id, step, interval_days, due_date, last_reviewed_at, review_count, "
            "lapses, last_rating, reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (topic_id, user_id, step, interval, due, now_iso(), count, lapses, rating, reason),
        )
    ensure_progress(conn, user_id, topic_id)
    conn.execute("UPDATE topic_progress SET revisions_done = revisions_done + 1, last_studied_at = ? WHERE topic_id = ?",
                 (now_iso(), topic_id))
    if rating == "again":
        set_status(conn, user_id, topic_id, "needs_revision", "revision", "Recall was difficult in your last revision", today)
    else:
        set_status(conn, user_id, topic_id, "understood", "revision", f"Revised on {nice(today)} ({rating})", today)
    log_event(conn, user_id, "revision_completed", topic_id, detail=rating)
    return {"due_date": due, "interval_days": interval, "step": step, "reason": reason}


# ----------------------------------------------------------- candidates --

def subject_exams(conn, user_id, semester_id, today):
    """subject_id -> (date, title) of the next exam (semester-wide exams apply to every subject)."""
    rows = conn.execute(
        "SELECT subject_id, exam_date, title FROM exams WHERE user_id = ? AND semester_id = ? AND exam_date >= ? "
        "ORDER BY exam_date",
        (user_id, semester_id, iso(today)),
    ).fetchall()
    general, per = None, {}
    for r in rows:
        if r["subject_id"] is None:
            general = general or (r["exam_date"], r["title"])
        elif r["subject_id"] not in per:
            per[r["subject_id"]] = (r["exam_date"], r["title"])
    return per, general


def candidates(conn, user_id, today, semester=None):
    semester = semester or current_semester(conn, user_id)
    if not semester:
        return []
    sync_due_revisions(conn, user_id, today)
    per_exam, general_exam = subject_exams(conn, user_id, semester["id"], today)
    rows = conn.execute(
        """SELECT t.id, t.title, t.est_minutes, t.position, t.subject_id, t.unit_id,
                  u.title AS unit_title, u.position AS unit_position, s.name AS subject_name,
                  COALESCE(p.status, 'not_started') AS status, p.status_reason, p.assessment_correct, p.assessment_total,
                  p.last_studied_at, r.due_date
           FROM topics t JOIN units u ON u.id = t.unit_id JOIN subjects s ON s.id = t.subject_id
           LEFT JOIN topic_progress p ON p.topic_id = t.id
           LEFT JOIN revision_schedule r ON r.topic_id = t.id
           WHERE t.user_id = ? AND s.semester_id = ? AND t.parent_id IS NULL
           ORDER BY s.position, u.position, t.position""",
        (user_id, semester["id"]),
    ).fetchall()
    skipped = {r["topic_id"] for r in conn.execute(
        "SELECT topic_id FROM study_tasks WHERE user_id = ? AND status = 'skipped' AND scheduled_date >= ?",
        (user_id, iso(today - timedelta(days=2))))}
    by_subject_rank = {}
    out = []
    for r in rows:
        rank = by_subject_rank.get(r["subject_id"], 0)
        by_subject_rank[r["subject_id"]] = rank + 1
        exam = per_exam.get(r["subject_id"]) or general_exam
        days = (parse_date(exam[0]) - today).days if exam else None
        urgency = max(0.0, min(1.0, (45 - days) / 45)) if days is not None else 0.0
        status = r["status"]
        due = r["due_date"] and r["due_date"] <= iso(today)
        weak = (r["assessment_total"] or 0) >= 3 and (r["assessment_correct"] or 0) / r["assessment_total"] < 0.6
        reasons = []
        if status == "confused":
            score, kind, minutes = 3.0 + 2 * urgency, "clarify", 25
            reasons.append("You marked this topic as confusing")
        elif status == "needs_revision" or due:
            score, kind, minutes = 2.5 + 2 * urgency, "revise", 20
            reasons.append(r["status_reason"] or "Revision is due")
        elif status == "learning":
            score, kind, minutes = 2.0 + 2 * urgency, "continue", 30
            reasons.append("You started this topic but haven't marked it understood yet")
        elif status == "not_started":
            score, kind = 1.0 + 3 * urgency + max(0.0, 0.6 - 0.05 * rank), "learn"
            minutes = r["est_minutes"] or 40
            reasons.append(f"Next topic in {r['unit_title']}")
        else:  # understood, not due
            if days is not None and days <= 7:
                score, kind, minutes = 0.8 + urgency, "revise", 15
                reasons.append("Quick refresher before the exam")
            else:
                continue
        if weak:
            score += 1.5
            pct = round(100 * r["assessment_correct"] / r["assessment_total"])
            if not any("practice score" in x.lower() for x in reasons):
                reasons.append(f"Your practice score here is {pct}%")
            if kind in ("learn", "continue"):
                kind = "practice"
        if days is not None and urgency > 0:
            reasons.append(f"{exam[1]} in {days} day{'s' if days != 1 else ''}" if days else f"{exam[1]} is today")
        if r["id"] in skipped:
            score -= 1.0
        out.append({
            "topic_id": r["id"], "topic_title": r["title"], "subject_id": r["subject_id"], "subject_name": r["subject_name"],
            "unit_title": r["unit_title"], "status": status, "kind": kind, "score": round(score, 3),
            "est_minutes": int(minutes), "reasons": reasons, "exam_days": days,
        })
    out.sort(key=lambda c: -c["score"])
    return out


TASK_VERB = {"learn": "Learn", "continue": "Continue", "revise": "Revise", "clarify": "Clarify", "practice": "Practise"}


def _task_row(conn, row):
    d = dict(row)
    if d.get("topic_id"):
        t = conn.execute(
            """SELECT t.title, t.unit_id, u.title AS unit_title, s.name AS subject_name, COALESCE(p.status,'not_started') AS topic_status
               FROM topics t JOIN units u ON u.id = t.unit_id JOIN subjects s ON s.id = t.subject_id
               LEFT JOIN topic_progress p ON p.topic_id = t.id WHERE t.id = ?""",
            (d["topic_id"],),
        ).fetchone()
        if t:
            d.update({"topic_title": t["title"], "unit_id": t["unit_id"], "unit_title": t["unit_title"],
                      "subject_name": t["subject_name"], "topic_status": t["topic_status"]})
    return d


def tasks_for(conn, user_id, day):
    rows = conn.execute(
        "SELECT * FROM study_tasks WHERE user_id = ? AND scheduled_date = ? ORDER BY position, id", (user_id, iso(day))
    ).fetchall()
    return [_task_row(conn, r) for r in rows]


def generate_plan(conn, user_id, day, today, regenerate=False):
    """Create (or top up) the plan for `day`. Past days are never regenerated."""
    prefs = get_prefs(conn, user_id)
    budget = int(prefs["weekday_minutes"][day.weekday()])
    plan = conn.execute("SELECT * FROM study_plans WHERE user_id = ? AND plan_date = ?", (user_id, iso(day))).fetchone()
    if plan and not regenerate:
        return plan["id"], budget
    if day < today:
        return (plan["id"] if plan else None), budget
    if plan:
        plan_id = plan["id"]
        conn.execute("UPDATE study_plans SET generated_at = ?, minutes_budget = ? WHERE id = ?", (now_iso(), budget, plan_id))
        conn.execute(
            "DELETE FROM study_tasks WHERE user_id = ? AND scheduled_date = ? AND status = 'pending' AND manual = 0 "
            "AND original_date IS NULL",
            (user_id, iso(day)),
        )
    else:
        plan_id = conn.execute(
            "INSERT INTO study_plans (user_id, plan_date, minutes_budget, generated_at) VALUES (?,?,?,?)",
            (user_id, iso(day), budget, now_iso()),
        ).lastrowid
    existing = conn.execute(
        "SELECT topic_id, est_minutes, status, subject_id FROM study_tasks WHERE user_id = ? AND scheduled_date = ?",
        (user_id, iso(day)),
    ).fetchall()
    used = sum(r["est_minutes"] for r in existing if r["status"] != "skipped")
    taken = {r["topic_id"] for r in existing}
    # topics already planned on other upcoming days stay there
    taken |= {r["topic_id"] for r in conn.execute(
        "SELECT topic_id FROM study_tasks WHERE user_id = ? AND scheduled_date > ? AND status IN ('pending','in_progress')",
        (user_id, iso(day)))}
    per_subject = {}
    for r in existing:
        per_subject[r["subject_id"]] = per_subject.get(r["subject_id"], 0) + 1
    count = len([r for r in existing if r["status"] != "skipped"])
    position = len(existing)
    cands = candidates(conn, user_id, day)
    n_subjects = len({c["subject_id"] for c in cands}) or 1
    per_subject_cap = 2 if n_subjects > 1 else prefs["max_tasks"]
    for c in cands:
        if count >= prefs["max_tasks"] or used >= budget:
            break
        if c["topic_id"] in taken or per_subject.get(c["subject_id"], 0) >= per_subject_cap:
            continue
        minutes = min(c["est_minutes"], max(15, budget - used)) if used + c["est_minutes"] > budget else c["est_minutes"]
        if used + minutes > budget + 10 and count > 0:
            continue
        conn.execute(
            "INSERT INTO study_tasks (user_id, plan_id, topic_id, subject_id, kind, title, reason, est_minutes, status, "
            "position, scheduled_date, created_at) VALUES (?,?,?,?,?,?,?,?,'pending',?,?,?)",
            (user_id, plan_id, c["topic_id"], c["subject_id"], c["kind"], f"{TASK_VERB[c['kind']]}: {c['topic_title']}",
             " · ".join(c["reasons"]), minutes, position, iso(day), now_iso()),
        )
        position += 1
        count += 1
        used += minutes
        taken.add(c["topic_id"])
        per_subject[c["subject_id"]] = per_subject.get(c["subject_id"], 0) + 1
    conn.commit()
    return plan_id, budget
