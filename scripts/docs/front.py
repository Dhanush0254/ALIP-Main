"""Front matter of the full report: cover, certificate, declaration, acknowledgement, abstract, abbreviations."""

import os

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from . import facts as F
from .kit import add_runs

BANNER = os.path.join(F.DOCS, "figures", "college_banner.png")


def _banner():
    """The institution's letterhead image, taken from the final-review template (written once to docs/figures)."""
    if os.path.exists(BANNER):
        return BANNER
    try:
        from pptx import Presentation

        prs = Presentation(r"D:\abstracts\Templates\Final_PPT.pptx")
        for sh in prs.slides[0].shapes:
            if sh.shape_type == 13:
                with open(BANNER, "wb") as f:
                    f.write(sh.image.blob)
                return BANNER
    except Exception:
        pass
    return None


def _banner_par(d, width=5.9):
    b = _banner()
    if b:
        par = d.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.line_spacing = 1.0
        par.add_run().add_picture(b, width=Inches(width))


def cover(d):
    _banner_par(d)
    d.spacer(2)
    d.p(F.TITLE.upper(), align="center", size=18, bold=True, space_after=6)
    d.p("A semester-aware learning platform: timetable and syllabus analysis, topic-wise learning from the student's own notes, a context-aware tutor, "
        "spaced revision and a personalised daily study plan", align="center", size=12, italic=True, space_after=8)
    d.p("A project report submitted in partial fulfilment of the requirements for the award of the degree of", align="center", size=12, space_after=6)
    d.p("BACHELOR OF TECHNOLOGY", align="center", size=15, bold=True, space_after=2)
    d.p("in", align="center", size=12, space_after=2)
    d.p("COMPUTER SCIENCE AND ENGINEERING", align="center", size=15, bold=True, space_after=6)
    d.p("Submitted by", align="center", size=12, bold=True, space_after=4)
    rows = [[n, r] for n, r in F.STUDENTS]
    t = d.doc.add_table(rows=len(rows), cols=2)
    t.alignment = 1
    for i, (n, r) in enumerate(rows):
        for j, v in enumerate((n, r)):
            c = t.rows[i].cells[j]
            c.text = ""
            par = c.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.line_spacing = 1.15
            par.paragraph_format.space_after = Pt(2)
            add_runs(par, v, 12, True)
            c.width = Inches(3.2 if j == 0 else 1.6)
    d.p(f"Batch {F.BATCH_NO} ({F.SECTION})", align="center", size=12, space_after=6)
    d.p("Under the esteemed guidance of", align="center", size=12, space_after=2)
    d.p(F.GUIDE, align="center", size=13, bold=True, space_after=0)
    d.p(F.GUIDE_DESIGNATION, align="center", size=12, space_after=8)
    d.p("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", align="center", size=13, bold=True, space_after=2)
    d.p(F.COLLEGE.upper(), align="center", size=12, bold=True, space_after=2)
    d.p(F.ADDRESS, align="center", size=11, space_after=2)
    d.p(f"Academic year {F.YEAR}", align="center", size=12, space_after=0)


def certificate(d):
    d.h1("CERTIFICATE", page_break=False)
    _banner_par(d, 5.2)
    d.p(f"This is to certify that the project report entitled **\"{F.TITLE}\"** is a bonafide record of the work carried out by "
        + ", ".join(f"**{n}** ({r})" for n, r in F.STUDENTS)
        + f", in partial fulfilment of the requirements for the award of the degree of Bachelor of Technology in Computer Science and Engineering, "
          f"during the academic year {F.YEAR}, under my supervision.")
    d.spacer(30)
    t = d.doc.add_table(rows=3, cols=3)
    cells = [("Project Guide", F.GUIDE, F.GUIDE_DESIGNATION), ("Head of the Department", F.HOD, F.DEPT), ("Principal", F.PRINCIPAL, F.COLLEGE_SHORT)]
    for j, (a, b, c) in enumerate(cells):
        for i, v in enumerate((a, b, c)):
            cell = t.rows[i].cells[j]
            cell.text = ""
            par = cell.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.line_spacing = 1.15
            add_runs(par, v, 11, i == 0)
    d.spacer(30)
    d.p("External Examiner: [NAME AND SIGNATURE]", align="left")
    d.p(f"Place: {F.PLACE}", align="left", space_after=0)
    d.p(f"Date: {F.DATE}", align="left")


def declaration(d):
    d.h1("DECLARATION")
    d.p(f"The undersigned hereby declare that the project report entitled **\"{F.TITLE}\"**, submitted to the {F.DEPT}, {F.COLLEGE_SHORT}, in partial fulfilment of the "
        f"requirements for the award of the degree of Bachelor of Technology in Computer Science and Engineering, is a record of original work carried out under the "
        f"guidance of {F.GUIDE}, {F.GUIDE_DESIGNATION}. The results embodied in this report have not been submitted to any other university or institution for the award of any degree or diploma.")
    d.spacer(24)
    for n, r in F.STUDENTS:
        d.p(f"{n}   {r}", align="right", space_after=2)
    d.spacer(18)
    d.p(f"Place: {F.PLACE}", align="left", space_after=0)
    d.p(f"Date: {F.DATE}", align="left")


