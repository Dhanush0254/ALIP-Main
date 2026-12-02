"""
Scope-aware retrieval over a student's own study materials.

Scopes (narrowest first): topic -> unit -> subject -> semester (all of the student's materials).
Candidate chunks come from the widest scope requested, but a chunk earns a boost for each level of academic
context it shares with the query, so the current topic's notes win ties against the rest of the subject:

    final = cosine(tfidf(query), tfidf(chunk)) * (1 + boost[scope_of_chunk])

If nothing in the subject matches at all, the search widens to every material the student owns and the
result says so (`widened=True`) so the UI and the tutor can tell the student.
Only chunks from documents with status 'ready' and kind 'material' are used; syllabus files never pose as notes.
"""
import hashlib
from collections import OrderedDict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BOOST = {"topic": 0.6, "subtopic": 0.5, "unit": 0.25, "subject": 0.08, "semester": 0.0}
MIN_SCORE = 0.04
# The tutor answers only from notes whose best match reaches this cosine similarity; below it the question is treated
# as outside the student's material and the offline tutor says so. Chosen on the evaluation corpus
# (scripts/run_experiments_v2.py, threshold_sweep_subject_page): 0.10 kept 98.6 % of in-scope questions answerable and
# refused 10 of 12 off-topic questions there (before widening). It was tuned on that same question set, so treat it as a starting value.
TUTOR_MIN_SIMILARITY = 0.10
# On a topic page the topic itself is strong context, so short follow-up doubts ("how many levels are there?") may match
# the topic's own notes more weakly; those chunks need only this similarity.
TUTOR_MIN_SIMILARITY_IN_TOPIC = 0.05
TUTOR_MIN_SIMILARITY_WIDENED = 0.15  # when nothing matched in the current subject and other subjects are searched
TUTOR_THRESHOLDS ={"topic": TUTOR_MIN_SIMILARITY_IN_TOPIC, "subtopic": TUTOR_MIN_SIMILARITY_IN_TOPIC}

_index_cache = OrderedDict()  # key -> (vectorizer, matrix)
_CACHE_SIZE = 32


def _load_chunks(conn, user_id, subject_id=None, semester_id=None):
    sql = """SELECT c.id, c.text, c.chunk_index, c.page, d.id AS doc_id,
                    COALESCE(NULLIF(d.display_name,''), d.filename) AS doc_name,
                    d.subject_id, d.unit_id, d.topic_id
             FROM chunks c JOIN documents d ON d.id = c.document_id
             WHERE d.user_id = ? AND COALESCE(d.kind,'material') = 'material' AND COALESCE(d.status,'ready') = 'ready'"""
    params = [user_id]
    if subject_id:
        sql += " AND d.subject_id = ?"
        params.append(subject_id)
    elif semester_id:
        sql += " AND (d.subject_id IN (SELECT id FROM subjects WHERE semester_id = ? AND user_id = ?) OR d.subject_id IS NULL)"
        params += [semester_id, user_id]
    sql += " ORDER BY c.id"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def _index(rows):
    key = hashlib.sha1(",".join(str(r["id"]) for r in rows).encode()).hexdigest()
    if key in _index_cache:
        _index_cache.move_to_end(key)
        return _index_cache[key]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([r["text"] for r in rows])
    except ValueError:  # empty vocabulary
        return None, None
    _index_cache[key] = (vectorizer, matrix)
    if len(_index_cache) > _CACHE_SIZE:
        _index_cache.popitem(last=False)
    return vectorizer, matrix


def _scope_of(row, topic_ids, unit_id, subject_id):
    if row["topic_id"] and topic_ids and row["topic_id"] == topic_ids[0]:
        return "topic"
    if row["topic_id"] and topic_ids and row["topic_id"] in topic_ids[1:]:
        return "subtopic"
    if unit_id and row["unit_id"] == unit_id:
        return "unit"
    if subject_id and row["subject_id"] == subject_id:
        return "subject"
    return "semester"


