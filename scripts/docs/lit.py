"""Shared text used by the decks, the chapter documents, the report and (in condensed form) the paper: objectives, problem statement,
base-paper summary, research gap, the version-1 findings that motivated the redesign, and the literature table. Reference numbers [n]
follow refs.py (index map at the top of that file). Every number is read from facts.py (experiments/results.json and results_v2.json)."""

from . import facts as F

# from 6.OBJECTIVES&PROBLEM STATEMENT.docx, verbatim
OBJECTIVES = [
    "Build a document ingestion module that parses syllabi, lecture notes and question banks and extracts subjects, units and topics.",
    "Store the extracted content as vector embeddings so the material can be searched semantically rather than by keyword.",
    "Implement a RAG question-answering engine that answers strictly from the uploaded material and cites the source.",
    "Apply semantic context compression so retrieval stays accurate without exceeding the model context window.",
    "Generate personalised study roadmaps and revision schedules from topic coverage and performance.",
    "Present curriculum coverage, study velocity and engagement metrics on an interactive dashboard.",
]

PROBLEM_POINTS = [
    "Learning platforms store academic files but never extract the units, topics or learning objectives inside them.",
    "Recommendations are identical for every learner and ignore prior performance and study behaviour.",
    "General purpose chatbots answer from public internet data rather than the student's own prescribed syllabus.",
    "Students have no single view of what has been studied, what remains, and how well each topic is understood.",
]

# The academic workflow the redesigned product is built around (version 2).
WORKFLOW = ["Timetable", "Semester", "Subjects", "Syllabus", "Units", "Topics", "Notes", "Learning", "AI tutor", "Progress", "Revision",
            "Daily plan"]
WORKFLOW_TEXT = " -> ".join(WORKFLOW)

NEED = ("a platform organised around the student's own semester - timetable, subjects, syllabus units and topics - that teaches each topic from the "
        "student's own notes with the source shown, tracks progress honestly, schedules revision and says what to study each day.")

PROBLEM_STATEMENT = ("Given a student's timetable, syllabi and own study notes, build the semester's academic structure (subjects, units, topics and "
                     "subtopics) with a review step the student controls; attach every note to the subject, unit or topic it belongs to; teach each topic "
                     "from those notes at the level the student asks for and answer doubts in the context of the current topic, citing the source and "
                     "refusing when the notes do not cover the question; track topic-level progress without claiming mastery that was not shown; and turn "
                     "exams, progress and revision due dates into a realistic daily study plan that explains each choice - through a web application that "
                     "runs on an ordinary laptop with no GPU and no paid service, with every part measured and its limits stated.")

# ---------------------------------------------------------------------------------------------------------------- version 1 -> 2
# What the first version (a document-upload chatbot) measured about itself; these findings motivated the redesign.
V1_FINDINGS = [
    f"Topics were TF-IDF keywords of each file (at most 12, some generic such as \"using\" or \"normal\"); there was no subject -> unit -> topic structure.",
    f"Only Arabic-numeral headings were found: \"UNIT-I\", \"Unit I:\", \"Module 1:\" and \"1. Title\" gave 0 of 5 units each; DOCX tables and scanned PDFs gave no text.",
    f"The retriever had no relevance threshold: {F.ABS['off_topic_answered_by_shipped']} of {F.ABS['n_off_topic']} off-topic questions still received an extracted answer.",
    f"Progress was quiz accuracy per keyword only; only {F.AUDIT['summary']['acceptable']} of {F.AUDIT['summary']['n']} manually reviewed cloze questions were acceptable.",
    "There was no semester, timetable, exam date, revision schedule, study plan or coverage measure; the product answered questions but did not organise learning.",
]

# Objective status, version 1 vs version 2 (REPORT_FACTS.md section 1).
OBJECTIVE_STATUS = [
    ("O1", "Partly", "Met (syllabi, timetables, notes; question banks as ordinary notes)"),
    ("O2", "Not met", "Not met (scope-aware TF-IDF, no learned embeddings)"),
    ("O3", "Met (extractive), weak abstention", "Met (offline), abstention improved; LLM mode not measured"),
    ("O4", "Partly", "Partly (extractive selection, scope narrows context)"),
    ("O5", "Partly", "Met (daily planner with reasons, spaced revision)"),
    ("O6", "Partly", "Met (coverage, minutes per day, doubts, revisions, history)"),
]