def acknowledgement(d):
    d.h1("ACKNOWLEDGEMENT")
    d.p(f"The project team expresses its sincere gratitude to the project guide, {F.GUIDE}, {F.GUIDE_DESIGNATION}, for valuable guidance, encouragement and constructive suggestions "
        "throughout this project.")
    d.p(f"The team thanks {F.HOD}, Head of the {F.DEPT}, for providing the facilities and support needed to complete this work, and {F.PRINCIPAL}, Principal, {F.COLLEGE_SHORT}, "
        "for the encouragement given.")
    d.p("Thanks are due to the project coordinators and all faculty and staff members of the department for their help, and to families and friends for their constant support.")
    d.p("The team also acknowledges the authors of the base paper and the supporting papers, the contributors to the English Wikipedia articles used to build the evaluation corpus, and the developers of the "
        "open-source software used in this project (scikit-learn, NumPy, PyMuPDF, python-docx, RapidOCR, FastAPI, Flask, React, TypeScript and Vite).")
    d.spacer(14)
    for n, r in F.STUDENTS:
        d.p(n, align="right", space_after=2)


def abstract(d):
    d.h1("ABSTRACT")
    syl, tt, sr, tu, le, pc = F.SYL, F.TT, F.SRET, F.TUTOR, F.LESSON, F.PLAN["checks"]
    d.p("Every semester a B.Tech student juggles a timetable, a syllabus for each of six to eight subjects, scattered notes and a calendar of "
        "examinations, yet learning portals store these files without understanding them and general chatbots answer from public data rather than the "
        "prescribed syllabus. This project presents the Adaptive Learning Intelligence Platform (ALIP), a web application organised around the student's "
        "semester: the timetable and each syllabus are parsed into a reviewable structure of subjects, units, topics and subtopics; notes (PDF, Word, text, "
        "scans and photos, read with OCR when needed) are attached to the topic they explain; each topic has a learning page with a lesson at six levels built "
        "from those notes, practice resources and a context-aware tutor that cites file and page and refuses when the notes are silent; topic progress, "
        "spaced revision and a daily study plan with a stated reason for every task close the loop. A first version, a document-upload chatbot, was built and "
        "measured first; its gaps motivated this redesign. Retrieval follows the base paper SAC-RAG in adapting to the question's context, but adapts by "
        "academic scope rather than question type and runs offline with TF-IDF; an optional LLM mode was not measured.")
    d.p(f"On eight hand-labelled syllabi the parser recovers {syl['unit_titles_correct']} of {syl['units_gold']} units with a topic F1 of "
        f"{syl['items_micro']['f1']:.3f}, and {tt['correct']} of {tt['gold_entries']} class slots are extracted from six generated timetables, including a PDF "
        f"and an OCR'd image. Asked from the subject page, {F.CORPUS['questions']} questions over {F.CORPUS['words']:,} words of notes find the evidence in the top "
        f"four passages {sr['subject']['hit4'] * 100:.1f}% of the time. Lesson sentences come verbatim from the student's notes in "
        f"{le['grounding_fidelity'] * 100:.1f}% of cases, the tutor refuses {tu['off_topic_refused']} of {tu['off_topic_questions']} off-topic questions "
        f"(the first version refused {F.ABS['off_topic_refused_by_shipped']}) while answering all in-scope ones, and the planner respected the time budget, "
        f"task limit and priority rules in all {pc['plans']} randomised scenarios. {F.TESTS['tests']} automated tests pass. Parser numbers come from the "
        "team's own fixtures, abstention remains incomplete and no study with students was run; learned embeddings and LLM-based explanations are the main "
        "future steps.")
    d.p("**Keywords:** adaptive learning, educational document analysis, retrieval-augmented generation (RAG), learning analytics, AI tutoring, spaced "
        "repetition, personalised study planning, syllabus parsing.", align="left")


ABBR = [
    ("AI", "Artificial Intelligence"), ("ALIP", "Adaptive Learning Intelligence Platform"), ("API", "Application Programming Interface"),
    ("BKT / DKT", "Bayesian / Deep Knowledge Tracing"), ("BM25", "Best Matching 25 (probabilistic ranking function)"), ("CORS", "Cross-Origin Resource Sharing"),
    ("CPU", "Central Processing Unit"), ("CRUD", "Create, Read, Update, Delete"), ("DFD", "Data Flow Diagram"), ("DOCX", "Office Open XML Word document"),
    ("EM", "Exact Match"), ("ER", "Entity-Relationship"), ("FK / PK", "Foreign Key / Primary Key"), ("FR / NR", "Functional / Non-functional Requirement"),
    ("HTTP(S)", "Hypertext Transfer Protocol (Secure)"), ("JSON", "JavaScript Object Notation"), ("LLM", "Large Language Model"), ("LSA", "Latent Semantic Analysis"),
    ("MCQ", "Multiple-Choice Question"), ("MRR", "Mean Reciprocal Rank"), ("OCR", "Optical Character Recognition"), ("ONNX", "Open Neural Network Exchange"),
    ("PDF", "Portable Document Format"), ("RAG", "Retrieval-Augmented Generation"), ("REST", "Representational State Transfer"),
    ("SAC-RAG", "Semantic Adaptive Context Compression for RAG"), ("SM-2", "SuperMemo algorithm 2 (spaced repetition)"), ("SPA", "Single-Page Application"),
    ("SQL", "Structured Query Language"), ("TF-IDF", "Term Frequency - Inverse Document Frequency"), ("UI", "User Interface"), ("UML", "Unified Modeling Language"),
]


def abbreviations(d):
    d.table("Abbreviations used in this report", ["Abbreviation", "Expansion"], [list(x) for x in ABBR], widths=[1.4, 4.9], size=10)