def _rank(rows, query, topic_ids, unit_id, subject_id, k, min_sim=MIN_SCORE):
    if not rows:
        return []
    vectorizer, matrix = _index(rows)
    if vectorizer is None:
        return []
    sims = cosine_similarity(vectorizer.transform([query]), matrix).flatten()
    scored = []
    for i, sim in enumerate(sims):
        if sim <= 0:
            continue
        scope = _scope_of(rows[i], topic_ids, unit_id, subject_id)
        scored.append((float(sim) * (1 + BOOST[scope]), float(sim), scope, rows[i]))
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for final, sim, scope, r in scored[:k]:
        floor = min_sim.get(scope, min_sim.get("default", MIN_SCORE)) if isinstance(min_sim, dict) else min_sim
        if sim < floor:
            continue
        out.append({
            "chunk_id": r["id"], "text": r["text"], "score": round(final, 4), "similarity": round(sim, 4),
            "scope": scope, "doc_id": r["doc_id"], "doc_name": r["doc_name"], "chunk_index": r["chunk_index"],
            "page": r["page"],
        })
    return out


def retrieve(conn, user_id, query, topic=None, unit_id=None, subject_id=None, semester_id=None, k=5, widen=True,
             min_sim=MIN_SCORE):
    """topic: dict row of the current topic (or None). Returns (results, widened)."""
    topic_ids = []
    if topic:
        topic_ids = [topic["id"]] + [r["id"] for r in conn.execute(
            "SELECT id FROM topics WHERE parent_id = ? AND user_id = ?", (topic["id"], user_id))]
        if topic.get("parent_id"):
            topic_ids.append(topic["parent_id"])
        unit_id = unit_id or topic["unit_id"]
        subject_id = subject_id or topic["subject_id"]
    rows = _load_chunks(conn, user_id, subject_id=subject_id, semester_id=None if subject_id else semester_id)
    results = _rank(rows, query, topic_ids, unit_id, subject_id, k, min_sim)
    if results or not widen or not subject_id:
        return results, False
    rows = _load_chunks(conn, user_id, semester_id=semester_id) if semester_id else _load_chunks(conn, user_id)
    rows = [r for r in rows if r["subject_id"] != subject_id]
    return _rank(rows, query, topic_ids, unit_id, subject_id, k, min_sim), True


def topic_material_chunks(conn, user_id, topic, limit=12):
    """Context for generating a lesson: the topic's own notes first, then the best matches in the subject."""
    query = " ".join(filter(None, [topic["title"], topic.get("parent_title") or "", topic.get("description") or ""]))
    subs = [r["title"] for r in conn.execute(
        "SELECT title FROM topics WHERE parent_id = ? AND user_id = ? ORDER BY position", (topic["id"], user_id))]
    if subs:
        query += " " + " ".join(subs)
    results, widened = retrieve(conn, user_id, query, topic=topic, k=limit, widen=False)
    # every chunk attached directly to the topic counts, even with low lexical overlap
    own = conn.execute(
        """SELECT c.id, c.text, c.chunk_index, c.page, d.id AS doc_id, COALESCE(NULLIF(d.display_name,''), d.filename) AS doc_name
           FROM chunks c JOIN documents d ON d.id = c.document_id
           WHERE d.user_id = ? AND d.topic_id = ? AND COALESCE(d.status,'ready')='ready' AND COALESCE(d.kind,'material')='material'
           ORDER BY d.id, c.chunk_index LIMIT 40""",
        (user_id, topic["id"]),
    ).fetchall()
    have = {r["chunk_id"] for r in results}
    for r in own:
        if r["id"] not in have and len(results) < limit + 6:
            results.append({"chunk_id": r["id"], "text": r["text"], "score": 0.05, "similarity": 0.0, "scope": "topic",
                            "doc_id": r["doc_id"], "doc_name": r["doc_name"], "chunk_index": r["chunk_index"],
                            "page": r["page"]})
    return results


def source_hash(chunks, *extra):
    h = hashlib.sha1()
    for c in chunks:
        h.update(str(c["chunk_id"]).encode())
        h.update(c["text"][:200].encode("utf-8", "ignore"))
    for e in extra:
        h.update(str(e).encode("utf-8", "ignore"))
    return h.hexdigest()


def top_terms(texts, n=10):
    if not texts:
        return []
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=400,
                              token_pattern=r"(?u)\b[A-Za-z][A-Za-z\-]{2,}\b")
        m = vec.fit_transform(texts)
        scores = np.asarray(m.sum(axis=0)).ravel()
        terms = vec.get_feature_names_out()
        order = np.argsort(scores)[::-1]
        out = []
        for i in order:
            t = terms[i]
            if any(t in o or o in t for o in out):
                continue
            out.append(t)
            if len(out) >= n:
                break
        return out
    except ValueError:
        return []
