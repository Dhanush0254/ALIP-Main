"""
Single source of truth for the documentation build of the Adaptive Learning Intelligence Platform (CSE-A-A1).

Batch details come from 1.A1_BATCH_DETAILS.docx / Students.txt. Every performance number is read at build time from
experiments/results.json, experiments/api_latency.json, experiments/quiz_audit.json and experiments/pytest_report.xml -
the same files that docs/REPORT_FACTS.md summarises. Nothing is typed in by hand except what the code or the batch files state.
"""

import json
import os
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(os.path.dirname(HERE))          # 8.ProjectCode
BATCH = os.path.dirname(CODE)                           # CSE-A-A1
DOCS = os.path.join(CODE, "docs")
DIAG = os.path.join(DOCS, "diagrams")
FIGS = os.path.join(DOCS, "figures")
SHOTS = os.path.join(DOCS, "screenshots")
EXP_DIR = os.path.join(CODE, "experiments")
TEMPLATES = r"D:\abstracts\Templates"

PRODUCT = "Adaptive Learning Intelligence Platform"
SHORT = "ALIP"
TITLE = "Adaptive Learning Intelligence Platform Using Educational Document Analysis and Personalized Learning Analytics"
BATCH_NO = "A1"
SECTION = "CSE-A"
DEPT = "Department of Computer Science and Engineering"
COLLEGE = "TKR College of Engineering & Technology (An Autonomous Institution)"
COLLEGE_SHORT = "TKR College of Engineering & Technology"
ADDRESS = "[COLLEGE ADDRESS]"
YEAR = "[ACADEMIC YEAR]"
PLACE = "[PLACE]"
DATE = "[DATE]"
STUDENTS = [
    ("A Dhanush", "23K91A0501"),
    ("Ale Vijayalaxmi", "23K91A0508"),
    ("Burri Mallikarjun", "23K91A0549"),
    ("Atragada Nagatrimurthulu", "23K91A0517"),
]
GUIDE = "Raghavendra"
GUIDE_DESIGNATION = "[DESIGNATION]"
HOD = "[HOD NAME]"
PRINCIPAL = "[PRINCIPAL NAME]"

BASE_PAPER = ("D. Zhang, H. Yu, J. Huo and M. Su, \"SAC-RAG: Semantic Adaptive Context Compression for Retrieval-Augmented Generation,\" "
              "IEEE Access, vol. 14, pp. 117406-117418, 2026, doi: 10.1109/ACCESS.2026.3718025.")


def _load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


RESULTS = _load(os.path.join(EXP_DIR, "results.json"))
API = _load(os.path.join(EXP_DIR, "api_latency.json"))
AUDIT = _load(os.path.join(EXP_DIR, "quiz_audit.json"))
DENSE = _load(os.path.join(EXP_DIR, "dense_meta.json"))

CORPUS = RESULTS["corpus"]                 # documents, chunks, words, questions ...
RET = RESULTS["retrieval"]                 # name -> {hit{1..10}, mrr10, by_type{fact,definition,reasoning}, first_rank}
RET_CI = RESULTS["retrieval_ci_shipped"]
CHUNKS = RESULTS["chunk_sizes"]            # "180/30" -> {...}
CMP = RESULTS["compression"]               # "1","2","4","6","8", by_type_k4, k4_given_retrieval_hit
ABS = RESULTS["abstention"]
DOCAN = RESULTS["document_analysis"]
QUIZ = RESULTS["quiz"]
SCALE = RESULTS["scaling"]                 # list by index size
SHIPPED = "tfidf_shipped (1-2gram)"

