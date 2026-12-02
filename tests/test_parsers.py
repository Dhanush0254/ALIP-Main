"""Unit tests for the timetable/syllabus parsers, chunking and migrations (no HTTP)."""
import io
import sqlite3

import docx
from PIL import Image, ImageDraw, ImageFont

from backend.services import extraction, syllabus_parser, timetable_parser


def test_timetable_docx_with_merged_lab_and_legend():
    d = docx.Document()
    t = d.add_table(rows=3, cols=5)
    head = ["Day/Time", "9.00-10.00", "10.00-11.00", "11.00-12.00", "12.00-1.00"]
    for i, h in enumerate(head):
        t.cell(0, i).text = h
    mon = ["MON", "CS301", "MA302", "CS303 LAB", "CS303 LAB"]
    tue = ["TUE", "MA302", "LUNCH", "CS301", "-"]
    for i, v in enumerate(mon):
        t.cell(1, i).text = v
    for i, v in enumerate(tue):
        t.cell(2, i).text = v
    legend = d.add_table(rows=4, cols=3)
    for r, row in enumerate([["Code", "Subject Name", "Faculty"], ["CS301", "Data Structures", "Dr. Rao"],
                             ["MA302", "Probability and Statistics", "Ms. Devi"], ["CS303", "Data Structures Lab", "Mr. Kumar"]]):
        for col, v in enumerate(row):
            legend.cell(r, col).text = v
    buf = io.BytesIO()
    d.save(buf)
    res = timetable_parser.parse_timetable(buf.getvalue(), "docx")
    mon_entries = [e for e in res["entries"] if e["day"] == 0]
    assert [(e["start_time"], e["end_time"]) for e in mon_entries] == [("09:00", "10:00"), ("10:00", "11:00"), ("11:00", "13:00")]
    assert mon_entries[0]["subject_name"] == "Data Structures" and mon_entries[2]["kind"] == "lab"
    tue = [e for e in res["entries"] if e["day"] == 1]
    assert any(e["kind"] == "break" for e in tue) and len(tue) == 3
    subjects = {s["name"]: s for s in res["subjects"]}
    assert subjects["Data Structures"]["faculty"] == "Dr. Rao" and subjects["Data Structures"]["code"] == "CS301"
    assert len(subjects) == 3


def test_timetable_days_as_columns():
    text = "Time | Monday | Tuesday\n9:00-10:00 | Physics | Chemistry\n10:00-11:00 | Maths | Physics\n"
    res = timetable_parser.parse_timetable(text.encode(), "txt")
    assert len(res["entries"]) == 4
    assert {(e["day"], e["label"]) for e in res["entries"] if e["start_time"] == "09:00"} == {(0, "Physics"), (1, "Chemistry")}


def test_timetable_image_ocr():
    if not extraction.ocr_available():
        return
    img = Image.new("RGB", (1100, 260), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    rows = [["Day", "9:00-10:00", "10:00-11:00", "11:00-12:00"], ["Monday", "Physics", "Maths", "Chemistry"],
            ["Tuesday", "Maths", "Physics", "English"]]
    for r, row in enumerate(rows):
        for col, txt in enumerate(row):
            draw.text((30 + col * 260, 30 + r * 70), txt, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    res = timetable_parser.parse_timetable(buf.getvalue(), "png")
    assert res["method"] == "ocr"
    labels = {(e["day"], e["start_time"], e["label"]) for e in res["entries"]}
    assert (0, "09:00", "Physics") in labels and (1, "11:00", "English") in labels


def test_semester_detection():
    info = timetable_parser.detect_semester("III B.Tech II Semester, Academic Year 2026-2027")
    assert info["number"] == 2 and info["academic_year"] == "2026-27"


def test_syllabus_without_unit_headings_falls_back_to_one_unit():
    res = syllabus_parser.heuristic_parse("Topics: Arrays, Linked lists, Stacks, Queues")
    assert len(res["units"]) == 1 and res["warnings"]
    assert [t["title"] for t in res["units"][0]["topics"]] == ["Topics"] or len(res["units"][0]["topics"][0]["subtopics"]) == 4


def test_syllabus_module_titles_on_next_line_and_hours():
    text = "MODULE I\nIntroduction to Compilers (8 Hrs)\nPhases of a compiler, Lexical analysis, Tokens.\nMODULE II\nParsing\nTop-down parsing; LL(1) grammars; Bottom-up parsing\nREFERENCES\n1. Aho"
    res = syllabus_parser.heuristic_parse(text)
    u = res["units"]
    assert [x["title"] for x in u] == ["Introduction to Compilers", "Parsing"] and u[0]["hours"] == 8.0
    assert [t["title"] for t in u[1]["topics"]] == ["Top-down parsing", "LL(1) grammars", "Bottom-up parsing"]
    assert not any("Aho" in t["title"] for x in u for t in x["topics"])


def test_syllabus_multiple_courses_picks_matching_subject():
    text = ("Course: Operating Systems\nUNIT I\nProcesses: Process states, PCB\nUNIT II\nThreads: Multithreading\n\n"
            "Course: Computer Networks\nUNIT I\nIntroduction: OSI model, TCP/IP model\nUNIT II\nPhysical layer: Transmission media\n")
    res = syllabus_parser.heuristic_parse(text, subject_name="Computer Networks")
    assert res["units"][0]["topics"][0]["subtopics"] == ["OSI model", "TCP/IP model"]
    assert "courses" in res["warnings"][0]


def test_chunking_is_sentence_aware_and_keeps_pages():
    pages = [{"page": 1, "text": " ".join(f"Sentence number {i} talks about stacks." for i in range(80))},
             {"page": 2, "text": "Queues are FIFO. They serve requests in order."}]
    chunks = extraction.chunk_pages(pages, target_words=60, overlap_words=10)
    assert all(c["text"].strip().endswith(".") for c in chunks if c["page"] == 1)
    assert chunks[-1]["page"] == 2 and "Queues" in chunks[-1]["text"]


def test_file_signature_checks():
    assert extraction.sniff_ok("pdf", b"%PDF-1.4 ...")
    assert not extraction.sniff_ok("pdf", b"hello")
    assert extraction.sniff_ok("png", b"\x89PNG\r\n\x1a\n....")
    assert not extraction.sniff_ok("txt", b"\x00\x01\x02")


def test_migration_upgrades_a_legacy_database(tmp_path, monkeypatch):
    from config import Config
    from backend import database
    from db import SCHEMA

    path = tmp_path / "legacy.db"
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.execute("INSERT INTO users (username, password_hash, created_at) VALUES ('old', 'x', '2025-01-01')")
    conn.execute("INSERT INTO documents (user_id, filename, filepath, uploaded_at) VALUES (1, 'n.txt', '/x', '2025-01-01')")
    conn.execute("INSERT INTO chunks (document_id, chunk_index, text) VALUES (1, 0, 'legacy text')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(Config, "DATABASE", str(path))
    database.migrate()
    database.migrate()  # idempotent
    conn = database.connect()
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    doc = conn.execute("SELECT * FROM documents").fetchone()
    assert doc["kind"] == "material" and doc["status"] == "ready" and doc["display_name"] == "n.txt" and doc["subject_id"] is None
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()
