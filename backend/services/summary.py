"""Progress roll-ups shared by the subject, unit, dashboard and progress endpoints (computed, never stored)."""
from backend.services.planner import STATUSES


def empty_counts():
    return {s: 0 for s in STATUSES}


def rollup(counts):
    total = sum(counts.values())
    covered = counts["understood"] + counts["needs_revision"]
    return {
        "total": total,
        "counts": counts,
        "covered": covered,
        "understood": counts["understood"],
        "completion_pct": round(100 * covered / total) if total else 0,
    }


def topic_rows(conn, user_id, where="", params=()):
    """Top-level topics with their status and revision due date."""
    return conn.execute(
        f"""SELECT t.id, t.subject_id, t.unit_id, COALESCE(p.status,'not_started') AS status, r.due_date
            FROM topics t LEFT JOIN topic_progress p ON p.topic_id = t.id
            LEFT JOIN revision_schedule r ON r.topic_id = t.id
            WHERE t.user_id = ? AND t.parent_id IS NULL {where}""",
        (user_id, *params),
    ).fetchall()


def by_key(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r[key], empty_counts())[r["status"]] += 1
    return {k: rollup(v) for k, v in out.items()}


def overall(rows):
    counts = empty_counts()
    for r in rows:
        counts[r["status"]] += 1
    return rollup(counts)
