"""16.Final_PPT.pptx: 28 slides. Built from E:\\TKR Projects\\abstracts\\Templates\\Final_PPT.pptx (banner, rule, title and footer chrome inherited).

All numbers come from scripts/docs/facts.py (experiments/*.json). References use the fixed numbering [1]-[22] of the report.
"""

import os
import re
import zipfile


from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE

from . import facts as F
from . import pptkit as K

TEMPLATE = r"E:\TKR Projects\abstracts\Templates\Final_PPT.pptx"
FONT = "Calibri"
TOP_BANNER, TOP_RULE, TOP_TITLE, TOP_FOOT = 73152, 979985, 1098857, 6446520

# short IEEE entries for the references slide (numbering fixed for all documents)
REF_SHORT = {
    1: "D. Zhang, H. Yu, J. Huo and M. Su, \"SAC-RAG: Semantic adaptive context compression for retrieval-augmented generation,\" IEEE Access, vol. 14, pp. 117406-117418, 2026, doi: 10.1109/ACCESS.2026.3718025.",
    2: "Z. Li et al., \"TutorLLM: Customizing learning recommendations with knowledge tracing and retrieval-augmented generation,\" arXiv:2502.15709, 2025.",
    3: "R. Vatankhah Barenji, N. Salimi and S. Khoshgoftar, \"An LLM-powered assessment retrieval-augmented generation (RAG) for higher education,\" arXiv:2601.06141, 2026.",
    4: "P. Lewis et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" in Proc. NeurIPS, vol. 33, 2020, pp. 9459-9474.",
    5: "V. Karpukhin et al., \"Dense passage retrieval for open-domain question answering,\" in Proc. EMNLP, 2020, pp. 6769-6781.",
    6: "S. Robertson and H. Zaragoza, \"The probabilistic relevance framework: BM25 and beyond,\" Found. Trends Inf. Retr., vol. 3, no. 4, pp. 333-389, 2009.",
    7: "G. Salton and C. Buckley, \"Term-weighting approaches in automatic text retrieval,\" Inf. Process. Manage., vol. 24, no. 5, pp. 513-523, 1988.",
    8: "S. Deerwester et al., \"Indexing by latent semantic analysis,\" J. Amer. Soc. Inf. Sci., vol. 41, no. 6, pp. 391-407, 1990.",
    9: "S. Xiao et al., \"C-Pack: Packaged resources to advance general Chinese embedding,\" arXiv:2309.07597, 2023 (BGE models).",
    10: "H. Jiang et al., \"LLMLingua: Compressing prompts for accelerated inference of large language models,\" in Proc. EMNLP, 2023, pp. 13358-13376.",
    11: "S. Jeong et al., \"Adaptive-RAG: Learning to adapt retrieval-augmented large language models through question complexity,\" in Proc. NAACL, 2024, pp. 7036-7050.",
    12: "N. F. Liu et al., \"Lost in the middle: How language models use long contexts,\" Trans. Assoc. Comput. Linguistics, vol. 12, pp. 157-173, 2024.",
    13: "Z. Yang et al., \"HotpotQA: A dataset for diverse, explainable multi-hop question answering,\" in Proc. EMNLP, 2018, pp. 2369-2380.",
    14: "A. Asai et al., \"Self-RAG: Learning to retrieve, generate, and critique through self-reflection,\" arXiv:2310.11511, 2023.",
    15: "F. Xu, W. Shi and E. Choi, \"RECOMP: Improving retrieval-augmented LMs with compression and selective augmentation,\" arXiv:2310.04408, 2023.",
    16: "F. Pedregosa et al., \"Scikit-learn: Machine learning in Python,\" J. Mach. Learn. Res., vol. 12, pp. 2825-2830, 2011.",
    17: "A. T. Corbett and J. R. Anderson, \"Knowledge tracing: Modeling the acquisition of procedural knowledge,\" User Model. User-Adapt. Interact., vol. 4, no. 4, pp. 253-278, 1994.",
    18: "Wikipedia contributors, English Wikipedia (articles pinned by revision id), text under CC BY-SA 4.0, 2026.",
}

OBJECTIVES = [
    "Build a document ingestion module that parses syllabi, lecture notes and question banks and extracts subjects, units and topics.",
    "Store the extracted content as vector embeddings so the material can be searched semantically rather than by keyword.",
    "Implement a RAG question-answering engine that answers strictly from the uploaded material and cites the source.",
    "Apply semantic context compression so retrieval stays accurate without exceeding the model context window.",
    "Generate personalised study roadmaps and revision schedules from topic coverage and performance.",
    "Present curriculum coverage, study velocity and engagement metrics on an interactive dashboard.",
]


def chrome(sh):
    return sh.top in (TOP_BANNER, TOP_RULE, TOP_TITLE, TOP_FOOT)


def set_title(slide, text, size=None):
    for sh in slide.shapes:
        if sh.top == TOP_TITLE:
            K.replace_text(sh, text, size)
            return


def wipe(slide):
    K.clear(slide, chrome)


def fbox(slide, x, y, w, h, fill=K.FHEAD, line=None):
    return K.box(slide, x, y, w, h, fill=fill, line=line, radius=0.04)


def ftable(slide, x, y, widths, rows, size=13, row_h=0.45, align=None, first_bold=True):
    return K.table(slide, x, y, widths, rows, font_size=size, row_h=row_h, header_fill=K.FHEAD, header_color=K.FNAVY, zebra=K.FZEBRA,
                   body_color=K.DARK, first_bold=first_bold, font=FONT, align=align, border=K.RGBColor(0xBF, 0xBF, 0xBF))


