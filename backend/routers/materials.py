"""Study materials organised by subject / unit / topic, with processing status, rename, replace and reprocess."""
import os

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from backend.database import now_iso
from backend.deps import current_user, get_conn, owned, read_upload, store_file
from backend.services import processing, storage
from config import Config

router = APIRouter(prefix="/api", tags=["materials"])

MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "txt": "text/plain; charset=utf-8", "md": "text/markdown; charset=utf-8", "png": "image/png", "jpg": "image/jpeg",
        "jpeg": "image/jpeg", "webp": "image/webp"}


def _context(conn, uid, subject_id, unit_id, topic_id):
    """Resolve and validate where a material belongs. The narrowest level given wins and fills in the others."""
    if topic_id:
        t = owned(conn, "topics", topic_id, uid, "Topic")
        return t["subject_id"], t["unit_id"], topic_id
    if unit_id:
        u = owned(conn, "units", unit_id, uid, "Unit")
        return u["subject_id"], unit_id, None
    if subject_id:
        owned(conn, "subjects", subject_id, uid, "Subject")
        return subject_id, None, None
    raise HTTPException(status_code=422, detail="Choose the subject, unit or topic these notes belong to.")


def material_dict(conn, row):
    d = dict(row)
    d.pop("filepath", None)
    d.pop("topics", None)
    d["name"] = d.get("display_name") or d["filename"]
    d["chunk_count"] = conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (d["id"],)).fetchone()[0]
    ctx = conn.execute(
        """SELECT s.name AS subject_name, u.title AS unit_title, t.title AS topic_title
           FROM documents d LEFT JOIN subjects s ON s.id = d.subject_id LEFT JOIN units u ON u.id = d.unit_id
           LEFT JOIN topics t ON t.id = d.topic_id WHERE d.id = ?""", (d["id"],)).fetchone()
    d.update(dict(ctx))
    d["level"] = "topic" if d["topic_id"] else "unit" if d["unit_id"] else "subject" if d["subject_id"] else "unassigned"
    return d


@router.get("/materials")
def list_materials(subject_id: int | None = None, unit_id: int | None = None, topic_id: int | None = None,
                   unassigned: bool = False, include_children: bool = True,
                   user=Depends(current_user), conn=Depends(get_conn)):
    sql = "SELECT * FROM documents WHERE user_id = ? AND COALESCE(kind,'material') = 'material'"
    params = [user["id"]]
    if topic_id:
        owned(conn, "topics", topic_id, user["id"], "Topic")
        if include_children:
            sql += " AND (topic_id = ? OR topic_id IN (SELECT id FROM topics WHERE parent_id = ?))"
            params += [topic_id, topic_id]
        else:
            sql += " AND topic_id = ?"
            params.append(topic_id)
    elif unit_id:
        owned(conn, "units", unit_id, user["id"], "Unit")
        sql += " AND unit_id = ?" + ("" if include_children else " AND topic_id IS NULL")
        params.append(unit_id)
    elif subject_id:
        owned(conn, "subjects", subject_id, user["id"], "Subject")
        sql += " AND subject_id = ?" + ("" if include_children else " AND unit_id IS NULL AND topic_id IS NULL")
        params.append(subject_id)
    elif unassigned:
        sql += " AND subject_id IS NULL"
    sql += " ORDER BY uploaded_at DESC, id DESC"
    return [material_dict(conn, r) for r in conn.execute(sql, params).fetchall()]


@router.post("/materials", status_code=201)
async def upload_materials(
    background: BackgroundTasks,
    files: list[UploadFile] = File(...),
    subject_id: int | None = Form(None),
    unit_id: int | None = Form(None),
    topic_id: int | None = Form(None),
    user=Depends(current_user),
    conn=Depends(get_conn),
):
    uid = user["id"]
    if len(files) > Config.MAX_FILES_PER_UPLOAD:
        raise HTTPException(status_code=400, detail=f"Upload at most {Config.MAX_FILES_PER_UPLOAD} files at a time.")
    sid, unid, tid = _context(conn, uid, subject_id, unit_id, topic_id)
    subject_name = conn.execute("SELECT name FROM subjects WHERE id = ?", (sid,)).fetchone()["name"]
    validated = [await read_upload(f, Config.MATERIAL_EXTENSIONS) + (f.filename,) for f in files]  # validate all first
    created = []
    for data, ext, safe, original in validated:
        path = store_file(uid, data, safe)
        doc_id = conn.execute(
            "INSERT INTO documents (user_id, filename, filepath, subject, topics, uploaded_at, subject_id, unit_id, topic_id, kind, "
            "status, status_detail, display_name, mime, size_bytes, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (uid, safe, path, subject_name, "[]", now_iso(), sid, unid, tid, "material", "queued", "Waiting to be processed",
             os.path.splitext(original or safe)[0][:120], ext, len(data), now_iso()),
        ).lastrowid
        created.append(doc_id)
    conn.commit()
    for doc_id in created:
        background.add_task(processing.process_document, doc_id)
    return [material_dict(conn, conn.execute("SELECT * FROM documents WHERE id = ?", (d,)).fetchone()) for d in created]


