"""
Document-processing pipeline:  stored file -> extract (OCR where needed) -> clean -> chunk -> index.

Status lifecycle on documents.status:  queued -> processing -> ready | needs_ocr | failed
Each run is recorded in processing_jobs (started/finished, message, whether OCR was used).
Runs in a FastAPI background task, so uploads return immediately and the UI polls the status.
"""
import logging
import os

from backend.database import connect, now_iso
from backend.services import extraction

log = logging.getLogger("alip.processing")


def process_document(doc_id):
    conn = connect()
    job_id = None
    try:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            return
        job_id = conn.execute(
            "INSERT INTO processing_jobs (user_id, document_id, status, started_at) VALUES (?,?,?,?)",
            (doc["user_id"], doc_id, "processing", now_iso()),
        ).lastrowid
        conn.execute("UPDATE documents SET status='processing', status_detail='Extracting text…', updated_at=? WHERE id=?",
                     (now_iso(), doc_id))
        conn.commit()

        with open(doc["filepath"], "rb") as f:
            data = f.read()
        ext = extraction.ext_of(doc["filepath"])
        pages, ocr_used = extraction.extract_pages(data, ext)
        chunks = extraction.chunk_pages(pages)
        text_chars = sum(len(extraction.clean_text(p["text"])) for p in pages)

        conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
        for i, c in enumerate(chunks):
            conn.execute("INSERT INTO chunks (document_id, chunk_index, text, page) VALUES (?,?,?,?)",
                         (doc_id, i, c["text"], c["page"]))
        if chunks:
            status = "ready"
            detail = f"{len(chunks)} passages indexed from {len(pages)} page{'s' if len(pages) != 1 else ''}" + \
                (" (OCR used)" if ocr_used else "")
        elif ext in extraction.IMAGE_EXTS or ext == "pdf":
            status = "needs_ocr"
            detail = ("No readable text was found. This looks like a scan or photo and OCR could not read it. "
                      "Try a clearer, well-lit scan, or upload a typed copy.")
        else:
            status = "failed"
            detail = "The file contains no readable text."
        conn.execute(
            "UPDATE documents SET status=?, status_detail=?, page_count=?, char_count=?, ocr_used=?, updated_at=? WHERE id=?",
            (status, detail, len(pages), text_chars, 1 if ocr_used else 0, now_iso(), doc_id),
        )
        conn.execute("UPDATE processing_jobs SET status=?, message=?, ocr_used=?, finished_at=? WHERE id=?",
                     (status, detail, 1 if ocr_used else 0, now_iso(), job_id))
        # cached lessons/resources for affected topics are refreshed lazily via source hashes
        conn.commit()
    except extraction.ExtractionError as exc:
        _fail(conn, doc_id, job_id, str(exc))
    except FileNotFoundError:
        _fail(conn, doc_id, job_id, "The stored file is missing. Upload it again.")
    except Exception as exc:  # never leave a document stuck in 'processing'
        log.exception("Processing document %s failed", doc_id)
        _fail(conn, doc_id, job_id, f"Processing failed: {exc.__class__.__name__}. Use Reprocess to try again.")
    finally:
        conn.close()


def _fail(conn, doc_id, job_id, message):
    try:
        conn.rollback()
        conn.execute("UPDATE documents SET status='failed', status_detail=?, updated_at=? WHERE id=?",
                     (message, now_iso(), doc_id))
        if job_id:
            conn.execute("UPDATE processing_jobs SET status='failed', message=?, finished_at=? WHERE id=?",
                         (message, now_iso(), job_id))
        conn.commit()
    except Exception:
        log.exception("Could not record failure for document %s", doc_id)


def delete_file(path):
    try:
        if path and os.path.isfile(path):
            os.remove(path)
    except OSError:
        log.warning("Could not delete %s", path)