# ---------------------------------------------------------------------------------------------------------------- base paper
BASE_PAPER_SUMMARY = [
    "SAC-RAG [1] (IEEE Access 2026) joins question-type-adaptive retrieval and context compression in one RAG framework; an LLM classifier labels each query Fact, "
    "Definition or Reasoning (92.0% agreement with manual labels on 300 questions).",
    "Retrieval depends on the type: Fact uses BM25 plus dense vectors with a BGE cross-encoder rerank (top 10); Definition uses dense vectors only (top 8); "
    "Reasoning decomposes the question into sub-questions, retrieves in parallel, merges and reranks.",
    "A unified LLM compression step extracts evidence snippets from the retrieved passages before the answer is generated.",
    "Evaluation: HotpotQA, 2WikiMultiHopQA and MuSiQue, 1,000 questions each, gpt-5-mini at temperature 0, four settings (Naive, Compress, Adaptive, SAC-RAG), "
    "measured by Exact Match, F1, Recall@10 and tokens.",
    "Headline results: adaptive retrieval raises HotpotQA EM from 0.560 to 0.611 and Recall@10 from 0.787 to 0.880; compression cuts tokens by 38-58% for a 1-2 point EM drop; "
    "reasoning-question EM rises from 0.455 to 0.577 after compression on HotpotQA.",
    "Cost: about 27.8 s per instance against 9.6 s for naive RAG on HotpotQA, because of the extra LLM calls for classification, decomposition and compression.",
    "What the base paper does not cover: a student's own documents, an academic structure, tutoring, progress or revision; it evaluates open-domain multi-hop QA only.",
]

# How ALIP relates to the base paper (one sentence used in several places).
BASE_PAPER_RELATION = ("ALIP keeps the idea of [1] that retrieval should adapt to the question's context, but adapts by academic scope - the topic, "
                       "unit or subject the student is studying - instead of by question type, and reduces context extractively instead of with an LLM.")

# ---------------------------------------------------------------------------------------------------------------- gap
GAP_BATCH = ("Existing work applies RAG to general question answering and context compression. None of the surveyed systems combines document ingestion, "
             "syllabus-grounded tutoring and progress analytics for a student's own curriculum.")

GAP = (GAP_BATCH + " Version 2 of this project addresses that gap with a working platform: the timetable and syllabus are parsed into a semester, "
       f"subjects, units and topics ({F.SYL['unit_titles_correct']} of {F.SYL['units_gold']} units and an item F1 of {F.SYL['items_micro']['f1']:.3f} on eight "
       f"hand-labelled syllabi; {F.TT['correct']} of {F.TT['gold_entries']} slots on six generated timetables); notes are attached to the topic they belong to; "
       "lessons and tutor answers are retrieved within the current subject and topic and cite the source; progress has five honest states; revision follows "
       "a configurable spaced schedule; and a daily plan explains each task. It still retrieves with TF-IDF rather than learned embeddings, compresses only "
       f"extractively, refuses only {F.TUTOR['off_topic_refused']} of {F.TUTOR['off_topic_questions']} off-topic questions, and was measured on the team's "
       "own fixtures and a public-domain-style notes corpus rather than with students.")

