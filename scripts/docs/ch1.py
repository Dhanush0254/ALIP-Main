"""Chapter 1: Introduction."""

from . import facts as F
from . import lit as L
from .blocks import B, FIG, H1, H2, N, P, TAB

OBJECTIVES = L.OBJECTIVES
PROBLEM_POINTS = L.PROBLEM_POINTS
NEED = L.NEED


def _r(x, d=3):
    return f"{x:.{d}f}"


def blocks():
    sh = F.SHIPPED
    sr = F.SRET
    tu = F.TUTOR
    le = F.LESSON
    pc = F.PLAN["checks"]
    syl = F.SYL
    tt = F.TT
    tutor_ms = F.LAT2["POST /api/tutor/ask (topic)"]["median"]
    dash_ms = F.LAT2["GET /api/dashboard"]["median"]
    return [
        H1("CHAPTER 1: INTRODUCTION"),
        P("This chapter introduces the domain and the motivation of the project, explains why a first working version was rebuilt into the present "
          "semester-aware platform, states the problem and the objectives, and sets out the scope, the contributions and the limitations that govern "
          "every result reported later. It closes with a map of the report."),

        H2("1.1 Domain and Background"),
        P("The project belongs to learning analytics and AI-assisted tutoring. A B.Tech student handles, in every semester, a class timetable, a syllabus "
          "for each of six to eight subjects, lecture notes, handouts and scanned pages, and a calendar of mid-term and end examinations. Conventional "
          "e-learning portals store these files but do not look inside them: the units, topics and learning objectives stay locked in the documents, the "
          "timetable stays a picture on the notice board, and nothing tells the student which topic to study tonight or which one is due for revision."),
        P("Large Language Models (LLMs) explain concepts well but may state wrong answers with confidence when they are not grounded in a trusted source, and "
          "a general chatbot answers from public data rather than from the syllabus and notes the student is actually examined on. Retrieval-Augmented "
          "Generation (RAG) retrieves the relevant passage first and generates the answer only from it [4]. Retrieval can be lexical, using term statistics "
          "such as TF-IDF [7] or BM25 [6], or dense, using learned embeddings [5], [9]. A second line of work compresses or narrows the retrieved context so "
          "that an answer is not distracted by redundant text [10], [12]."),
        P("The base paper, SAC-RAG by Zhang et al. [1], combines both ideas for open-domain question answering: an LLM classifies each question as factual, "
          "definitional or reasoning, a different retrieval strategy is applied to each type, and an LLM compresses the retrieved passages into evidence "
          "snippets before the answer is generated. On three multi-hop benchmarks the authors report that compression cuts token consumption by 38-58% for one "
          "to two points of exact match. The paper treats neither a student's own documents nor an academic structure, tutoring, progress or revision. "
          + L.BASE_PAPER_RELATION),
        P("Learning science adds two further ideas that the platform uses. Forgetting is fast unless material is revisited [31], and reviews spaced at growing "
          "intervals are more effective than massed study [32], [35]; card-box and ease-factor schedules such as Leitner's [33] and SuperMemo SM-2 [34] turn "
          "this into practice. Intelligent tutoring systems that react to the learner's state approach the effectiveness of human tutoring [36], and "
          "knowledge tracing models the learner's mastery of each skill from logged answers [17], [37]."),

        H2("1.2 Motivation"),
        P("Four observations from the batch problem statement and from the literature on AI in education [2], [3] motivate the work:"),
        B("**Study material is stored but not understood.** Nothing turns the syllabus into units and topics or files a note under the topic it explains.",
          "**Answers are not grounded in the student's syllabus.** An examination candidate needs explanations that come from the prescribed notes and point back "
          "to the file and page used, and an honest \"your notes do not cover this\" when they do not.",
          "**Recommendations ignore the student's situation.** What to study today depends on the next exam, the topics already understood, the ones marked "
          "confusing and the revisions that are due - information the student has but no tool combines.",
          "**No single, honest view of progress.** A student cannot see what has been covered, what remains and what needs revisiting, and tools that call a "
          "topic \"mastered\" because it was opened mislead rather than help."),

        H2("1.3 From a Document Chatbot to a Semester-Aware Platform"),
        P("The project was built in two versions, and the second exists because the first was measured. Version 1 was a document-upload chatbot: the student "
          "uploaded a PDF, DOCX or TXT file, the text was split into 180-word windows and indexed with TF-IDF, questions were answered by extracting key sentences, "
          "fill-in-the-blank quizzes were generated from keywords, and topics were ranked by quiz accuracy. Its own evaluation, on the corpus and questions "
          "described in Chapter 2, exposed the following gaps:"),
        B(*L.V1_FINDINGS),
        P("These findings, together with a change request from the project review that asked for the product to follow the student's academic journey rather "
          "than a list of uploads, led to version 2. The retrieval core and the extraction utilities were kept and improved; everything above them was "
          f"redesigned around one workflow: **{L.WORKFLOW_TEXT}**. Figure 1.1 shows this workflow; Chapter 5 gives the full design."),
        FIG(F.diag("02_high_level_workflow.png"), "High-level workflow of the redesigned platform (version 2)", 6.0),
        P("The rest of this report describes version 2 - the delivered system - and uses version 1 as its measured baseline. Where a version 1 number is "
          "quoted, it is labelled as such."),

        H2("1.4 Problem Statement"),
        P("The batch problem statement lists four weaknesses of current learning platforms:"),
        B(*PROBLEM_POINTS),
        P("Written as a task for software, the problem addressed by this project is:"),
        P("*" + L.PROBLEM_STATEMENT + "*"),
        P("**Research gap.** " + L.GAP_BATCH + " Chapter 2 develops the gap from the literature."),

        H2("1.5 Need for the Proposed System"),
        P("The need can be stated in one sentence: " + NEED + " Four properties follow from it."),
        B("**Structure first.** The semester, its subjects, units and topics must exist before learning can be organised; they must come from the student's own "
          "timetable and syllabus, and the student must be able to correct them, because no parser is perfect on every college's layout.",
          "**Traceable, honest answers.** Every lesson section and tutor answer must say where it came from - the student's notes, the syllabus, or knowledge "
          "beyond the notes - and must refuse rather than guess when the notes are silent.",
          "**Offline and free by default.** The default engines need no network or paid service; an LLM can be switched on with an API key but is never required.",
          f"**Interactive.** Pages must respond instantly on an ordinary laptop: the dashboard is served in a median of {dash_ms:.0f} ms and a tutor answer in "
          f"{tutor_ms:.0f} ms on an account with {F.INGEST['chunks']} indexed passages (Chapter 8)."),

        H2("1.6 Objectives"),
        P("The six objectives are those of the batch document 6.OBJECTIVES&PROBLEM STATEMENT. The table states how each was addressed in version 2 and "
          "whether it was met, next to its status in version 1. \"Partly\" and \"Not met\" are used where the work fell short; Chapter 8 gives the evidence."),
        TAB("Objectives and their status", ["No.", "Objective", "How version 2 addresses it", "v1", "v2"],
            [["O1", OBJECTIVES[0],
              f"Timetables (DOCX, PDF, image, text) and syllabi are parsed into an editable draft: {syl['unit_titles_correct']}/{syl['units_gold']} units and an item "
              f"F1 of {syl['items_micro']['f1']:.3f} on eight hand-labelled syllabi, {tt['correct']}/{tt['gold_entries']} slots on six generated timetables. Notes "
              "in PDF, DOCX (with tables), text and images (OCR) are attached to a subject, unit or topic. Question banks are stored as ordinary notes.",
              "Partly", "Met"],
             ["O2", OBJECTIVES[1],
              "Retrieval remains TF-IDF (sparse lexical vectors), now restricted to the current subject and boosted towards the current topic. No learned "
              "embedding is shipped.", "Not met", "Not met"],
             ["O3", OBJECTIVES[2],
              f"Lessons and tutor answers are built from the topic's notes and list file and page; {le['grounding_fidelity'] * 100:.1f}% of lesson sentences occur "
              f"verbatim in the student's notes. Relevance thresholds refuse {tu['off_topic_refused']} of {tu['off_topic_questions']} off-topic questions "
              f"(version 1: {F.ABS['off_topic_refused_by_shipped']}) while all {tu['in_scope_questions']} in-scope questions are answered. The LLM mode was not measured.",
              "Met (weak abstention)", "Met (offline)"],
             ["O4", OBJECTIVES[3],
              "Context is reduced by scope (topic, unit, subject) and by extractive sentence selection; no LLM compression.", "Partly", "Partly"],
             ["O5", OBJECTIVES[4],
              f"A daily planner ranks topics by confusion, due revision, weak practice, unfinished work and exam proximity, fills the day's available minutes and "
              f"states a reason for every task; spaced revision uses a configurable 1-3-7-14-30 day ladder. All planner rules held on {pc['plans']} random "
              "learning states.", "Partly", "Met"],
             ["O6", OBJECTIVES[5],
              "Dashboard and progress pages show syllabus coverage per semester, subject and unit, five topic states, minutes studied per day, doubts asked, "
              "revisions done, practice accuracy and a learning-history timeline - all computed from stored activity.", "Partly", "Met"]],
            widths=[0.4, 1.6, 3.4, 0.7, 0.7], align=["c", "l", "l", "c", "c"], size=9),
        FIG(F.fig("fig_v1_v2_objectives.png"), "Status of the six batch objectives in version 1 and version 2", 5.4),

        H2("1.7 Scope of the Project"),
        P("**In scope.** (i) Academic setup: semesters, timetable upload with a review screen, manual timetable editing, subjects and examinations; "
          "(ii) syllabus upload or paste with automatic Unit -> Topic -> Subtopic extraction and a full review editor, plus manual editing, reordering and "
          "moving of units and topics; (iii) study materials (PDF, DOCX, TXT, MD, PNG, JPG, WEBP; up to 20 MB each and 10 per upload) attached to a subject, "
          "unit or topic, with background processing, OCR, status tracking, rename, move, replace, reprocess and delete; (iv) a dedicated learning page per topic "
          "with objectives, an estimated time, a structured lesson at six levels, saved explanations, flashcards, multiple-choice and short-answer practice and "
          "revision notes; (v) a context-aware tutor per topic, unit or subject; (vi) topic progress states and learning signals; (vii) spaced revision; (viii) "
          "a daily planner and a dashboard; (ix) authentication, per-user data isolation and security controls; (x) an optional LLM mode; (xi) tests, "
          "measurements and documentation."),
        P("**Out of scope.** Learned embeddings and a vector database, question-type classification, LLM-based compression, a trained knowledge-tracing model, "
          "handwriting recognition beyond what general OCR achieves, teacher, parent or administrator roles, sharing between students, mobile apps, and any "
          "study with real students."),

        H2("1.8 Contributions"),
        N(f"**A semester-aware learning platform** that joins timetable, syllabus, notes, lessons, tutor, progress, revision and planning in one application: a "
          f"React front end, a FastAPI service with {F.API_ENDPOINTS} endpoints and a SQLite schema of {F.CODE['tables']} tables with versioned migrations.",
          "**Structure extraction with a human in the loop.** Timetable and syllabus parsers that handle the common layouts of Indian B.Tech documents (roman "
          "unit numbers, titles on the next line, modules, merged lab periods, legend tables, scans) and always hand a draft to a review screen.",
          "**Scope-aware, honest retrieval for learning.** Notes are retrieved within the current subject with a boost for the current topic; lessons are "
          "assembled from the student's notes and labelled by origin; the tutor cites file and page and refuses when its relevance thresholds are not met.",
          "**Transparent progress, revision and planning.** Five topic states that never claim mastery from page views, a configurable spaced-revision ladder, "
          "and a daily planner whose every task carries the reason it was chosen.",
          f"**A measured evaluation.** Parser accuracy on hand-labelled fixtures, scoped retrieval on {F.CORPUS['questions']} questions over {F.CORPUS['words']:,} "
          f"words of notes, tutor abstention, lesson grounding, planner invariants and latency, with version 1 as a baseline; {F.TESTS['tests']} automated tests "
          f"and a {F.SMOKE_TOTAL}-call end-to-end smoke test."),

        H2("1.9 Limitations and Assumptions"),
        B(f"**Retrieval is lexical.** On the subject page the retriever reaches Hit@1 {_r(sr['subject']['hit1'])} and Hit@4 {_r(sr['subject']['hit4'])}; "
          f"definition questions remain weak (Hit@1 {_r(sr['subject']['by_type']['definition']['hit1'])}). In version 1 a BM25 plus dense hybrid reached "
          f"Hit@4 {F.hit('hybrid_bm25_dense', 4):.3f} but was never shipped.",
          f"**Abstention is only partly solved.** {tu['off_topic_questions'] - tu['off_topic_refused']} of {tu['off_topic_questions']} off-topic questions still "
          "receive an answer through chance word overlap, and the thresholds were tuned on the same questions.",
          "**Parser numbers are an upper bound.** The syllabus fixtures were written by the team and the timetables were generated; real college files are messier.",
          "**Offline lessons rearrange notes; they do not explain.** Their quality depends on the notes, and the LLM mode that would write explanations was not measured.",
          "**No study with students.** Planner and revision rules were verified as rules; whether they improve learning was not measured."),
        P("Assumptions: notes are in English and contain extractable text or legible print; the student confirms the parsed structure before relying on it; "
          "the system runs as one server process for one institution's students on a trusted network or behind HTTPS; and the measurement machine was shared "
          "with other work, so timings are medians of repeated runs."),

        H2("1.10 Organisation of the Report"),
        P("Chapter 2 surveys the base paper and related work. Chapter 3 assesses feasibility and Chapter 4 states the requirements. Chapter 5 gives the design "
          "(architecture, data flow diagrams, UML, database, modules, interface) and Chapter 6 the methodology and implementation (data, algorithms, "
          "formulation, API, security, installation). Chapter 7 reports testing. Chapter 8 presents the output screens, the measured results, the comparison "
          "with version 1 and with the base paper and the failure analysis. Chapters 9 and 10 give the conclusion and the future scope. The references and three "
          "appendices (important code, installation and user guide, additional screens) follow."),
    ]