# ---- version 2 (semester-aware redesign): experiments/results_v2.json (scripts/run_experiments_v2.py)
R2 = _load(os.path.join(EXP_DIR, "results_v2.json"))
SYL = R2["syllabus"]["summary"]            # fixtures, units_gold, unit_titles_correct, items_micro{precision,recall,f1,gold}, hierarchy_micro, v1_unit_headings_recognised
SYL_ROWS = R2["syllabus"]["fixtures"]
TT = R2["timetable"]["summary"]            # cases, gold_entries, correct, precision, recall, f1
TT_ROWS = R2["timetable"]["cases"]
SRET = R2["scoped_retrieval"]              # semester / subject / topic -> hit1, hit3, hit4, hit10, mrr10, by_type
TUTOR = R2["tutor"]                        # in_scope_refused, answer_key_*, off_topic_refused, off_topic_refused_topic_page, thresholds
LESSON = R2["lessons"]                     # grounding_fidelity, lessons_built, mean_sections_by_level, lesson_ms_cold/cached, resources
PLAN = R2["planner"]                       # checks{...}, generate_ms, revision_ladder_example
LAT2 = R2["latency"]                       # endpoint -> {median, p95}
INGEST = R2["ingestion"]                   # materials, chunks, mean_chunk_words, upload_and_process_ms
class _CodeInfo(dict):
    """v2 code statistics (tables, lines, endpoints ...) that still behaves as the project path (8.ProjectCode) in
    os.path.join(F.CODE, ...), because older modules use F.CODE as the path."""

    def __init__(self, stats, path):
        super().__init__(stats)
        self.path = path

    def __fspath__(self):
        return self.path

    def __str__(self):
        return self.path


CODE_DIR = CODE
CODE = _CodeInfo(R2["code"], CODE_DIR)     # backend/frontend/test files & lines, tables, api_endpoints (incl. 2 docs routes)
API_ENDPOINTS = CODE["api_endpoints"] - 2  # /api/docs and /api/openapi.json are documentation, not features

# pytest result
_t = ET.parse(os.path.join(EXP_DIR, "pytest_report.xml")).getroot()
_ts = _t.find("testsuite") if _t.tag != "testsuite" else _t
TESTS = {"tests": int(_ts.get("tests")), "failures": int(_ts.get("failures")), "errors": int(_ts.get("errors")),
         "skipped": int(_ts.get("skipped")), "seconds": float(_ts.get("time"))}
TEST_FILES = {"test_auth_security.py": 30, "test_text_extraction.py": 15, "test_academic.py": 11, "test_learning.py": 11,
              "test_planning.py": 11, "test_parsers.py": 10, "test_rag_engine.py": 9, "test_materials.py": 7,
              "test_quiz_generator.py": 4, "test_isolation.py": 1}
SMOKE_TOTAL = 31

RET_LABELS = {
    "tfidf_shipped (1-2gram)": "TF-IDF 1-2 gram (shipped)", "tfidf_unigram": "TF-IDF unigram", "bm25": "BM25",
    "tfidf_lsa200": "TF-IDF + LSA (200)", "hybrid_bm25_lsa": "BM25 + LSA", "dense_bge_small": "Dense BGE-small",
    "hybrid_bm25_dense": "BM25 + dense BGE-small",
}

ENV = {"cpu": "Intel Core i5-12500 (6 cores, 12 threads)", "ram": "15.7 GB", "os": "Windows 11 Pro", "gpu": "none (CPU only)",
       "python": "3.11.9", "sklearn": "1.5.1", "numpy": "2.4.6", "fastapi": "0.115.0", "uvicorn": "0.30.6", "flask": "3.0.3",
       "pypdf": "4.3.1", "python-docx": "1.1.2", "pymupdf": "2.2", "rapidocr": "1.4.4 (ONNX Runtime 1.32)", "node": "24.19.0",
       "react": "19", "vite": "8.3", "tailwind": "4", "typescript": "7"}

# code size (lines), measured
LOC = {f"backend ({CODE['backend_py_files']} Python files)": CODE["backend_py_lines"],
       f"frontend ({CODE['frontend_ts_files']} TS/TSX files)": CODE["frontend_ts_lines"],
       f"tests ({CODE['test_files']} files)": CODE["test_lines"],
       "v1 utilities kept (utils/, 3 files)": 331, "original Flask app (app.py + 10 templates)": 841}

