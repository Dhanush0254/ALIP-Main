"""Novelty, contributions, scope, limitations, walkthroughs, decisions, conclusion (Chapter 9) and future scope (Chapter 10). Version 2."""

import os
import re

from . import facts as F
from .blocks import B, CODE, FIG, H1, H2, H3, N, P, TAB
from .ch8 import OBJECTIVES, objective_rows

SHIPPED = F.SHIPPED
PROJECT = os.path.dirname(F.DOCS)  # 8.ProjectCode (F.CODE now holds the v2 code statistics)


def src(rel, start=None, end=None):
    """Lines start..end (1-based, inclusive) of a source file of 8.ProjectCode, for code listings."""
    lines = open(os.path.join(PROJECT, rel), encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    return "\n".join(lines[(start or 1) - 1:end or len(lines)]).rstrip("\n")


def fn_src(rel, name, max_lines=40):
    """Source of a top-level function `name` in a file (up to the next top-level definition), trimmed to max_lines."""
    lines = open(os.path.join(PROJECT, rel), encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    start = next(i for i, l in enumerate(lines) if re.match(rf"(async )?def {name}\(", l))
    end = start + 1
    while end < len(lines) and not re.match(r"(def |async def |class |@|[A-Z_]+ = |# )", lines[end]):
        end += 1
    body = lines[start:end]
    while body and not body[-1].strip():
        body.pop()
    if len(body) > max_lines:
        body = body[:max_lines] + ["    # ... (listing shortened)"]
    return "\n".join(body)


def r3(x):
    return f"{x:.3f}"


S, TT, TU, L, PL = F.SYL, F.TT, F.TUTOR, F.LESSON, F.PLAN
SUB, SEM, TOP = F.SRET["subject"], F.SRET["semester"], F.SRET["topic"]
V1 = F.RET[SHIPPED]


# ------------------------------------------------------------------ document 9
def novelty_blocks():
    return [
        H2("2.1 What the base paper does"),
        P("SAC-RAG [1] improves retrieval-augmented question answering in three steps: a language model classifies each question as fact, definition or reasoning (92.0 % accuracy on 300 labelled questions); each type gets its own "
          "retrieval strategy (BM25 plus dense retrieval with re-ranking for facts, dense retrieval for definitions, decomposition into sub-questions for reasoning); and a language model compresses the retrieved context before "
          "the answer is written. On HotpotQA it raises exact match from 0.560 to 0.611 and cuts tokens by 38-58 %, at the price of extra model calls (about 27.8 s per question)."),
        H2("2.2 What is standard in ALIP"),
        B("TF-IDF retrieval with cosine similarity [7] and the idea of retrieval-augmented answering [4].",
          "Extractive selection of the sentences closest to a question, kept from version 1.",
          "Spaced revision with growing intervals, a long-known technique also used in the batch survey [19].",
          "FastAPI, React and SQLite as the application stack."),
        H2("2.3 What is new"),
        TAB("Novelty of ALIP v2 against the base paper and version 1", ["Aspect", "SAC-RAG [1]", "ALIP v1", "ALIP v2 (this work)"],
            [["What retrieval adapts to", "Question type", "Nothing (all of a user's notes)", "Academic scope: topic, unit, subject, semester, with honest widening"],
             ["Where the structure comes from", "-", "TF-IDF keywords of a document", "The student's own syllabus and timetable, parsed and confirmed on a review screen"],
             ["Knowing when not to answer", "Not addressed", "No threshold (3/12 off-topic refused)", f"Scope-dependent thresholds ({TU['off_topic_refused']}/12 refused, no in-scope loss)"],
             ["Honesty of generated text", "-", "Answers from notes, no label", f"Every section labelled notes / syllabus / supplementary; offline lessons {F.pct(L['grounding_fidelity'])} verbatim from the notes"],
             ["Learning loop", "-", "Quiz -> roadmap of keywords", "Topic states, learning signals, spaced revision, daily plan with reasons"],
             ["Cost", "Extra LLM calls per question", "Offline", "Offline by default; LLM optional; generated content cached by source hash"]],
            widths=[1.3, 1.5, 1.6, 2.3], align=["l", "l", "l", "l"], size=8.5),
        P("The central idea that is new is to treat the student's academic structure as the context of every AI operation. A question asked on a topic page is answered from that topic's notes first; a lesson is built from the notes "
          "attached to the topic and the syllabus subtopics; a plan is built from topic states, exam dates and the student's own available minutes. The base paper adapts retrieval to the form of a question; ALIP adapts it to where "
          "the student is in the syllabus."),
    ]


def contribution_blocks():
    return [N(
        f"**A semester-aware learning workflow** - timetable, semester, subjects, syllabus, units, topics, notes, learning, tutor, progress, revision and daily plan - implemented end to end with {F.API_ENDPOINTS} API endpoints, "
        f"{F.CODE['tables']} database tables and {len(F.SCREENS)} measured screens.",
        f"**Parsers for real academic documents with a review step**: a syllabus parser for UNIT/Module/Chapter layouts ({S['units_gold']}/{S['units_gold']} units, item F1 {r3(S['items_micro']['f1'])} on eight labelled syllabi) "
        f"and a timetable parser for DOCX, PDF, text and images ({TT['correct']}/{TT['gold_entries']} slots), both producing editable drafts.",
        f"**Scope-aware retrieval and a tutor that refuses**: topic/unit/subject boosts and relevance thresholds raise Hit@4 from {r3(V1['hit']['4'])} (v1) to {r3(SUB['hit4'])} on the subject page and off-topic refusals from 3/12 to {TU['off_topic_refused']}/12.",
        f"**Grounded, labelled, cached learning content**: lessons at six levels and six practice resources, {F.pct(L['grounding_fidelity'])} of offline lesson sentences verbatim from the notes, regenerated only when the notes change.",
        f"**Transparent personalisation**: five topic states that never declare mastery automatically, a configurable spaced-revision ladder and a planner whose every task states its reason, verified on {PL['checks']['plans']} random learning states.",
        f"**A reproducible evaluation** of every stage ({F.TESTS['tests']} automated tests, `run_experiments_v2.py`, screenshots script), including the gaps that remain.")]


def scope_blocks():
    return [
        H2("1.1 In scope"),
        B("One student's academic life over one or more semesters: semester dates, exams, timetable, subjects, syllabus structure, notes, learning, progress, revision and daily planning.",
          "Documents: PDF (text layer and scanned pages via OCR), DOCX including tables, TXT/MD, PNG/JPG/WEBP photos of notes or timetables, up to 20 MB each.",
          "Offline operation on a CPU-only PC; an optional language model (Claude) for richer lessons, tutor answers and parsing.",
          "Web interface for desktop, tablet and phone, light and dark themes.",
          "Data isolation between student accounts; local or single-server deployment."),
        H2("1.2 Out of scope"),
        B("Teacher, administrator or institution roles; class-wide analytics; integration with a college ERP or LMS.",
          "Automatic grading of exams, proctoring, or certification.",
          "Video or audio lectures; handwriting recognition beyond what OCR provides.",
          "A learned student model (knowledge tracing); recommendations are rule-based.",
          "Mobile apps; offline use of the web app without the server."),
    ]


def assumption_blocks():
    return [B(
        "Students upload their own syllabus and notes; ALIP does not supply course content.",
        "A syllabus is organised in units (or modules/chapters) with topics written as lists; other layouts fall back to one unit for manual editing.",
        "Timetables are tables or table-like text with days and times; every extraction is confirmed by the student.",
        "The student's local date is sent by the browser, so plans follow the student's calendar.",
        "Students set their status honestly; the system can suggest revision but does not override a manual choice.",
        "A single server process serves one class or one student (index cache and login throttle are per process).")]


def limitation_blocks():
    t = TU
    return [N(
        f"**Semantic retrieval is not implemented.** Retrieval is TF-IDF; definition questions are weak (Hit@1 {SUB['by_type']['definition']['hit1']:.3f} on the subject page).",
        f"**Off-topic questions sharing a word with the notes are still answered** ({12 - t['off_topic_refused']} of 12 on the subject page), and the thresholds were tuned on the test questions.",
        "**Parsers were measured on the team's own fixtures**; real college files may be messier.",
        "**The offline tutor and lessons quote and arrange the notes; they do not explain** or compare in their own words. That needs the language-model mode, which was not measured.",
        f"**Short-answer questions are often missing offline** ({L['resources']['short_answer']['topics_with_none']} of 36 topics).",
        "**Topic boost does not improve rank one**; only recall at ten improves.",
        "**Rule-based personalisation**: no knowledge-tracing model; no evidence of learning gains.",
        "**Single-process state**: index cache and login throttle are in memory; a multi-process deployment needs a shared store.",
        "**Security is suited to a college server**: HTTPS and a Secure cookie must be configured; no CSRF tokens (SameSite=Lax mitigates).",
        "**Question banks** are uploaded as ordinary notes; questions are not extracted as questions.")]


def not_measured_blocks():
    return [B("The language-model mode (lessons, tutor answers, parser and OCR fallback): no API key was available.",
              "Accuracy on real college timetables, university syllabi and handwritten notes.",
              "Teaching quality of lessons as judged by students or teachers, and learning gains from the planner and revision.",
              "Behaviour with many simultaneous users or several server processes.",
              "Accessibility (screen readers, keyboard-only use) beyond labelled controls.")]


# ------------------------------------------------------------------ document 12
def walkthrough_blocks():
    return [
        H2("3.1 Scoped retrieval: `retrieve`"),
        P("Candidates are the ready material chunks of the current subject. Each chunk's cosine similarity is multiplied by (1 + boost), where the boost depends on how much academic context it shares with the question "
          "(topic 0.6, subtopic 0.5, unit 0.25, subject 0.08). If nothing in the subject passes the threshold, the other subjects of the semester are searched and the result is flagged as widened so the interface can say so."),
        CODE(fn_src("backend/services/retrieval.py", "retrieve", 30), 8.5),
        H2("3.2 The tutor's relevance decision"),
        P("The question alone (not the topic title) is compared with the notes, with a lower threshold for the current topic's own notes and a higher one when the search widens. The offline engine then quotes the best sentences "
          "or says plainly that the notes do not cover the question."),
        CODE(fn_src("backend/services/learning.py", "tutor_answer", 30), 8.5),
        H2("3.3 Syllabus unit body to topics"),
        P("A unit's text is split into segments outside brackets. \"Heading: a, b, c\" becomes a topic with subtopics; a plain comma list becomes separate topics; duplicates are removed."),
        CODE(fn_src("backend/services/syllabus_parser.py", "parse_unit_body", 40), 8.5),
        H2("3.4 Timetable grid to class slots"),
        P("Days may run down the first column or along the header (the grid is transposed). Time ranges and period numbers are read from the header rows; identical neighbouring cells are merged into one slot (a lab spanning periods); "
          "breaks, labs and free periods are classified."),
        CODE(fn_src("backend/services/timetable_parser.py", "grid_to_entries", 45), 8),
        H2("3.5 Spaced revision"),
        P("Each self-review moves the topic along the configurable ladder and records the reason shown to the student."),
        CODE(fn_src("backend/services/planner.py", "review", 45), 8),
        H2("3.6 Caching generated content"),
        P("Before anything is generated, the source chunks are hashed together with the topic, subtopics, level and engine. If the stored resource has the same hash it is returned; otherwise it is rebuilt and stored. "
          "This keeps language-model calls (when enabled) to one per change of the notes."),
        CODE(fn_src("backend/routers/learning.py", "_cached_lazy", 30), 8.5),
    ]


def decision_blocks():
    return [
        P("The table lists the main implementation decisions, the alternatives considered, the reason and what the measurements showed."),
        TAB("Implementation decisions", ["Decision", "Alternative", "Reason", "What the measurements showed"],
            [["Keep TF-IDF, add academic scope", "Dense embeddings", "Offline, no model download, explainable; scope uses information the student already gave", f"Subject scope Hit@4 {r3(SUB['hit4'])} vs {r3(SEM['hit4'])} without context; definitions still weak"],
             ["Parsers produce drafts, never save directly", "Fully automatic import", "Documents vary; a wrong timetable or outline would mislead every later step", f"Near-perfect on fixtures ({TT['correct']}/{TT['gold_entries']}, F1 {r3(S['items_micro']['f1'])}), yet the review screen remains the safeguard"],
             ["Offline engine by default, LLM optional", "LLM only", "Zero cost, works without network, no invented facts", f"{F.pct(L['grounding_fidelity'])} of lesson sentences verbatim; explanations are quotes, not prose"],
             ["Scope-dependent relevance thresholds", "One global threshold", "A single strict threshold refused genuine follow-up questions on topic pages", f"Off-topic refused {TU['off_topic_refused']}/12, in-scope answered {TU['in_scope_questions'] - TU['in_scope_refused']}/{TU['in_scope_questions']}"],
             ["Sentence- and line-aware chunks with whole-sentence overlap", "Fixed word windows (v1)", "Headings were glued onto sentences and fragments appeared in lessons", f"Grounding rose to {F.pct(L['grounding_fidelity'])}; v2 no-context Hit@4 {r3(SEM['hit4'])}"],
             ["Rule-based planner with stored reasons", "Learned recommender", "No training data; students must see why", f"All {PL['checks']['plans']} random states satisfied the rules; plan in {PL['generate_ms']['median']} ms"],
             ["Opening a topic never marks it understood", "Time-based mastery", "Avoid false mastery (change request)", "Tested: three opens and an hour of claimed study leave the topic in learning"],
             ["Background processing with status and job log", "Process during the upload request", "Uploads return at once; scans may take seconds", f"Text note processed in {F.INGEST['upload_and_process_ms']['median']} ms; OCR about 2.7 s"],
             ["SQLite with versioned migrations", "Server database", "Zero set-up; the v1 database is upgraded in place", "Migration tested; endpoints answer in 5-20 ms"],
             ["404 for other users' resources", "403", "Does not reveal that a resource exists", "21 cross-user requests all 404"]],
            widths=[1.5, 1.0, 2.0, 2.1], align=["l", "l", "l", "l"], size=8),
    ]


# ------------------------------------------------------------------ document 15 / chapters 9 and 10
def conclusion_blocks():
    t = TU
    return [
        H2("9.1 Summary"),
        P("The Adaptive Learning Intelligence Platform began as a document-upload chatbot: upload notes, ask questions, take a cloze quiz and see a roadmap of weak keywords. Its own evaluation showed that this did not match the "
          "project's aim of a personalised, semester-aware learning platform. The redesign rebuilt the product around the student's academic journey - timetable, semester, subjects, syllabus, units, topics, notes, learning, an AI tutor, "
          "progress, revision and a daily plan - while keeping and improving the retrieval and extraction core. The result runs offline on a CPU-only PC, with an optional language model, as a FastAPI service and a React interface."),
        H2("9.2 Objectives achieved"),
        P("Of the six objectives, three moved from partly met to met (ingestion and structure, roadmaps and revision schedules, the dashboard), one improved (grounded answering with refusals), one stayed partly met (compression) "
          "and one is still not met (semantic embeddings)."),
        TAB("Objectives: version 1 and version 2", ["No.", "Objective", "v1", "v2", "Basis (v2)"], objective_rows(),
            widths=[0.35, 1.9, 0.85, 0.95, 2.65], align=["c", "l", "c", "c", "l"], size=8),
        H2("9.3 Key findings"),
        N(f"**Structure is recoverable from real-looking documents.** The syllabus parser produced the expected outline for all eight labelled syllabi ({S['units_gold']}/{S['units_gold']} units, item F1 {r3(S['items_micro']['f1'])}) where the version-1 rules "
          f"found {S['v1_unit_headings_recognised']} of {S['units_gold']} units, and the timetable parser read {TT['correct']} of {TT['gold_entries']} slots in five formats including an image. These are the team's own fixtures, so they are an upper bound.",
          f"**Academic context helps retrieval.** Asking from the subject page raised Hit@1 from {r3(SEM['hit1'])} to {r3(SUB['hit1'])} and Hit@4 from {r3(SEM['hit4'])} to {r3(SUB['hit4'])}; against version 1 (Hit@4 {r3(V1['hit']['4'])}) "
          f"the gain is {(SUB['hit4'] - V1['hit']['4']):.3f}. The extra topic boost did not help rank one.",
          f"**Refusing is as important as answering.** Relevance thresholds raised off-topic refusals from 3 to {t['off_topic_refused']} of 12 without losing an in-scope question, but lexical matching still lets coincidences through.",
          f"**Offline content can be honest.** {F.pct(L['grounding_fidelity'])} of offline lesson sentences are verbatim from the notes and every section says where it came from; the price is that the offline tutor quotes rather than explains.",
          f"**Transparent rules are testable.** The planner satisfied its rules in all {PL['checks']['plans']} random states and every task shows its reason; whether it improves learning is not yet known.",
          f"**The software is sound for its purpose**: {F.TESTS['tests']} of {F.TESTS['tests']} tests and {F.SMOKE_TOTAL} of {F.SMOKE_TOTAL} smoke calls pass, main screens answer in 5-20 ms, and every cross-user request is refused."),
        H2("9.4 Practical applications"),
        P("ALIP can serve as a personal study companion for a B.Tech student through a semester: it keeps the timetable, exams, syllabus and notes in one structure, teaches each topic from the student's own material, "
          "tells the student what to study today and why, and brings topics back for revision before they are forgotten. A department could run it on one server for a class, with each student's data isolated. "
          "It is also a teaching case for building AI features that admit what they do not know."),
        H2("9.5 Known limitations"),
        P("Retrieval is lexical and definition questions remain weak; some off-topic questions are still answered and the thresholds were tuned on the test questions; the parsers have not been tried on real college files; "
          "the offline tutor quotes rather than explains and the language-model mode was not measured; personalisation is rule-based with no evidence yet of learning gains; and the deployment is single-process. "
          "None of these is hidden in the product: lessons and answers carry their origin, and every plan task its reason."),
    ]


def future_blocks():
    return [
        H2("10.1 Retrieval and answering"),
        B(f"**Dense or hybrid retrieval.** In version 1 a BM25 plus dense hybrid reached Hit@4 {F.hit('hybrid_bm25_dense', 4):.3f} against {F.hit(SHIPPED, 4):.3f} for TF-IDF; combined with academic scope it targets definition questions and objective 2.",
          "**A relevance check that understands meaning**: an embedding or language-model judgement before answering, to stop lexical coincidences such as \"capital\".",
          "**Measure the language-model mode** on the same questions: answer-key recall, refusals, cost and latency, and the share of text labelled \"beyond your notes\".",
          "**Question-type routing in the style of [1]** within the academic scope: facts, definitions and reasoning questions retrieved differently."),
        H2("10.2 Documents and structure"),
        B("**Collect real timetables and syllabi** from the college and measure the parsers on them; add layouts that fail.",
          "**Question banks**: extract questions with their marks and units, link them to topics and use them for exam-oriented practice.",
          "**Handwritten notes**: a stronger OCR model, with a confidence shown per page."),
        H2("10.3 Learning and personalisation"),
        B("**Knowledge tracing** [2], [17] to estimate mastery per topic from practice and revision results instead of fixed rules.",
          "**Better offline short-answer and comparison questions**, and spaced practice of flashcards inside a topic.",
          "**Calendar integration**: place study tasks in free periods of the timetable and before exams.",
          "**A pilot with a class**: measure whether students who follow the plan and revision schedule do better, with consent and ethics approval."),
        H2("10.4 Scalability and deployment"),
        B("**Shared state** (index cache, login throttle) in a store such as Redis for several server processes; a server database for many users.",
          "**HTTPS, CSRF tokens and backups** before wider use; a teacher role with class-level, privacy-preserving analytics."),
    ]


def chapter9_blocks():
    return [H1("CHAPTER 9: CONCLUSION")] + conclusion_blocks()


def chapter10_blocks():
    return [H1("CHAPTER 10: FUTURE SCOPE")] + future_blocks()