# ---------------------------------------------------------------------------------------------------------------- literature table
# (Work, Approach, Data, Reported result, Limitation). Only facts read in the PDFs or verified on the web (see refs.py).
LIT_TABLE = [
    ["Zhang et al. 2026 [1] (base paper)", "Question-type classifier; type-specific retrieval (BM25 + dense + rerank, dense only, sub-question decomposition); unified LLM context compression",
     "HotpotQA, 2WikiMultiHopQA, MuSiQue; 1,000 questions each; gpt-5-mini",
     "EM 0.560 -> 0.611 and Recall@10 0.787 -> 0.880 (HotpotQA, adaptive vs naive); tokens down 38-58% for a 1-2 point EM drop",
     "Open-domain multi-hop QA only; 27.8 s vs 9.6 s per instance; no student documents, structure or analytics"],
    ["Li et al. 2024 [2] (TutorLLM)", "Knowledge tracing (MLFBK, BERT-based) predicts the learner state; RAG over a knowledge base scraped from online course material; LLM writes recommendations",
     "Online linear-algebra course; two-week crossover study with 30 undergraduates",
     "10% higher user satisfaction (SUS) and 5% higher quiz scores than a general LLM alone",
     "Knowledge base comes from course websites, not the student's own files; small sample; short study"],
    ["Vatankhah Barenji et al. 2026 [3]", "Agentic LLM assessment over a RAG store of rubric criteria, exemplar essays and instructor feedback",
     "701 student essays; human assessors agree at Cohen's kappa 0.63",
     "94-99% agreement with human evaluators; rubric-aligned formative feedback at scale",
     "Grades essays, does not tutor from a student's notes; pedagogical limits on originality and dialogue noted by the authors"],
    ["Kaczmarek et al. 2025 [19]", "RAG pipeline with query rephraser, improved retrieval and reranker for medical explanations, combined with spaced repetition",
     "Questions of the Polish State Specialization Examination; medical annotators and specialists check output",
     "Relevant documents among the top 10 rose from 4.59 to 6.83 on average",
     "Single exam domain; spaced repetition applied to a fixed exam, not to a student's own documents"],
    ["Gokhman et al. 2025 [20] (VL-RAG)", "Vision-language RAG retrieves tailored answers and images for text and image questions; web teaching platform",
     "Course content for machine learning, neural networks and deep learning",
     "Abstract reports no numeric result", "No quantitative evaluation in the abstract; instructor-prepared content, not student uploads"],
    ["Eleuterio et al. 2025 [21]", "Web scraper builds a knowledge base from a national financial-education portal; RAG chatbot behind an API for LMS and mobile embedding",
     "Public financial-education portal content", "Abstract states grounding reduces hallucination; no numeric result read",
     "Fixed public source; no personalisation or progress tracking"],
    ["Jeong et al. 2024 [11] (Adaptive-RAG)", "Routes each question to no retrieval, single-step or multi-step retrieval by predicted complexity",
     "Not read directly (described in [1])", "Results not quoted here", "No context compression (as noted in [1])"],
    ["Jiang et al. 2023 [10] (LLMLingua)", "Small language model drops low-information tokens to compress the prompt", "Not read directly (described in [1])",
     "Results not quoted here", "Works on top of a fixed retrieval strategy (as noted in [1])"],
    ["Corbett & Anderson 1994 [17]; Piech et al. 2015 [37]", "Knowledge tracing: Bayesian (BKT) and recurrent-network (DKT) models of skill mastery from answer sequences",
     "Tutor interaction logs", "Not quoted here", "Need many logged attempts per skill; a single student's semester gives too few"],
    ["Pimsleur 1967 [32]; Leitner 1972 [33]; Wozniak 1990 [34]", "Spaced repetition: growing review intervals; card boxes; the SM-2 ease-factor schedule",
     "Language learning; flashcard practice", "Not quoted here (see the review [35])", "Schedule flashcards, not syllabus topics; no link to exams or notes"],
    ["Batch item 5 [22] (ZDM Mathematics Education, 2026)", "Student-built educational resources for the Lean theorem prover with ChatGPT and RAG",
     "Resources made by five university students (from the abstract excerpt found)", "Details not verified", "Authors, pages and results could not be confirmed"],
]

# Theme grouping used by chapter 2 and the paper: reference numbers per theme
THEMES = {
    "retrieval-augmented generation": [4, 27, 30, 24, 23, 14],
    "retrieval methods": [5, 6, 7, 8, 9],
    "context compression and adaptive retrieval": [1, 10, 11, 12, 15, 25, 26],
    "RAG in education and tutoring": [2, 3, 19, 20, 21, 22, 36],
    "learning analytics and knowledge tracing": [2, 17, 37],
    "spaced repetition and revision scheduling": [31, 32, 33, 34, 35, 19],
    "document understanding and OCR": [38],
    "benchmarks and tools": [13, 28, 29, 16, 18],
}

# Batch-survey items whose details stay unverified (the batch file gives title, year and venue only)
SURVEY_UNVERIFIED = [
    "Student-designed educational resources for Lean: exploring ChatGPT and Retrieval-Augmented Generation (ZDM - Mathematics Education, 2026): "
    "Springer lists a 2026 article of this title but two listings disagree on the authors; no authors, pages or results are quoted.",
]