# v2 screens (docs/screenshots, captured by scripts/capture_screens.py)
SCREENS = [
    ("01_landing.png", "Landing page"), ("02_login.png", "Sign in"), ("03_register.png", "Registration"),
    ("04_dashboard_first_run.png", "Dashboard of a new account: set up your semester"),
    ("05_setup_semester.png", "Setup wizard: semester details"),
    ("06_timetable_review.png", "Timetable review after uploading a DOCX timetable"),
    ("07_dashboard.png", "Dashboard: what to study today, with reasons"),
    ("08_semester_timetable.png", "My Semester: weekly timetable"), ("09_semester_exams.png", "My Semester: examinations"),
    ("10_subjects.png", "My Subjects: subject cards with progress"),
    ("11_subject_workspace.png", "Subject workspace: units and topics"), ("12_subject_materials.png", "Subject workspace: study materials"),
    ("13_unit_workspace.png", "Unit workspace"),
    ("14_topic_learning.png", "Topic learning page (standard level)"), ("15_topic_exam_level.png", "Topic learning page (exam-oriented level)"),
    ("16_topic_tutor_answer.png", "Context-aware tutor answering from the notes"),
    ("17_practice_flashcards.png", "Practice: flashcards"), ("18_practice_quiz.png", "Practice: multiple-choice quiz"),
    ("19_planner.png", "Study planner"), ("20_revision.png", "Revision: topics due and why"),
    ("21_revision_session.png", "Revision session with self-review"),
    ("22_progress.png", "My Progress: coverage and study activity"), ("23_progress_subject_detail.png", "My Progress: subject, unit and topic detail"),
    ("24_settings.png", "Settings: study preferences and revision intervals"), ("25_tutor.png", "Ask Tutor page"),
    ("26_syllabus_review.png", "Syllabus import: structure review editor"), ("27_dashboard_dark.png", "Dashboard (dark theme)"),
    ("28_mobile_dashboard.png", "Dashboard on a 390 px phone"), ("29_mobile_topic.png", "Topic page on a 390 px phone"),
    ("30_tablet_subject.png", "Subject workspace on an 820 px tablet"),
]

DIAGRAMS = [
    ("01_system_architecture.png", "System architecture"), ("02_high_level_workflow.png", "High-level workflow"),
    ("03_dfd_level0.png", "Data flow diagram, level 0"), ("04_dfd_level1.png", "Data flow diagram, level 1"),
    ("05_dfd_level2_ingestion.png", "DFD level 2: ingestion and structure extraction"),
    ("06_dfd_level2_learning.png", "DFD level 2: topic learning"), ("07_uml_class_diagram.png", "UML class diagram"),
    ("08_sequence_material_upload.png", "Sequence diagram: material upload and processing"),
    ("09_sequence_topic_learning.png", "Sequence diagram: learning a topic"), ("10_use_case_diagram.png", "Use-case diagram"),
    ("11_er_diagram.png", "Entity-relationship diagram"), ("12_flowchart_tutor_answer.png", "Flowchart: tutor answer with relevance thresholds"),
    ("13_flowchart_daily_plan.png", "Flowchart: daily plan generation"), ("14_flowchart_spaced_revision.png", "Flowchart: spaced revision"),
    ("15_state_topic_progress.png", "State diagram: topic progress"),
]


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def f2(x):
    return f"{x:.2f}"


def f3(x):
    return f"{x:.3f}"


def shot(name):
    return os.path.join(SHOTS, name)


def diag(name):
    return os.path.join(DIAG, name)


def fig(name):
    return os.path.join(FIGS, name)


def shot_w(path, base=5.6, max_h_in=6.4):
    """Picture width in inches that keeps the height under max_h_in."""
    from PIL import Image

    with Image.open(path) as im:
        w, h = im.size
    return min(base, max_h_in * w / h)


def hit(name, k):
    return RET[name]["hit"][str(k)]


def ret_row(name, ks=(1, 3, 4, 10)):
    r = RET[name]
    return [RET_LABELS[name]] + [f"{r['hit'][str(k)]:.3f}" for k in ks] + [f"{r['mrr10']:.3f}"]
