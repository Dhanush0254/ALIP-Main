"""
Topic lessons, learning resources and tutor answers.

Two engines produce the same shapes:
  * "llm"        - Claude, grounded in numbered excerpts of the student's notes; anything not supported by the notes
                   must be labelled as supplementary ("Beyond your notes").
  * "extractive" - fully offline: selects and arranges sentences from the student's own notes (definitions,
                   steps, examples, applications ...). It never writes new facts, so it can only say what the
                   notes say; when the notes are missing it says so instead of inventing content.

Everything returned carries `generator` and `grounding` so the UI can be honest about where text came from:
  grounding = "notes" (all from the student's materials) | "partial" (notes + labelled supplementary knowledge)
            | "supplementary" (no relevant notes; general knowledge, labelled) | "none" (nothing to show)
"""
import random
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.services import llm, retrieval

LEVELS = {
    "standard": "Standard",
    "simple": "Simple",
    "beginner": "Beginner-friendly",
    "detailed": "Detailed academic",
    "exam": "Exam-oriented",
    "examples": "Example-based",
}
RESOURCE_KINDS = ("summary", "key_concepts", "flashcards", "mcq", "short_answer", "revision_notes")

DEF_RE = re.compile(r"\b(is|are|refers to|is defined as|is called|means|is known as|can be defined as)\b", re.I)
EXAMPLE_RE = re.compile(r"\b(for example|for instance|e\.g\.|such as|example|consider|illustrat)", re.I)
APP_RE = re.compile(r"\b(used (?:in|for|to)|applications?|applied|in practice|real[- ]world|commonly used|useful (?:for|in)|helps)\b", re.I)
STEP_RE = re.compile(r"^\s*(?:step\s*\d+|\d+[.)]|first(?:ly)?|second(?:ly)?|then|next|finally|after that)\b", re.I)
ADV_RE = re.compile(r"\b(advantage|benefit|disadvantage|drawback|limitation)\w*\b", re.I)


# ------------------------------------------------------------- sentences --

def _sentences(chunks):
    out, seen = [], set()
    for c in chunks:
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])|\n+", c["text"])
        for p in parts:
            s = re.sub(r"\s+", " ", p).strip()
            if len(s) < 25 or len(s) > 420 or not re.search(r"[a-z]", s):
                continue
            if s[0].islower() or s[0] in ",;:)":  # fragment left by chunk overlap
                continue
            key = s.lower()[:120]
            if key in seen:
                continue
            seen.add(key)
            out.append({"text": s, "doc_id": c["doc_id"], "doc_name": c["doc_name"], "page": c.get("page"),
                        "scope": c.get("scope", ""), "order": len(out)})
    return out


def _rank_sentences(sentences, query):
    if not sentences:
        return []
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        m = vec.fit_transform([query] + [s["text"] for s in sentences])
        sims = cosine_similarity(m[0:1], m[1:]).flatten()
    except ValueError:
        sims = [0.0] * len(sentences)
    ranked = []
    for s, sim in zip(sentences, sims):
        bonus = 0.15 if s["scope"] in ("topic", "subtopic") else 0.0
        ranked.append({**s, "rel": float(sim) + bonus})
    ranked.sort(key=lambda s: s["rel"], reverse=True)
    return ranked


def _mentions(sentence, terms):
    low = sentence.lower()
    return any(t.lower() in low for t in terms if len(t) > 2)


def _sources(items):
    seen, out = set(), []
    for s in items:
        key = (s["doc_id"], s.get("page"))
        if key in seen:
            continue
        seen.add(key)
        out.append({"doc_id": s["doc_id"], "doc_name": s["doc_name"], "page": s.get("page"), "scope": s.get("scope", "")})
    return out[:8]


def _subtopics(conn, topic):
    return [r["title"] for r in conn.execute(
        "SELECT title FROM topics WHERE parent_id = ? AND user_id = ? ORDER BY position", (topic["id"], topic["user_id"]))]


def objectives_for(topic, subtopics):
    base = topic["title"]
    objs = [f"Explain what {base} is and why it matters"]
    for s in subtopics[:4]:
        objs.append(f"Describe {s}")
    if len(objs) < 3:
        objs.append(f"Apply {base} to an example problem")
    objs.append(f"Answer exam questions on {base}")
    return objs[:5]