def ftext(slide, x, y, w, h, paras, size=16, color=K.DARK, **kw):
    return K.text(slide, x, y, w, h, paras, size=size, color=color, font=FONT, **kw)


def ftile(slide, x, y, w, h, value, label, color=K.FBLUE, vsize=26):
    K.box(slide, x, y, w, h, fill=K.FHEAD, line=None, radius=0.05)
    K.box(slide, x, y, 0.08, h, fill=color, line=None, shape=MSO_SHAPE.RECTANGLE)
    K.text(slide, x + 0.2, y + 0.06, w - 0.3, h * 0.55, value, size=vsize, color=K.FNAVY, bold=True, anchor="m", font=FONT)
    K.text(slide, x + 0.2, y + h * 0.58, w - 0.3, h * 0.4, label, size=12, color=K.DARK, font=FONT)


def scan_deck(path):
    """Slide count and any banned template words left in the package (text, notes, XML)."""
    banned = ["Fakeddit", "PHEME", "Snopes", "MCNN", "bank transaction", "social media manipulation", "[STUDENT NAME", "[ROLL NO",
              "Fraud", "FraudShield", "Sindhuja", "Sarwosri"]
    prs = Presentation(path)
    hits = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith(".xml") or n.endswith(".rels"):
                txt = z.read(n).decode("utf-8", "ignore")
                for b in banned:
                    if b in txt:
                        hits.append((n, b))
    return len(prs.slides), hits


