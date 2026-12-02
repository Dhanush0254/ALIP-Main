"""Material upload into subject/unit/topic, processing pipeline status, rename/move/replace/reprocess/delete, retrieval scope."""
import io

import docx

from backend.database import connect
from backend.services import retrieval
from conftest import DBMS_NOTES, minimal_pdf, upload_material


def test_upload_to_topic_processes_and_links_context(academic):
    c = academic["client"]
    topic = academic["topic"]
    r = upload_material(c, DBMS_NOTES, "intro.txt", topic_id=topic["id"])
    assert r.status_code == 201
    m = r.json()[0]
    assert m["level"] == "topic" and m["subject_id"] == academic["subject"]["id"] and m["unit_id"] == academic["unit"]["id"]
    d = c.get(f"/api/materials/{m['id']}").json()
    assert d["status"] == "ready" and d["chunk_count"] >= 2 and d["jobs"][0]["status"] == "ready"
    assert d["topic_title"] == "Introduction"


def test_multiple_files_and_listing_by_scope(academic):
    c = academic["client"]
    unit, topic, sid = academic["unit"], academic["topic"], academic["subject"]["id"]
    r = c.post("/api/materials", data={"unit_id": str(unit["id"])},
               files=[("files", ("a.txt", b"Entity sets are collections of similar entities in a database.", "text/plain")),
                      ("files", ("b.md", b"# Keys\nA primary key uniquely identifies each entity in an entity set.", "text/plain"))])
    assert r.status_code == 201 and len(r.json()) == 2
    upload_material(c, DBMS_NOTES, "t.txt", topic_id=topic["id"])
    upload_material(c, b"Subject level overview notes about databases and storage.", "s.txt", subject_id=sid)
    assert len(c.get("/api/materials", params={"subject_id": sid}).json()) == 4
    assert len(c.get("/api/materials", params={"subject_id": sid, "include_children": False}).json()) == 1
    assert len(c.get("/api/materials", params={"unit_id": unit["id"]}).json()) == 3
    assert len(c.get("/api/materials", params={"unit_id": unit["id"], "include_children": False}).json()) == 2
    assert len(c.get("/api/materials", params={"topic_id": topic["id"]}).json()) == 1


def test_docx_and_pdf_materials(academic):
    c = academic["client"]
    d = docx.Document()
    d.add_paragraph("Normalization is the process of organizing data to reduce redundancy in relations.")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "1NF", "Atomic values only"
    buf = io.BytesIO()
    d.save(buf)
    m = upload_material(c, buf.getvalue(), "norm.docx", subject_id=academic["subject"]["id"]).json()[0]
    assert c.get(f"/api/materials/{m['id']}").json()["status"] == "ready"
    p = upload_material(c, minimal_pdf("Functional dependencies describe relationships between attributes."), "fd.pdf",
                        subject_id=academic["subject"]["id"]).json()[0]
    pd = c.get(f"/api/materials/{p['id']}").json()
    assert pd["status"] == "ready" and pd["page_count"] == 1


def test_scanned_pdf_without_text_is_flagged(academic):
    c = academic["client"]
    m = upload_material(c, minimal_pdf(""), "scan.pdf", subject_id=academic["subject"]["id"]).json()[0]
    d = c.get(f"/api/materials/{m['id']}").json()
    assert d["status"] == "needs_ocr" and "scan" in d["status_detail"].lower()


def test_rename_move_replace_reprocess_delete(academic):
    c = academic["client"]
    topic, sid = academic["topic"], academic["subject"]["id"]
    other_topic = academic["subject"]["units"][1]["topics"][0]
    m = upload_material(c, DBMS_NOTES, "x.txt", topic_id=topic["id"]).json()[0]
    assert c.patch(f"/api/materials/{m['id']}", json={"display_name": "Lecture 1"}).json()["name"] == "Lecture 1"
    moved = c.patch(f"/api/materials/{m['id']}", json={"move": True, "topic_id": other_topic["id"]}).json()
    assert moved["topic_id"] == other_topic["id"] and moved["unit_id"] == academic["subject"]["units"][1]["id"]
    rep = c.put(f"/api/materials/{m['id']}/file", files={"file": ("y.txt", b"Relational algebra uses selection and projection.", "text/plain")})
    assert rep.status_code == 200
    d = c.get(f"/api/materials/{m['id']}").json()
    assert d["status"] == "ready" and "selection" in d["preview"][0]["text"]
    assert c.post(f"/api/materials/{m['id']}/reprocess").json()["status"] in ("queued", "ready")
    assert c.get(f"/api/materials/{m['id']}").json()["status"] == "ready"
    f = c.get(f"/api/materials/{m['id']}/file")
    assert f.status_code == 200 and b"Relational algebra" in f.content
    assert c.delete(f"/api/materials/{m['id']}").status_code == 200
    conn = connect()
    assert conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (m["id"],)).fetchone()[0] == 0
    conn.close()


def test_retrieval_prioritises_current_topic(academic):
    c = academic["client"]
    t_intro = academic["topic"]
    t_rel = academic["subject"]["units"][1]["topics"][0]
    text = "Keys identify rows. A candidate key is a minimal superkey. Keys matter in relational design."
    upload_material(c, text.encode(), "keys_intro.txt", topic_id=t_intro["id"])
    upload_material(c, text.encode(), "keys_rel.txt", topic_id=t_rel["id"])
    conn = connect()
    topic_row = dict(conn.execute("SELECT * FROM topics WHERE id = ?", (t_rel["id"],)).fetchone())
    results, widened = retrieval.retrieve(conn, academic["id"], "candidate key", topic=topic_row)
    conn.close()
    assert not widened and results[0]["doc_name"] == "keys_rel" and results[0]["scope"] == "topic"


def test_retrieval_widens_only_when_subject_has_nothing(academic):
    c = academic["client"]
    sem = academic["semester"]
    other = c.post("/api/subjects", json={"semester_id": sem["id"], "name": "Operating Systems"}).json()
    upload_material(c, b"A semaphore is a synchronization primitive used by processes.", "os.txt", subject_id=other["id"])
    conn = connect()
    results, widened = retrieval.retrieve(conn, academic["id"], "semaphore", subject_id=academic["subject"]["id"], semester_id=sem["id"])
    conn.close()
    assert widened and results[0]["doc_name"] == "os"