@router.get("/materials/{doc_id}")
def material_detail(doc_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    d = material_dict(conn, doc)
    d["preview"] = [dict(r) for r in conn.execute(
        "SELECT chunk_index, page, substr(text, 1, 400) AS text FROM chunks WHERE document_id = ? ORDER BY chunk_index LIMIT 5",
        (doc_id,))]
    d["jobs"] = [dict(r) for r in conn.execute(
        "SELECT status, message, ocr_used, started_at, finished_at FROM processing_jobs WHERE document_id = ? ORDER BY id DESC LIMIT 5",
        (doc_id,))]
    return d


class MaterialPatch(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=120)
    subject_id: int | None = None
    unit_id: int | None = None
    topic_id: int | None = None
    move: bool = False  # when true, subject/unit/topic ids replace the current association


@router.patch("/materials/{doc_id}")
def update_material(doc_id: int, body: MaterialPatch, user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    if doc.get("kind") not in (None, "material"):
        raise HTTPException(status_code=422, detail="Only study materials can be edited here.")
    if body.display_name is not None:
        conn.execute("UPDATE documents SET display_name = ?, updated_at = ? WHERE id = ?", (body.display_name.strip(), now_iso(), doc_id))
    if body.move:
        sid, unid, tid = _context(conn, user["id"], body.subject_id, body.unit_id, body.topic_id)
        conn.execute("UPDATE documents SET subject_id = ?, unit_id = ?, topic_id = ?, updated_at = ? WHERE id = ?",
                     (sid, unid, tid, now_iso(), doc_id))
    conn.commit()
    return material_dict(conn, conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())


@router.put("/materials/{doc_id}/file")
async def replace_material(doc_id: int, background: BackgroundTasks, file: UploadFile = File(...),
                           user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    data, ext, safe = await read_upload(file, Config.MATERIAL_EXTENSIONS)
    path = store_file(user["id"], data, safe)
    old = doc["filepath"]
    conn.execute(
        "UPDATE documents SET filename = ?, filepath = ?, mime = ?, size_bytes = ?, status = 'queued', status_detail = 'Waiting to be processed', "
        "updated_at = ? WHERE id = ?", (safe, path, ext, len(data), now_iso(), doc_id))
    conn.commit()
    processing.delete_file(old)
    background.add_task(processing.process_document, doc_id)
    return material_dict(conn, conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())


@router.post("/materials/{doc_id}/reprocess")
def reprocess_material(doc_id: int, background: BackgroundTasks, user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    if doc["status"] in ("queued", "processing"):
        raise HTTPException(status_code=409, detail="This file is already being processed.")
    conn.execute("UPDATE documents SET status = 'queued', status_detail = 'Waiting to be processed', updated_at = ? WHERE id = ?",
                 (now_iso(), doc_id))
    conn.commit()
    background.add_task(processing.process_document, doc_id)
    return material_dict(conn, conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())


@router.get("/materials/{doc_id}/file")
def download_material(doc_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    if not storage.is_owned_path(doc["filepath"], user["id"]):
        raise HTTPException(status_code=404, detail="The stored file is missing.")
    ext = doc["filepath"].rsplit(".", 1)[-1].lower()
    name = (doc.get("display_name") or doc["filename"]).replace('"', "")
    if not name.lower().endswith("." + ext):
        name += "." + ext
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "sandbox",
        "Content-Disposition": f'inline; filename="{name}"',
    }
    media = MIME.get(ext, "application/octet-stream")
    if doc["filepath"].startswith(storage.SB_PREFIX):
        try:
            data = storage.read_bytes(doc["filepath"])
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="The stored file is missing.")
        return Response(content=data, media_type=media, headers=headers)
    path = os.path.realpath(doc["filepath"])
    return FileResponse(path, media_type=media, filename=name, content_disposition_type="inline",
                        headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"})


@router.delete("/materials/{doc_id}")
def delete_material(doc_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    doc = owned(conn, "documents", doc_id, user["id"], "Material")
    conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))  # chunks cascade
    conn.commit()
    processing.delete_file(doc["filepath"])
    return {"message": "Material removed."}
