"""
File storage helper supporting local disk (default / tests) and Supabase Storage
(activated when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set).
"""
import logging
import os
import uuid

import httpx

from config import Config

log = logging.getLogger("alip.storage")

SB_PREFIX = "sb://"
MIME_BY_EXT = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}

_client_cache = {"key": None, "client": None}
_bucket_ready = set()


def supabase_enabled():
    return bool(Config.SUPABASE_URL and Config.SUPABASE_SERVICE_ROLE_KEY)


def _client():
    cache_key = (Config.SUPABASE_URL, Config.SUPABASE_SERVICE_ROLE_KEY)
    if _client_cache["client"] is None or _client_cache["key"] != cache_key:
        if _client_cache["client"] is not None:
            _client_cache["client"].close()
        _client_cache["client"] = httpx.Client(
            base_url=f"{Config.SUPABASE_URL}/storage/v1",
            headers={
                "apikey": Config.SUPABASE_SERVICE_ROLE_KEY,
                "Authorization": f"Bearer {Config.SUPABASE_SERVICE_ROLE_KEY}",
            },
            timeout=30.0,
        )
        _client_cache["key"] = cache_key
    return _client_cache["client"]


def _ensure_bucket(bucket):
    if bucket in _bucket_ready:
        return
    r = _client().get(f"/bucket/{bucket}")
    if r.status_code == 404 or (r.status_code == 400 and "not found" in r.text.lower()):
        cr = _client().post("/bucket", json={"id": bucket, "name": bucket, "public": False})
        if cr.status_code not in (200, 201, 409):
            raise RuntimeError(f"Could not create Supabase Storage bucket '{bucket}': {cr.text[:200]}")
    elif r.status_code >= 400:
        raise RuntimeError(f"Could not access Supabase Storage bucket '{bucket}': {r.text[:200]}")
    _bucket_ready.add(bucket)


def save_bytes(user_id, data, safe_name):
    if supabase_enabled():
        bucket = Config.SUPABASE_BUCKET
        _ensure_bucket(bucket)
        key = f"{int(user_id)}/{uuid.uuid4().hex[:12]}_{safe_name}"
        ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
        resp = _client().post(
            f"/object/{bucket}/{key}",
            content=data,
            headers={
                "Content-Type": MIME_BY_EXT.get(ext, "application/octet-stream"),
                "x-upsert": "true",
            },
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Supabase upload failed ({resp.status_code}): {resp.text[:200]}")
        return f"{SB_PREFIX}{key}"

    user_dir = os.path.join(Config.UPLOAD_FOLDER, str(int(user_id)))
    os.makedirs(user_dir, exist_ok=True)
    path = os.path.join(user_dir, f"{uuid.uuid4().hex[:12]}_{safe_name}")
    with open(path, "wb") as f:
        f.write(data)
    return path


def read_bytes(filepath):
    if filepath and filepath.startswith(SB_PREFIX):
        key = filepath[len(SB_PREFIX):]
        resp = _client().get(f"/object/{Config.SUPABASE_BUCKET}/{key}")
        if resp.status_code == 404 or resp.status_code == 400:
            raise FileNotFoundError(filepath)
        if resp.status_code >= 400:
            raise RuntimeError(f"Supabase download failed ({resp.status_code}): {resp.text[:200]}")
        return resp.content
    with open(filepath, "rb") as f:
        return f.read()


def delete_stored(filepath):
    if not filepath:
        return
    if filepath.startswith(SB_PREFIX):
        key = filepath[len(SB_PREFIX):]
        try:
            resp = _client().delete(f"/object/{Config.SUPABASE_BUCKET}/{key}")
            if resp.status_code >= 400 and resp.status_code != 404:
                log.warning("Could not delete %s from Supabase Storage (%s): %s", filepath, resp.status_code, resp.text[:150])
        except Exception as exc:
            log.warning("Could not delete %s from Supabase Storage: %s", filepath, exc)
        return
    try:
        if os.path.isfile(filepath):
            os.remove(filepath)
    except OSError:
        log.warning("Could not delete %s", filepath)


def is_owned_path(filepath, user_id):
    if not filepath:
        return False
    if filepath.startswith(SB_PREFIX):
        key = filepath[len(SB_PREFIX):]
        return key.startswith(f"{int(user_id)}/")
    root = os.path.realpath(os.path.join(Config.UPLOAD_FOLDER, str(user_id)))
    path = os.path.realpath(filepath)
    return path.startswith(root + os.sep) and os.path.isfile(path)