def estimate_minutes(topic, subtopics, chunks):
    if topic.get("est_minutes"):
        return int(topic["est_minutes"])
    words = sum(len(c["text"].split()) for c in chunks if c.get("scope") in ("topic", "subtopic"))
    est = 20 + 8 * len(subtopics) + min(40, words // 180 * 5)
    return int(max(15, min(90, round(est / 5) * 5)))


# --------------------------------------------------------- extractive engine

def _pick(ranked, pred, n, used):
    out = []
    for s in ranked:
        if s["text"] in used or not pred(s):
            continue
        out.append(s)
        used.add(s["text"])
        if len(out) >= n:
            break
    return out


def _shorten(text, max_words=28):
    words = text.split()
    if len(words) <= max_words:
        return text
    cut = " ".join(words[:max_words])
    return cut.rstrip(",;:") + "…"


def _extractive_lesson(topic, subtopics, chunks, level):
    terms = [topic["title"]] + subtopics
    query = " ".join(terms + [topic.get("description") or ""])
    ranked = _rank_sentences(_sentences(chunks), query)
    relevant = [s for s in ranked if s["rel"] > 0.02 or s["scope"] in ("topic", "subtopic")]
    used = set()
    # an opening definition: prefer one that names the topic, then the earliest definition in the topic's own notes
    defs_first = sorted(relevant, key=lambda s: -(s["rel"] + (0.25 if _mentions(s["text"], terms) else 0)
                                                  + (0.15 if s["order"] < 4 and s["scope"] in ("topic", "subtopic") else 0)))
    intro = _pick(defs_first, lambda s: DEF_RE.search(s["text"]), 1, used) or _pick(relevant, lambda s: True, 1, used)
    concepts = []
    for sub in subtopics[:8]:
        hit = _pick(relevant, lambda s, sub=sub: sub.lower() in s["text"].lower(), 1, used)
        if hit:
            concepts.append((sub, hit[0]))
    for term in retrieval.top_terms([s["text"] for s in relevant[:30]], n=8):
        if len(concepts) >= 6:
            break
        if any(term.lower() in c[0].lower() for c in concepts) or term.lower() in topic["title"].lower():
            continue
        hit = _pick(relevant, lambda s, term=term: term in s["text"].lower() and DEF_RE.search(s["text"]), 1, used)
        if hit:
            concepts.append((term.capitalize(), hit[0]))
    steps = _pick(relevant, lambda s: STEP_RE.search(s["text"]), 6, used)
    examples = _pick(relevant, lambda s: EXAMPLE_RE.search(s["text"]), 3, used)
    apps = _pick(relevant, lambda s: APP_RE.search(s["text"]), 3, used)
    detail = _pick(relevant, lambda s: True, 6 if level in ("detailed", "standard") else 3, used)
    adv = _pick(relevant, lambda s: ADV_RE.search(s["text"]), 3, used)
    all_used = intro + [c[1] for c in concepts] + steps + examples + apps + detail + adv
    key_points = [_shorten(s["text"]) for s in sorted(intro + detail + [c[1] for c in concepts], key=lambda s: -s["rel"])[:5]]
    summary_src = sorted((intro + detail)[:3], key=lambda s: -s["rel"])[:2]

    def para(items):
        return " ".join(s["text"] for s in items)

    sec = {
        "introduction": {"key": "introduction", "title": "Introduction", "kind": "text", "body": para(intro)},
        "explanation": {"key": "explanation", "title": "Detailed explanation", "kind": "text", "body": para(detail)},
        "concepts": {"key": "concepts", "title": "Important concepts", "kind": "list",
                     "items": [f"**{name}** — {s['text']}" for name, s in concepts]},
        "steps": {"key": "steps", "title": "Step by step", "kind": "steps", "items": [s["text"] for s in steps]},
        "examples": {"key": "examples", "title": "Examples", "kind": "list", "items": [s["text"] for s in examples]},
        "applications": {"key": "applications", "title": "Real-world applications", "kind": "list",
                         "items": [s["text"] for s in apps]},
        "advantages": {"key": "advantages", "title": "Advantages and limitations", "kind": "list",
                       "items": [s["text"] for s in adv]},
        "key_points": {"key": "key_points", "title": "Key points", "kind": "list", "items": key_points},
        "summary": {"key": "summary", "title": "Summary", "kind": "text", "body": para(summary_src)},
    }
    exam_q = [f"Define {topic['title']}."] + [f"Explain {s} with a suitable example." for s in subtopics[:3]]
    if len(subtopics) >= 2:
        exam_q.append(f"Differentiate between {subtopics[0]} and {subtopics[1]}.")
    sec["exam_questions"] = {"key": "exam_questions", "title": "Likely exam questions", "kind": "list",
                             "items": exam_q, "note": "Question patterns built from your syllabus topics."}
    order = {
        "standard": ["introduction", "explanation", "concepts", "steps", "examples", "applications", "key_points", "summary"],
        "detailed": ["introduction", "explanation", "concepts", "steps", "examples", "applications", "advantages", "key_points", "summary"],
        "simple": ["introduction", "key_points", "summary"],
        "beginner": ["introduction", "concepts", "examples", "key_points", "summary"],
        "exam": ["introduction", "key_points", "concepts", "advantages", "exam_questions", "summary"],
        "examples": ["introduction", "examples", "applications", "steps", "summary"],
    }[level]
    sections = []
    for key in order:
        s = dict(sec[key])
        if level == "simple" and s.get("body"):
            s["body"] = " ".join(_shorten(x, 22) for x in re.split(r"(?<=[.!?])\s+", s["body"])[:2])
        if (s.get("body") or s.get("items")):
            s["origin"] = "syllabus" if key == "exam_questions" else "notes"
            sections.append(s)
    return sections, _sources(all_used)


# ------------------------------------------------------------- LLM engine --

LESSON_SCHEMA = llm.obj({
    "objectives": llm.arr(llm.STR),
    "sections": llm.arr(llm.obj({
        "key": {"type": "string", "enum": ["introduction", "explanation", "concepts", "steps", "examples",
                                            "applications", "advantages", "key_points", "exam_questions", "summary"]},
        "title": llm.STR,
        "kind": {"type": "string", "enum": ["text", "list", "steps"]},
        "body": llm.STR,
        "items": llm.arr(llm.STR),
        "origin": {"type": "string", "enum": ["notes", "supplementary"]},
        "source_ids": llm.arr(llm.INT),
    })),
})

LEVEL_GUIDE = {
    "standard": "a clear, complete explanation for an engineering undergraduate",
    "simple": "very simple language, short sentences, no jargon without explanation; about half the usual length",
    "beginner": "beginner-friendly: start from first principles, define every term, use an analogy",
    "detailed": "a detailed academic explanation with precise terminology, as a textbook would",
    "exam": "exam-oriented: definitions, key points, diagrams to draw (describe them), likely questions with answer outlines",
    "examples": "example-based: teach mainly through worked examples and real-world applications",
}


def _numbered(chunks):
    return "\n\n".join(f"[S{i}] ({c['doc_name']}{', p.' + str(c['page']) if c.get('page') else ''})\n{c['text']}"
                       for i, c in enumerate(chunks, start=1))


def _context_line(ctx):
    parts = []
    if ctx.get("subject"):
        parts.append(f"Subject: {ctx['subject']['name']}")
    if ctx.get("unit"):
        parts.append(f"Unit: {ctx['unit']['title']}")
    if ctx.get("topic"):
        parts.append(f"Topic: {ctx['topic']['title']}")
    return " | ".join(parts)


def _llm_lesson(topic, subtopics, chunks, level, ctx):
    syllabus = f"Syllabus topic: {topic['title']}"
    if subtopics:
        syllabus += f"\nSubtopics: {', '.join(subtopics)}"
    if topic.get("description"):
        syllabus += f"\nSyllabus description: {topic['description']}"
    prompt = (
        f"{_context_line(ctx)}\n{syllabus}\n\nStudent's notes (numbered excerpts):\n"
        f"{_numbered(chunks) if chunks else '(no notes uploaded for this topic)'}\n\n"
        f"Write a lesson on this topic as {LEVEL_GUIDE[level]}. Include sections that the material supports from: "
        "introduction, explanation, concepts, steps, examples, applications, advantages, key_points, exam_questions, "
        "summary. Base everything on the excerpts and cite them in source_ids (the S-numbers). Cover every syllabus "
        "subtopic. If you must add knowledge that the excerpts do not contain, put it in its own section with "
        "origin='supplementary' and no source_ids; never present it as coming from the notes. Use Markdown in body "
        "and items. Use 'body' for kind=text and 'items' for list/steps (leave the other empty)."
    )
    data = llm.complete_json(
        "You are ALIP, a careful tutor for B.Tech students. You teach from the student's own notes.",
        prompt, LESSON_SCHEMA, max_tokens=12000, effort="medium",
    )
    sections, used = [], set()
    for s in data.get("sections", []):
        if not (s.get("body") or s.get("items")):
            continue
        ids = [i for i in s.get("source_ids", []) if 1 <= i <= len(chunks)]
        if s.get("origin") == "notes" and chunks and not ids:
            ids = []
        used.update(ids)
        sections.append({"key": s["key"], "title": s["title"], "kind": s["kind"], "body": s.get("body", ""),
                         "items": s.get("items", []), "origin": s.get("origin", "notes") if chunks else "supplementary"})
    sources = _sources([{**chunks[i - 1]} for i in sorted(used)]) if used else _sources(chunks[:4])
    return sections, sources, data.get("objectives", [])[:6]


# ---------------------------------------------------------------- public --

def build_lesson(conn, topic, level, ctx):
    """Returns (payload, source_hash). Caller handles caching."""
    subtopics = _subtopics(conn, topic)
    chunks = retrieval.topic_material_chunks(conn, topic["user_id"], topic)
    engine = "llm" if llm.available() else "extractive"
    shash = retrieval.source_hash(chunks, topic["title"], topic.get("description"), ",".join(subtopics), level, engine)
    objectives = objectives_for(topic, subtopics)
    notice = None
    sections, sources = [], []
    if engine == "llm":
        try:
            sections, sources, llm_obj = _llm_lesson(topic, subtopics, chunks, level, ctx)
            objectives = llm_obj or objectives
        except llm.LLMError:
            engine = "extractive"
            notice = "The AI service was unavailable, so this lesson was assembled directly from your notes."
    if engine == "extractive":
        if chunks:
            sections, sources = _extractive_lesson(topic, subtopics, chunks, level)
        if not sections:
            notice = ("No study material is linked to this topic yet, so there is nothing to teach from. Upload notes "
                      "for this topic (or its unit) and the lesson will be built from them.")
    origins = {s["origin"] for s in sections}
    if not sections:
        grounding = "none"
    elif origins <= {"notes", "syllabus"}:
        grounding = "notes"
    elif "notes" in origins:
        grounding = "partial"
    else:
        grounding = "supplementary"
    payload = {
        "level": level, "level_label": LEVELS[level], "generator": engine, "grounding": grounding,
        "objectives": objectives, "est_minutes": estimate_minutes(topic, subtopics, chunks),
        "subtopics": subtopics, "sections": sections, "sources": sources, "notice": notice,
        "material_chunks": len(chunks),
    }
    return payload, shash


# ------------------------------------------------------------ resources --

def _cloze_mcq(sentences, terms, n=5):
    qs, used_terms = [], set()
    pool = [t for t in terms if len(t) > 3]
    random.shuffle(sentences)
    for s in sentences:
        if len(qs) >= n:
            break
        low = s["text"].lower()
        term = next((t for t in pool if t not in used_terms and re.search(r"\b" + re.escape(t) + r"\b", low)), None)
        if not term:
            continue
        distractors = [t for t in pool if t != term and t not in term and term not in t]
        if len(distractors) < 3:
            continue
        used_terms.add(term)
        random.shuffle(distractors)
        options = [term] + distractors[:3]
        random.shuffle(options)
        blanked = re.compile(re.escape(term), re.I).sub("_____", s["text"], count=1)
        qs.append({"question": f"Fill in the blank: {blanked}", "options": options, "answer_index": options.index(term),
                   "explanation": s["text"], "source": {"doc_name": s["doc_name"], "page": s.get("page")}})
    return qs


def _extractive_resource(kind, topic, subtopics, chunks):
    terms = [topic["title"]] + subtopics
    ranked = _rank_sentences(_sentences(chunks), " ".join(terms))
    relevant = [s for s in ranked if s["rel"] > 0.02 or s["scope"] in ("topic", "subtopic")][:40]
    defs = [s for s in relevant if DEF_RE.search(s["text"])]
    if kind == "summary":
        pts = [_shorten(s["text"], 32) for s in relevant[:6]]
        return {"summary": " ".join(s["text"] for s in relevant[:3]), "key_points": pts}
    if kind == "key_concepts":
        out = []
        for name in subtopics + retrieval.top_terms([s["text"] for s in relevant], 10):
            hit = next((s for s in defs + relevant if name.lower() in s["text"].lower()), None)
            if hit and not any(o["term"].lower() == name.lower() for o in out):
                out.append({"term": name if name[0].isupper() else name.capitalize(), "explanation": hit["text"]})
            if len(out) >= 8:
                break
        return {"concepts": out}
    if kind == "flashcards":
        cards = []
        for s in defs[:12]:
            m = re.match(r"^(?:An?|The)?\s*([A-Za-z0-9 \-()/]{3,60}?)\s+(?:is|are|refers to|is defined as|means|is called)\b", s["text"])
            front = f"What is {m.group(1).strip()}?" if m else f"Explain: {_shorten(s['text'], 8)}"
            cards.append({"front": front, "back": s["text"]})
        for sub in subtopics:
            if len(cards) >= 12:
                break
            hit = next((s for s in relevant if sub.lower() in s["text"].lower()), None)
            if hit and not any(sub.lower() in c["front"].lower() for c in cards):
                cards.append({"front": f"Explain {sub}.", "back": hit["text"]})
        return {"cards": cards[:12]}
    if kind == "mcq":
        pool = retrieval.top_terms([s["text"] for s in relevant], 30) + [t.lower() for t in subtopics]
        return {"questions": _cloze_mcq(list(relevant), pool, n=6)}
    if kind == "short_answer":
        qs = []
        for sub in ([topic["title"]] + subtopics)[:6]:
            hits = [s for s in relevant if sub.lower() in s["text"].lower()][:2]
            if hits:
                qs.append({"question": f"Explain {sub}." if sub != topic["title"] else f"Define {sub}.",
                           "answer": " ".join(h["text"] for h in hits)})
        return {"questions": qs}
    if kind == "revision_notes":
        lines = [f"## {topic['title']}"]
        if defs:
            lines.append(f"**Definition:** {defs[0]['text']}")
        for sub in subtopics:
            hit = next((s for s in relevant if sub.lower() in s["text"].lower()), None)
            if hit:
                lines.append(f"- **{sub}:** {_shorten(hit['text'], 30)}")
        for s in relevant[:4]:
            if s["text"] not in "\n".join(lines):
                lines.append(f"- {_shorten(s['text'], 30)}")
        return {"notes": "\n".join(lines) if len(lines) > 1 else ""}
    raise ValueError(kind)


RESOURCE_SCHEMAS = {
    "summary": llm.obj({"summary": llm.STR, "key_points": llm.arr(llm.STR)}),
    "key_concepts": llm.obj({"concepts": llm.arr(llm.obj({"term": llm.STR, "explanation": llm.STR}))}),
    "flashcards": llm.obj({"cards": llm.arr(llm.obj({"front": llm.STR, "back": llm.STR}))}),
    "mcq": llm.obj({"questions": llm.arr(llm.obj({"question": llm.STR, "options": llm.arr(llm.STR),
                                                    "answer_index": llm.INT, "explanation": llm.STR}))}),
    "short_answer": llm.obj({"questions": llm.arr(llm.obj({"question": llm.STR, "answer": llm.STR}))}),
    "revision_notes": llm.obj({"notes": llm.STR}),
}
RESOURCE_ASK = {
    "summary": "a concise topic summary (one paragraph) and 4-7 key points",
    "key_concepts": "the 5-10 most important concepts, each with a 1-2 sentence explanation",
    "flashcards": "8-12 flashcards (question on the front, short answer on the back)",
    "mcq": "6 multiple-choice questions with exactly 4 options each, answer_index 0-3, and a one-line explanation",
    "short_answer": "5 short-answer exam questions with model answers of 2-4 sentences",
    "revision_notes": "exam-oriented revision notes in Markdown (headings, bullet points, formulas), one page",
}


def build_resource(conn, topic, kind):
    subtopics = _subtopics(conn, topic)
    chunks = retrieval.topic_material_chunks(conn, topic["user_id"], topic)
    engine = "llm" if llm.available() and chunks else "extractive"
    shash = retrieval.source_hash(chunks, topic["title"], ",".join(subtopics), kind, engine)
    if not chunks:
        return {"generator": "extractive", "grounding": "none", "empty": True,
                "notice": "Upload study material for this topic first; resources are generated from your notes."}, shash
    content = None
    if engine == "llm":
        try:
            content = llm.complete_json(
                "You create study resources for B.Tech students strictly from the provided notes. Do not add facts "
                "that are not in the notes.",
                f"Topic: {topic['title']}\nSubtopics: {', '.join(subtopics) or '-'}\n\nNotes:\n{_numbered(chunks)}\n\n"
                f"Create {RESOURCE_ASK[kind]}.",
                RESOURCE_SCHEMAS[kind], max_tokens=8000,
            )
            if kind == "mcq":
                content["questions"] = [q for q in content.get("questions", [])
                                        if len(q.get("options", [])) == 4 and 0 <= q.get("answer_index", -1) < 4]
        except llm.LLMError:
            engine, content = "extractive", None
    if content is None:
        content = _extractive_resource(kind, topic, subtopics, chunks)
    empty = not any(v for v in content.values() if isinstance(v, (list, str)))
    content.update({"generator": engine, "grounding": "notes", "empty": empty,
                    "sources": _sources(chunks[:6]),
                    "notice": "Your notes don't contain enough material for this yet." if empty else None})
    return content, shash


# ---------------------------------------------------------------- tutor --

INTENT_PROMPTS = {
    "ask": "Answer the student's question.",
    "simplify": "Explain this again in much simpler words, with an analogy.",
    "example": "Give one or two worked examples that illustrate this.",
    "steps": "Explain this step by step.",
    "summary": "Summarise the topic briefly with key points.",
    "exam": "Give an exam-oriented answer: definition, key points, and how to write it in an exam.",
    "questions": "List important exam questions on this topic, with short answer outlines.",
    "compare": "Compare the concepts the student mentions in a table, then summarise the differences.",
    "revise": "Help the student revise: quick recap and 3 self-test questions (answers hidden at the end).",
}

SUPP_MARK = "**Beyond your notes:**"


def tutor_answer(conn, user_id, message, intent, ctx, history):
    topic = ctx.get("topic")
    # Relevance is judged on the question alone (appending the topic title would make any question look relevant);
    # the topic scope still ranks the topic's own notes first.
    query = message
    results, widened = retrieval.retrieve(
        conn, user_id, query, topic=topic,
        unit_id=(ctx.get("unit") or {}).get("id"), subject_id=(ctx.get("subject") or {}).get("id"),
        semester_id=(ctx.get("semester") or {}).get("id"), k=6,
        min_sim={**retrieval.TUTOR_THRESHOLDS, "default": retrieval.TUTOR_MIN_SIMILARITY},
    )
    if widened:
        # answering from another subject's notes needs a clearly stronger match
        results = [r for r in results if r["similarity"] >= retrieval.TUTOR_MIN_SIMILARITY_WIDENED]
    if llm.available():
        try:
            return _llm_tutor(message, intent, ctx, history, results, widened)
        except llm.LLMError:
            pass
    return _extractive_tutor(conn, message, intent, ctx, results, widened)


def _llm_tutor(message, intent, ctx, history, results, widened):
    convo = "\n".join(f"{m['role'].upper()}: {m['content'][:1200]}" for m in history[-6:])
    scope_note = ""
    if widened:
        scope_note = "Note: nothing matched in this subject's notes, so excerpts come from the student's other subjects.\n"
    prompt = (
        f"Academic context - {_context_line(ctx) or 'General (no subject selected)'}\n{scope_note}"
        f"Excerpts from the student's notes:\n{_numbered(results) if results else '(no relevant notes found)'}\n\n"
        f"Recent conversation:\n{convo or '(none)'}\n\nTask: {INTENT_PROMPTS.get(intent, INTENT_PROMPTS['ask'])}\n"
        f"Student: {message}\n\n"
        "Rules: answer from the excerpts first and cite them inline like [S2]. If the excerpts are not enough, you may "
        f"add general knowledge, but put it after a line that starts with {SUPP_MARK} so the student can tell it "
        "apart. If the question is unrelated to their studies or this subject, say so briefly and steer back. "
        "Use Markdown. Keep it focused."
    )
    text = llm.complete("You are ALIP, a context-aware study tutor for B.Tech students.", prompt,
                        max_tokens=4000, effort="low")
    cited = sorted({int(n) for n in re.findall(r"\[S(\d+)\]", text) if 0 < int(n) <= len(results)})
    sources = _sources([results[i - 1] for i in cited]) if cited else []
    if SUPP_MARK.lower() in text.lower():
        grounding = "partial" if cited else "supplementary"
    else:
        grounding = "notes" if cited else ("supplementary" if not results else "notes")
    return {"content": text, "sources": sources, "grounding": grounding, "generator": "llm", "widened": widened}


def _extractive_tutor(conn, message, intent, ctx, results, widened):
    topic = ctx.get("topic")
    scope_name = (topic or {}).get("title") or (ctx.get("unit") or {}).get("title") or \
        (ctx.get("subject") or {}).get("name") or "your materials"
    if not results:
        return {
            "content": (f"I couldn't find anything about this in your uploaded notes for **{scope_name}**. "
                        "Upload notes that cover it (on the topic or unit page) and ask again. "
                        "The offline tutor only answers from your own material; it doesn't make things up."),
            "sources": [], "grounding": "none", "generator": "extractive", "widened": widened,
        }
    if topic and intent in ("simplify", "example", "steps", "summary", "exam", "questions", "revise"):
        level = {"simplify": "simple", "example": "examples", "steps": "standard", "summary": "simple",
                 "exam": "exam", "questions": "exam", "revise": "exam"}[intent]
        subtopics = _subtopics(conn, topic)
        sections, sources = _extractive_lesson(topic, subtopics, results, level)
        wanted = {"example": ["examples", "applications"], "steps": ["steps", "explanation"],
                  "summary": ["summary", "key_points"], "questions": ["exam_questions"],
                  "simplify": ["introduction", "key_points"], "exam": ["introduction", "key_points", "exam_questions"],
                  "revise": ["key_points", "exam_questions"]}[intent]
        picked = [s for s in sections if s["key"] in wanted] or sections[:2]
        parts = []
        for s in picked:
            parts.append(f"**{s['title']}**")
            if s.get("body"):
                parts.append(s["body"])
            for item in s.get("items", []):
                parts.append(f"- {item}")
        if intent == "example" and not any(s["key"] == "examples" for s in picked):
            parts.insert(0, "_Your notes don't include a worked example for this; here is what they say:_")
        return {"content": "\n\n".join(parts), "sources": sources, "grounding": "notes", "generator": "extractive",
                "widened": widened}
    ranked = _rank_sentences(_sentences(results), message)
    top = ranked[0]["rel"] if ranked else 0
    best = [s for s in ranked if s["rel"] > 0.03 and s["rel"] >= 0.4 * top][:4] or ranked[:2]
    best.sort(key=lambda s: (s["doc_id"], ranked.index(s)))
    lead = "From your notes:" if not widened else "Nothing matched in this subject's notes; from your other notes:"
    body = "\n\n".join(f"> {s['text']}" for s in best)
    return {"content": f"{lead}\n\n{body}", "sources": _sources(best), "grounding": "notes",
            "generator": "extractive", "widened": widened}