def build(out_path):
    prs = Presentation(TEMPLATE)
    S = list(prs.slides)
    assert len(S) == 28, len(S)
    cp = prs.core_properties
    cp.title = f"{F.TITLE} - Final Review"
    cp.author = f"Batch {F.BATCH_NO}, Dept. of CSE"
    cp.comments = ""
    cp.subject = F.PRODUCT
    cp.keywords = "adaptive learning, semester planning, retrieval-augmented learning, learning analytics, spaced revision"
    cp.last_modified_by = ""
    notes = {}
    SR, TU, LE, PL, TT, SY, LAT, CMP = F.SRET, F.TUTOR, F.LESSON, F.PLAN, F.TT, F.SYL, F.LAT2, F.CMP
    chk = PL["checks"]
    h = lambda name, k: F.hit(name, k)  # noqa: E731

    for sl in S:
        for sh in sl.shapes:
            if sh.top == TOP_FOOT and sh.has_text_frame and "Final Review" in sh.text_frame.text:
                K.replace_text(sh, f"Dept. of CSE  |  Batch {F.BATCH_NO}  |  Final Review")

    # ---- 1 title
    s = S[0]
    for sh in s.shapes:
        if sh.name == "Text 1":
            K.replace_text(sh, F.TITLE, 24)
        elif sh.name == "Text 2":
            K.replace_text(sh, f"Final Review  ·  {F.PRODUCT} (ALIP)")
        elif sh.name == "Text 3":
            K.replace_text(sh, f"Team Details : Batch {F.BATCH_NO}")
        elif sh.name == "Text 4":
            K.replace_text(sh, "\n".join(f"{r_}   {n_.upper()}" for n_, r_ in F.STUDENTS))
        elif sh.name == "Text 5":
            K.replace_text(sh, f"Under the Esteemed Guidance of\n{F.GUIDE}\n{F.GUIDE_DESIGNATION}, Department of CSE")
        elif sh.name == "Text 6":
            K.replace_text(sh, f"DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING  ·  {F.COLLEGE_SHORT}  ·  Academic Year {F.YEAR}")
    notes[1] = "Introduce the team and ALIP: a platform that turns a student's timetable, syllabus and notes into a structured semester, teaches each topic from the student's own notes and plans every day."

    # ---- 2 table of contents
    s = S[1]
    set_title(s, "Table of Contents")
    for sh in s.shapes:
        if sh.name == "Text 4":
            K.replace_text(sh, "Abstract\nBase Paper & Literature Survey\nResearch Gap, Problem Statement & Objectives\nProposed System & Architecture\nMethodology, Data & Parameters\nDecision Workflow, Interaction & Database\nImplementation Highlights\nResults: Parsers, Retrieval & Tutor\nParameter Analysis, Performance & Testing\nComparison with the Base Paper\nOutput Screens\nConclusion, Future Scope & References", 17)
    notes[2] = "The agenda follows the report: problem, design, method, measured results, comparison, screens, conclusion."

    # ---- 3 abstract
    s = S[2]
    set_title(s, "Abstract")
    wipe(s)
    ftext(s, 0.55, 1.9, 12.2, 4.9, [
        ("A B.Tech student's semester is scattered across a timetable, syllabi, notes and exam dates; portals store the files without understanding them, chatbots answer from the internet, and nothing tells the student what to study today.", {"bullet": True, "space_after": 9}),
        ("ALIP reads the timetable and syllabi into an editable semester -> subject -> unit -> topic structure, attaches the student's notes (PDF, Word, text, scans via OCR) to each topic, builds lessons and a context-aware tutor from those notes with sources shown, tracks five topic states, schedules spaced revision and plans each day within the student's available time.", {"bullet": True, "space_after": 9}),
        (f"Measured offline: syllabus parser {SY['units_gold']}/{SY['units_gold']} units and item F1 **{SY['items_micro']['f1']:.3f}** on 8 labelled syllabi; timetable parser **{TT['correct']}/{TT['gold_entries']}** slots on 6 generated timetables; subject-scoped retrieval Hit@4 **{SR['subject']['hit4']:.3f}** on 72 questions; {F.pct(LE['grounding_fidelity'])} of lesson sentences copied from the notes; off-topic questions refused {TU['off_topic_refused']}/{TU['off_topic_questions']} (version 1: 3/12).", {"bullet": True, "space_after": 9}),
        (f"{F.TESTS['tests']} automated tests pass. Gaps stated plainly: no semantic embeddings, no LLM compression, LLM mode and real student files not measured.", {"bullet": True}),
    ], size=16)
    notes[3] = "Problem, system, headline numbers with their protocol, then the honest gaps."

    # ---- 4 base paper
    s = S[3]
    set_title(s, "Base Paper")
    wipe(s)
    ftext(s, 0.55, 1.85, 12.2, 0.75, REF_SHORT[1] + " [1]", size=12, color=K.FNAVY)
    rows = [["Aspect", "SAC-RAG [1] (base paper)", "ALIP (this project)"],
            ["Problem", "One retrieval strategy for all questions and redundant chunks fed to the generator (high token cost)", "A student's semester material is unstructured; learning and planning are not grounded in it"],
            ["Method", "LLM classifies the question (fact / definition / reasoning); type-specific retrieval (BM25 + dense + rerank, dense, decomposition); LLM compression; generation", "Parsers build the semester structure; TF-IDF retrieval adapted by academic scope (topic, unit, subject); extractive lessons and tutor; optional Claude; planner and spaced revision"],
            ["Evaluation", "HotpotQA, 2WikiMultiHopQA, MuSiQue, 1,000 questions each; EM, F1, Recall@10, tokens; gpt-5-mini", f"8 syllabi, 6 timetables, 72 questions over {F.INGEST['chunks']} chunks; parser F1, Hit@k, refusals, grounding"],
            ["Headline", "Tokens -38 to -58% for -1 to -2 EM points; HotpotQA Recall@10 0.787 -> 0.880", f"Hit@4 {SR['semester']['hit4']:.3f} -> {SR['subject']['hit4']:.3f} with subject scope; grounding {F.pct(LE['grounding_fidelity'])}"],
            ["Adopted / not adopted", "Adapt retrieval to context; compact grounded context", "Question-type routing, dense retrieval, reranking and LLM compression not implemented"]]
    ftable(s, 0.55, 2.65, [1.7, 5.3, 5.2], rows, size=11.5, row_h=0.72)
    notes[4] = "SAC-RAG adapts retrieval to the question type; ALIP adapts it to where the student is in the syllabus. The LLM stages are not implemented, which the report states."

    # ---- 5 literature survey
    s = S[4]
    set_title(s, "Literature Survey")
    wipe(s)
    rows = [["Author / Year", "Methodology", "Data / Setting", "Key Results", "Limitations"],
            ["Zhang et al. 2026 [1]", "SAC-RAG: question-type-adaptive retrieval + LLM compression", "HotpotQA, 2Wiki, MuSiQue", "-38 to -58% tokens for 1-2 pt EM; question classifier 92.0% accurate", "Extra LLM calls: about 27.8 s vs 9.6 s per question"],
            ["Li et al. 2025 [2] TutorLLM", "Knowledge tracing + RAG + scraper with an LLM for personalised recommendations", "Learner interaction data, user study", "+10% user satisfaction, +5% quiz scores vs general LLMs", "Needs interaction logs; not grounded on a student's own files"],
            ["Vatankhah Barenji et al. 2026 [3]", "Agentic assessment RAG over rubrics, exemplar essays and feedback", "701 student essays", "94-99% agreement with human evaluators", "Grading focus"],
            ["Jeong et al. 2024 [11] Adaptive-RAG", "Routes questions by complexity: no, single or multi-step retrieval", "Open-domain QA", "Better accuracy-cost balance (as cited in [1])", "No context compression [1]"],
            ["Corbett & Anderson 1994 [17]", "Knowledge tracing of procedural skills", "Tutoring systems", "Foundational model of mastery estimation", "Needs many practice observations"]]
    ftable(s, 0.55, 1.85, [2.1, 3.2, 2.0, 2.8, 2.1], rows, size=11, row_h=0.74)
    ftext(s, 0.55, 6.55, 12.2, 0.4, "Row 4 is described as reported in [1]. Four further batch-survey titles (spaced repetition RAG, vision-language teaching platform, financial education RAG, Lean resources) are listed in the report without quoted results.", size=10.5, color=K.FNAVY, italic=True)
    notes[5] = "Representative work. Only facts read from the PDFs we hold are stated."

    # ---- 6 research gap
    s = S[5]
    set_title(s, "Research Gap")
    wipe(s)
    ftext(s, 0.55, 1.95, 12.2, 4.8, [
        ("**Own curriculum:** RAG work targets general question answering; none of the surveyed systems combines document ingestion, syllabus-grounded tutoring and progress analytics for a student's own files [1]-[3].", {"bullet": True, "space_after": 12}),
        ("**Structure:** timetables and syllabi are stored, not turned into a semester -> subject -> unit -> topic structure that notes attach to.", {"bullet": True, "space_after": 12}),
        ("**Planning:** exam dates, confusion and revision are not combined into a daily plan that explains itself.", {"bullet": True, "space_after": 12}),
        ("**Grounding:** chatbots do not show which passage of the student's notes supports an answer or say when the notes do not cover a question.", {"bullet": True, "space_after": 12}),
        (f"**Evidence:** our own version 1 (upload and ask) found 'UNIT-I' headings 0 of 5 times and answered {F.ABS['off_topic_answered_by_shipped']} of {F.ABS['n_off_topic']} off-topic questions: the redesign starts from these measurements.", {"bullet": True}),
    ], size=18)
    notes[6] = "The batch gap is the first bullet; the last bullet is the evidence from our own first version."

    # ---- 7 problem statement
    s = S[6]
    set_title(s, "Problem Statement")
    wipe(s)
    fbox(s, 0.55, 1.95, 12.2, 2.0)
    ftext(s, 0.85, 2.0, 11.6, 1.9, "Learning platforms store academic files but never extract the units, topics or objectives inside them; timetables and exam dates are not connected to the material; chatbots answer from public data rather than the prescribed syllabus; and students have no single view of what is studied, what is confusing, what is due for revision and what to study today.", size=16, anchor="m")
    for i, (t, b_) in enumerate([("Input", "Timetable, syllabi and notes (PDF, DOCX, TXT, images, scans), exam dates, study availability, questions"),
                                 ("Output", "Semester structure, topic lessons and tutor with sources, practice, revision schedule, daily plan, progress"),
                                 ("Need", "A platform that organises the semester from the student's own documents and plans learning from measured progress")]):
        x = 0.55 + i * 4.1
        fbox(s, x, 4.3, 3.9, 2.1, fill=K.FZEBRA)
        ftext(s, x + 0.2, 4.4, 3.5, 0.4, t, size=17, color=K.FNAVY, bold=True)
        ftext(s, x + 0.2, 4.9, 3.5, 1.4, b_, size=14)
    notes[7] = "The statement comes from the batch problem document, extended with the semester context of the change request."

    # ---- 8 objectives
    s = S[7]
    set_title(s, "Objectives")
    wipe(s)
    ftext(s, 0.55, 1.95, 12.2, 4.9, [(f"{i}.  {o}", {"space_after": 12}) for i, o in enumerate(OBJECTIVES, 1)], size=20)
    notes[8] = "The six objectives of the batch proposal. The conclusion states for each whether it was met."

    # ---- 9 proposed system
    s = S[8]
    set_title(s, "Proposed System")
    wipe(s)
    K.flow(s, 0.55, 2.0, 12.2, 1.1, [("Timetable + semester", K.FNAVY), ("Syllabus -> units -> topics", K.FBLUE), ("Notes per topic", K.GREEN), ("Topic learning + tutor", K.ORANGE), ("Revision + daily plan", K.PURPLE)], size=14, gap=0.35, font=FONT)
    ftext(s, 0.55, 3.5, 12.2, 3.3, [
        ("Setup wizard: semester details, timetable upload with a review screen, subjects with codes, faculty and exam dates.", {"bullet": True, "space_after": 10}),
        ("Syllabus import builds units, topics and subtopics for review; notes are uploaded to a subject, unit or topic and processed in the background (OCR for scans).", {"bullet": True, "space_after": 10}),
        ("Each topic has a learning page: objectives, a lesson at six levels, practice (flashcards, quiz, short answers), saved explanations and a tutor that knows the topic.", {"bullet": True, "space_after": 10}),
        ("Topic states, spaced revision and exam dates drive the dashboard's 'what to study today' and the planner, each task with its reason.", {"bullet": True}),
    ], size=17)
    notes[9] = "The workflow of the change request, implemented end to end."

    # ---- 10 architecture
    s = S[9]
    set_title(s, "System Architecture")
    wipe(s)
    K.picture(s, F.diag("01_system_architecture.png"), 0.55, 1.85, 8.3, 5.0)
    ftext(s, 9.1, 2.0, 3.7, 4.7, [
        ("Browser: React 19 app, 17 screens, light and dark", {"bullet": True, "space_after": 8}),
        (f"Service: FastAPI, {F.API_ENDPOINTS} endpoints in 5 routers, signed session cookie, owner checks", {"bullet": True, "space_after": 8}),
        ("Services: parsers, extraction + OCR, scoped retrieval, lessons and tutor, planner", {"bullet": True, "space_after": 8}),
        (f"Storage: SQLite ({F.CODE['tables']} tables) and per-user uploads; Claude optional", {"bullet": True}),
    ], size=15)
    notes[10] = "Interfaces on the left, routers and services in the middle, storage on the right; the Anthropic API is optional."

    # ---- 11 methodology
    s = S[10]
    set_title(s, "Methodology")
    wipe(s)
    K.picture(s, F.diag("02_high_level_workflow.png"), 0.55, 1.85, 7.7, 4.9)
    ftext(s, 8.5, 1.95, 4.3, 4.8, [
        ("Parse, then let the student review: nothing extracted is saved without confirmation.", {"bullet": True, "space_after": 9}),
        ("Retrieve inside the academic scope; boost the current topic; widen only when nothing matches, and say so.", {"bullet": True, "space_after": 9}),
        ("Teach from the notes (extractive offline, Claude optional); label every section's origin.", {"bullet": True, "space_after": 9}),
        ("Plan from transparent rules: confusion, due revision, unfinished topics, exam urgency, available minutes.", {"bullet": True}),
    ], size=15)
    notes[11] = "The workflow and the four design rules behind it."

    # ---- 12 dataset, parameters
    s = S[11]
    set_title(s, "Evaluation Data & Parameters")
    wipe(s)
    ftile(s, 0.55, 1.9, 2.9, 1.1, f"{SY['fixtures']} / {SY['units_gold']}", "labelled syllabi / units", K.FBLUE, 26)
    ftile(s, 0.55, 3.15, 2.9, 1.1, f"{TT['cases']} / {TT['gold_entries']}", "timetables / slots", K.GREEN, 26)
    ftile(s, 0.55, 4.4, 2.9, 1.1, f"{F.CORPUS['questions']} + {F.CORPUS['off_topic_questions']}", "in-scope + off-topic questions", K.ORANGE, 26)
    rows = [["Component", "Setting"], ["Chunks", "~170 words, sentence overlap"], ["Retrieval", "TF-IDF 1-2 gram, cosine"], ["Scope boost", "topic 0.6, unit 0.25"],
            ["Tutor threshold", "0.10 (topic 0.05, other 0.15)"], ["Lesson levels", "6, cached by source hash"], ["Revision", "1, 3, 7, 14, 30 days"], ["Plan", "minutes, max tasks, 2/subject"]]
    ftable(s, 3.7, 1.9, [2.1, 3.3], rows, size=12, row_h=0.46)
    ftext(s, 9.4, 1.95, 3.4, 4.6, [
        ("Notes: 36 Wikipedia articles (CC BY-SA 4.0) [18] as the notes of 36 topics in 6 subjects.", {"bullet": True, "space_after": 7}),
        ("Questions: 24 fact, 24 definition, 24 reasoning [1]; gold evidence copied from the notes.", {"bullet": True, "space_after": 7}),
        ("Syllabus and timetable fixtures written or generated by the team: results are an upper bound.", {"bullet": True, "space_after": 7}),
        ("Nothing is trained; scikit-learn [16].", {"bullet": True}),
    ], size=12)
    ftext(s, 0.55, 5.8, 12.2, 1.0, "Thresholds were chosen on the same 72 + 12 questions they are evaluated on - a stated limitation.", size=12, color=K.FNAVY, italic=True)
    notes[12] = "The platform has no training set; the corpus and fixtures exist to measure it."

    # ---- 13 decision workflow
    s = S[12]
    set_title(s, "Decision Workflow: Daily Plan")
    wipe(s)
    K.picture(s, F.diag("13_flowchart_daily_plan.png"), 0.55, 1.8, 5.6, 5.1)
    ftext(s, 6.4, 2.0, 6.4, 4.8, [
        ("Due revisions first become 'needs revision' with their reason.", {"bullet": True, "space_after": 10}),
        ("Score each topic: confused 3.0, revision due or weak practice 2.5 (+1.5), in progress 2.0, not started 1.0 plus syllabus order; + up to 2-3 for an exam within 45 days; -1.0 if skipped recently.", {"bullet": True, "space_after": 10}),
        ("Add tasks in score order until the day's minutes are used, at most the student's maximum and 2 per subject.", {"bullet": True, "space_after": 10}),
        ("Every task keeps its reasons; re-planning keeps done, skipped, manual and rescheduled tasks.", {"bullet": True}),
    ], size=15)
    notes[13] = f"Checked on 400 random learning states: budget respected {chk['within_budget']}/{chk['plans']}, confused topic first {chk['confused_first']}/{chk['confused_cases']}, exam subject first {chk['exam_subject_first']}/{chk['exam_cases']}."

    # ---- 14 user-system interaction
    s = S[13]
    set_title(s, "User – System Interaction")
    wipe(s)
    K.picture(s, F.diag("09_sequence_topic_learning.png"), 0.55, 1.8, 6.3, 5.1)
    K.picture(s, F.diag("10_use_case_diagram.png"), 7.1, 1.8, 5.7, 5.1)
    notes[14] = "Sequence of learning one topic (open, lesson from cache or built, ask the tutor, mark understood, revision scheduled), and the use cases of the student."

    # ---- 15 database
    s = S[14]
    set_title(s, "Database Design")
    wipe(s)
    K.picture(s, F.diag("11_er_diagram.png"), 0.55, 1.8, 7.0, 4.7)
    rows = [["Group", "Tables"], ["Academic", "semesters, subjects, exams, timetable_entries, units, topics"], ["Materials", "documents, chunks, processing_jobs"],
            ["Learning state", "topic_progress, revision_schedule, learning_sessions, activity_events"], ["Planning", "study_preferences, study_plans, study_tasks"],
            ["AI and notes", "generated_resources, saved_notes, tutor_messages, assessment_attempts"]]
    ftable(s, 7.8, 1.9, [1.6, 3.4], rows, size=11, row_h=0.62)
    ftext(s, 7.8, 5.75, 5.0, 1.0, f"{F.CODE['tables']} tables with foreign keys, CHECK constraints and 29 indexes; migrations via PRAGMA user_version; every row owned by a user.", size=12, color=K.FNAVY, italic=True)
    notes[15] = "users, legacy queries and quiz_results complete the 23 tables. A version-1 database is upgraded in place."

    # ---- 16 implementation highlights
    s = S[15]
    set_title(s, "Implementation Highlights")
    wipe(s)
    for i, (v, l, c) in enumerate([(str(F.API_ENDPOINTS), "REST endpoints (+ /api/docs)", K.FBLUE), (str(F.TESTS["tests"]), "pytest tests, all pass", K.GREEN),
                                   (str(F.CODE["tables"]), "database tables", K.ORANGE), (f"{F.CODE['backend_py_lines']:,}", f"lines of backend Python ({F.CODE['frontend_ts_lines']:,} TS)", K.PURPLE)]):
        ftile(s, 0.55 + i * 3.1, 1.9, 2.9, 1.1, v, l, c, 28)
    ftext(s, 0.55, 3.3, 12.2, 3.5, [
        ("Uploads are checked by extension, file signature and size, stored under random names per user, and processed in the background with a status and a processing log.", {"bullet": True, "space_after": 9}),
        ("Every id in a URL is checked against the signed-in user: another user's semester, topic or file returns 404. Passwords hashed, login throttled, security headers set.", {"bullet": True, "space_after": 9}),
        ("Lessons and resources are cached by a hash of their source notes, so repeated requests make no new AI calls; MCQ answers stay on the server.", {"bullet": True, "space_after": 9}),
        ("Study time counts only while the page is visible and is capped by wall-clock time on the server; opening a topic never marks it understood.", {"bullet": True}),
    ], size=15)
    notes[16] = "Highlights: safe uploads, per-user isolation, caching, and honest progress signals."

    # ---- 17 results: parsers
    s = S[16]
    set_title(s, "Results – Timetable and Syllabus Parsing")
    wipe(s)
    rows = [["Timetable case", "Method", "Slots", "P / R"]] + [[r["case"].replace("_", " "), r["method"], str(r["gold_entries"]), f"{r['precision']:.2f} / {r['recall']:.2f}"] for r in F.TT_ROWS]
    ftable(s, 0.55, 1.85, [3.6, 1.1, 0.8, 1.2], rows, size=11, row_h=0.42, align=["l", "c", "c", "c"])
    K.picture(s, F.fig("fig_v2_syllabus.png"), 7.5, 1.85, 5.3, 3.3)
    ftext(s, 0.55, 5.0, 6.7, 1.9, f"Timetables: {TT['correct']}/{TT['gold_entries']} slots correct; PDF 813 ms and PNG (OCR) 2.7 s, the rest under 25 ms. Syllabi: {SY['units_gold']}/{SY['units_gold']} units and titles, topic+subtopic items F1 {SY['items_micro']['f1']:.3f}, hierarchy F1 {SY['hierarchy_micro']['f1']:.3f}; version 1 recognised {SY['v1_unit_headings_recognised']} of {SY['units_gold']} unit headings.", size=12.5, color=K.FNAVY)
    ftext(s, 7.5, 5.3, 5.3, 1.6, "Fixtures were written or generated by the team, so these are upper bounds; real college files (photos at an angle, merged headers, handwriting) were not measured.", size=12, color=K.DARK, italic=True)
    notes[17] = "The only syllabus error: a course-title line merged into the first topic in the file without unit headings."

    # ---- 18 retrieval by scope and question type (confusion-matrix equivalent)
    s = S[17]
    set_title(s, f"Results – Retrieval by Scope and Question Type ({F.CORPUS['questions']} questions)")
    wipe(s)
    rows = [["Where asked", "Hit@1", "Hit@3", "Hit@4", "Hit@10", "MRR@10"]]
    for key, label in (("semester", "Whole semester (no context)"), ("subject", "Subject page"), ("topic", "Topic page (+ boost)")):
        r = SR[key]
        rows.append([label] + [f"{r[k]:.3f}" for k in ("hit1", "hit3", "hit4", "hit10", "mrr10")])
    rows.append(["Version 1 shipped retriever"] + [f"{h(F.SHIPPED, k):.3f}" for k in (1, 3, 4, 10)] + [f"{F.RET[F.SHIPPED]['mrr10']:.3f}"])
    ftable(s, 0.55, 1.85, [3.2, 1.0, 1.0, 1.0, 1.0, 1.1], rows, size=12.5, row_h=0.46, align=["l", "c", "c", "c", "c", "c"])
    K.picture(s, F.fig("fig_v2_by_type.png"), 0.55, 4.3, 6.6, 2.6)
    bt = SR["subject"]["by_type"]
    ftext(s, 8.9, 1.9, 3.9, 5.0, [
        (f"Subject scope adds +{SR['subject']['hit1'] - SR['semester']['hit1']:.3f} Hit@1 and +{SR['subject']['hit4'] - SR['semester']['hit4']:.3f} Hit@4.", {"bullet": True, "space_after": 7}),
        (f"The topic boost raises Hit@10 to {SR['topic']['hit10']:.3f} but not Hit@1.", {"bullet": True, "space_after": 7}),
        (f"By type (subject page, Hit@1 / Hit@4): fact {bt['fact']['hit1']:.3f} / {bt['fact']['hit4']:.3f}, definition {bt['definition']['hit1']:.3f} / {bt['definition']['hit4']:.3f}, reasoning {bt['reasoning']['hit1']:.3f} / {bt['reasoning']['hit4']:.3f}.", {"bullet": True, "space_after": 7}),
        ("Definitions stay hardest: many passages mention the term, the defining one is not first.", {"bullet": True}),
    ], size=12.5)
    notes[18] = "The retrieval equivalent of a confusion matrix: where the evidence lands, by scope and question type. 72 questions give wide intervals."

    # ---- 19 parameter analysis
    s = S[18]
    set_title(s, "Parameter Analysis: Tutor Thresholds and Lesson Levels")
    wipe(s)
    K.picture(s, F.fig("fig_v2_abstention.png"), 0.55, 1.8, 6.1, 3.2)
    K.picture(s, F.fig("fig_v2_lesson_sections.png"), 6.9, 1.8, 5.9, 3.2)
    ftext(s, 0.55, 5.1, 6.1, 1.8, f"Threshold 0.10 (0.05 on the topic's own notes, 0.15 when widened): off-topic refused {TU['off_topic_refused']}/{TU['off_topic_questions']} on the subject page and {TU['off_topic_refused_topic_page']}/{TU['off_topic_questions']} on the topic page; all {TU['in_scope_questions']} in-scope questions answered; answer key in the answer {TU['answer_key_in_answer_subject_page']:.3f}. Remaining failures are word coincidences ('capital').", size=11.5, color=K.FNAVY)
    ms_ = LE["mean_sections_by_level"]
    ftext(s, 6.9, 5.1, 5.9, 1.8, f"Sections per lesson: standard {ms_['standard']:.1f}, simple {ms_['simple']:.1f}, beginner {ms_['beginner']:.1f}, detailed {ms_['detailed']:.1f}, exam {ms_['exam']:.1f}, examples {ms_['examples']:.1f}. Lessons {LE['lesson_ms_cold']['median']:.0f} ms to build, {LE['lesson_ms_cached']['median']:.0f} ms from the cache (median).", size=11.5, color=K.FNAVY)
    notes[19] = "Thresholds were tuned on the same questions they are measured on; treat them as starting values."

    # ---- 20 performance & testing
    s = S[19]
    set_title(s, "Performance & Testing")
    wipe(s)
    for i, (v, l, c) in enumerate([(f"{LAT['POST /api/tutor/ask (topic)']['median']:.0f} ms", "tutor answer, median", K.FBLUE),
                                   (f"{LAT['GET /api/dashboard']['median']:.0f} ms", "dashboard, median", K.GREEN),
                                   (f"{F.INGEST['upload_and_process_ms']['median']:.0f} ms", "upload + process one note", K.ORANGE),
                                   (f"{PL['generate_ms']['median']:.1f} ms", "daily plan generation", K.PURPLE)]):
        ftile(s, 0.55 + i * 3.1, 1.9, 2.9, 1.15, v, l, c, 26)
    TF = F.TEST_FILES
    rows = [["Test layer", "What it covers", "Tests"],
            ["Auth and security", "registration rules, throttle, hashing, 401s, cookies, CORS, headers, upload validation, path traversal", str(TF["test_auth_security.py"])],
            ["Academic and materials", "semesters, exams, timetable import, subjects, syllabus, units/topics, uploads, OCR status, retrieval scope", str(TF["test_academic.py"] + TF["test_materials.py"])],
            ["Learning and planning", "topic page, lessons, caching, practice, tutor, revision ladder, planner rules, dashboard, progress", str(TF["test_learning.py"] + TF["test_planning.py"])],
            ["Parsers, isolation, v1 utilities", "parser fixtures, migration, 21 cross-user requests -> 404, kept v1 modules", str(TF["test_parsers.py"] + TF["test_isolation.py"] + TF["test_text_extraction.py"] + TF["test_rag_engine.py"] + TF["test_quiz_generator.py"])]]
    ftable(s, 0.55, 3.3, [2.8, 8.0, 1.4], rows, size=12, row_h=0.55)
    ftext(s, 0.55, 6.15, 12.2, 0.75, f"Total {F.TESTS['tests']} tests, {F.TESTS['failures']} failures; smoke test {F.SMOKE_TOTAL}/{F.SMOKE_TOTAL}; 30 screens with no console errors. Not tested: LLM mode, real files, concurrent users, a user study.", size=11.5, color=K.FNAVY, italic=True)
    notes[20] = "Latencies are medians of 30 in-process calls on a populated account (6 subjects, 36 topics)."

    # ---- 21 comparison with the base paper
    s = S[20]
    set_title(s, "Comparison with the Base Paper (context only – data differ)")
    wipe(s)
    rows = [["Aspect", "SAC-RAG [1]", "ALIP"],
            ["Task and data", "Multi-hop QA: HotpotQA, 2Wiki, MuSiQue, 1,000 questions each", f"A student's semester: 72 questions over {F.INGEST['chunks']} chunks of topic notes"],
            ["Adaptation", "By question type (fact / definition / reasoning) with an LLM classifier", "By academic scope: topic, unit, subject, then other subjects"],
            ["Retrieval", "BM25 + dense (1,536-d) + BGE rerank", "TF-IDF cosine with scope boosts"],
            ["Compression", "LLM extracts evidence snippets", "Extractive sentence selection; lessons from note sentences"],
            ["Generator", "gpt-5-mini, temperature 0", "None by default; optional Claude (not measured)"],
            ["Effect of adapting", "HotpotQA Recall@10 0.787 -> 0.880", f"Hit@4 {SR['semester']['hit4']:.3f} -> {SR['subject']['hit4']:.3f} with subject scope"],
            ["Latency", "About 27.8 s vs 9.6 s per question", f"{LAT['POST /api/tutor/ask (topic)']['median']:.0f} ms median per tutor answer (no LLM)"]]
    ftable(s, 0.55, 1.85, [2.0, 5.0, 5.2], rows, size=12, row_h=0.56)
    ftext(s, 0.55, 6.45, 12.2, 0.5, "Different datasets, models and metrics: the numbers are not comparable. Only the pattern is: adapting retrieval to context helps, at very different cost.", size=12, color=K.FNAVY, italic=True)
    notes[21] = "State plainly that the datasets and conditions differ. No superiority is claimed."

    # ---- 22-24 output screens
    def shots(i, title, f1, f2, c1, c2, cap):
        s = S[i]
        set_title(s, title)
        wipe(s)
        K.picture(s, F.shot(f1), 0.55, 1.85, 6.0, 3.75, border=True)
        K.picture(s, F.shot(f2), 6.8, 1.85, 6.0, 3.75, border=True)
        ftext(s, 0.55, 5.7, 6.0, 1.25, c1, size=12, color=K.FNAVY)
        ftext(s, 6.8, 5.7, 6.0, 1.25, c2, size=12, color=K.FNAVY)
        return cap

    notes[22] = shots(21, "Output – Setup, Timetable and Subjects", "06_timetable_review.png", "11_subject_workspace.png",
                      "Timetable review after uploading a DOCX: 7 subjects with codes and faculty read from the legend, 30 slots with breaks and labs, all editable before saving.",
                      "Subject workspace (Database Management Systems): units and topics from the imported syllabus with their states, exams and weekly classes.",
                      "Real screenshots of the running application.")
    notes[23] = shots(22, "Output – Topic Learning and Tutor", "14_topic_learning.png", "16_topic_tutor_answer.png",
                      "Topic page 'Database normalization': objectives from the syllabus, real signals, lesson sections labelled 'from your notes', offline mode stated.",
                      "Tutor answering 'difference between 2NF and 3NF' from the topic's notes, with the source file and page shown.",
                      "Lessons are extractive offline, so they quote the notes.")
    notes[24] = shots(23, "Output – Dashboard and Progress", "07_dashboard.png", "22_progress.png",
                      "Dashboard: today's plan with a reason per task, upcoming exams, today's classes, revision count and minutes studied.",
                      "My Progress: syllabus coverage, status breakdown, 30-day study chart and totals.",
                      "Fourteen days of past study sessions were simulated in the scratch database so the chart has data; everything else was created through the application.")

    # ---- 25 conclusion
    s = S[24]
    set_title(s, "Conclusion")
    wipe(s)
    ftext(s, 0.55, 1.95, 12.2, 4.9, [
        ("**Delivered:** ALIP organises a semester from the student's own timetable, syllabi and notes, teaches each topic from those notes with a context-aware tutor, and plans each day from exams, progress and spaced revision.", {"bullet": True, "space_after": 10}),
        (f"**Measured:** parsers {TT['correct']}/{TT['gold_entries']} timetable slots and syllabus item F1 {SY['items_micro']['f1']:.3f} (own fixtures); subject scope lifts Hit@4 from {SR['semester']['hit4']:.3f} to {SR['subject']['hit4']:.3f}; {F.pct(LE['grounding_fidelity'])} of lesson sentences are from the notes; off-topic refusals {TU['off_topic_refused']}/12 (version 1: 3/12); planner rules held on 400/400 random states.", {"bullet": True, "space_after": 10}),
        ("**Objectives:** 1, 3, 5 and 6 met; 4 partly met (extractive compression only); 2 (semantic embeddings) not met.", {"bullet": True, "space_after": 10}),
        ("**Limits:** fixtures written by the team, thresholds tuned on the test questions, lexical retrieval, LLM mode and learning gains not measured.", {"bullet": True}),
    ], size=19)
    notes[25] = "Be explicit about which objectives were met and which were not."

    # ---- 26 future scope
    s = S[25]
    set_title(s, "Future Scope")
    wipe(s)
    ftext(s, 0.55, 1.95, 12.2, 4.9, [
        ("Hybrid BM25 + dense retrieval [6], [9] (Hit@4 0.889 in our version-1 test) and an LLM relevance check to remove coincidental matches.", {"bullet": True, "space_after": 11}),
        ("Measure the Claude mode for lessons, tutor answers and parsing on the same questions; add SAC-RAG-style compression [1].", {"bullet": True, "space_after": 11}),
        ("Collect real college timetables, syllabi and handwritten notes (with consent) to measure the parsers and OCR outside our fixtures.", {"bullet": True, "space_after": 11}),
        ("Knowledge tracing [2], [17] to estimate mastery from practice, and a user study of the planner and revision schedule.", {"bullet": True, "space_after": 11}),
        ("Multi-process deployment (shared cache and throttle), mobile notifications for revision and classes.", {"bullet": True}),
    ], size=20)
    notes[26] = "Concrete next steps, ordered by the gaps measured in this report."

    # ---- 27 references
    s = S[26]
    set_title(s, "References")
    wipe(s)
    ids = list(range(1, 19))
    half = 9
    ftext(s, 0.55, 1.8, 6.1, 5.1, [(f"[{n}] {REF_SHORT[n]}", {"space_after": 3}) for n in ids[:half]], size=11)
    ftext(s, 6.8, 1.8, 6.0, 5.1, [(f"[{n}] {REF_SHORT[n]}", {"space_after": 3}) for n in ids[half:]], size=11)
    notes[27] = "Selected references; the complete numbered list, including the batch-survey titles, is in the report."

    # ---- 28 thank you
    for sh in S[27].shapes:
        if sh.name == "Text 2":
            K.replace_text(sh, "Questions & Suggestions")
    notes[28] = "Invite questions."

    for i, sl in enumerate(S, 1):
        K.set_notes(sl, notes.get(i, ""))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    prs.save(out_path)
    K.rename_theme(out_path, "Adaptive")
    return out_path


if __name__ == "__main__":
    p = build(os.path.join(F.BATCH, "16.Final_PPT.pptx"))
    print(p, scan_deck(p))
