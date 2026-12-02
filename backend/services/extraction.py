"""
File validation, text extraction (with OCR for scans and photos), cleaning and chunking.

Extraction returns a list of pages: [{"page": 1, "text": "...", "ocr": False}, ...]
  * PDF   - text layer via PyMuPDF (pypdf fallback). Pages with almost no text are rendered and OCR'd.
  * DOCX  - paragraphs and tables (tables are kept row by row, cells separated by " | ").
  * TXT/MD
  * Images (PNG/JPG/WEBP) - OCR.
OCR engine order: RapidOCR (offline, ONNX) -> Claude vision (when an API key is configured) -> none.
"""
import io
import logging
import re

from backend.services import llm

log = logging.getLogger("alip.extraction")

IMAGE_EXTS = {"png", "jpg", "jpeg", "webp"}
MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
MIN_PAGE_CHARS = 40  # below this a PDF page is treated as a scan


class ExtractionError(Exception):
    pass


def ext_of(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def sniff_ok(ext, data):
    """Check the file's leading bytes match its extension, so a renamed executable can't pose as notes."""
    head = data[:16]
    if ext == "pdf":
        return b"%PDF" in data[:1024]
    if ext == "docx":
        return head.startswith(b"PK\x03\x04")
    if ext == "png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in ("jpg", "jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == "webp":
        return head[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext in ("txt", "md"):
        if b"\x00" in data[:4096]:
            return False
        try:
            data[:4096].decode("utf-8")
        except UnicodeDecodeError:
            try:
                data[:4096].decode("latin-1")
            except UnicodeDecodeError:
                return False
        return True
    return False


# ------------------------------------------------------------------ OCR ---

_ocr_engine = None
_ocr_failed = False


def _rapidocr():
    global _ocr_engine, _ocr_failed
    if _ocr_failed:
        return None
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR()
        except Exception as exc:  # not installed / model load failure
            log.info("RapidOCR unavailable: %s", exc)
            _ocr_failed = True
            return None
    return _ocr_engine


def ocr_available():
    return _rapidocr() is not None or llm.available()


def ocr_boxes(image_bytes):
    """OCR with positions: list of (x0, y0, x1, y1, text). Empty list when no offline engine is present."""
    engine = _rapidocr()
    if engine is None:
        return []
    try:
        result, _ = engine(image_bytes)
    except Exception as exc:
        log.warning("OCR failed: %s", exc)
        return []
    boxes = []
    for box, text, _score in result or []:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        boxes.append((min(xs), min(ys), max(xs), max(ys), str(text)))
    return boxes


def boxes_to_lines(boxes):
    """Group OCR boxes into reading-order lines."""
    if not boxes:
        return []
    heights = sorted(b[3] - b[1] for b in boxes)
    tol = max(4.0, heights[len(heights) // 2] * 0.6)
    rows = []
    for b in sorted(boxes, key=lambda b: (b[1] + b[3]) / 2):
        cy = (b[1] + b[3]) / 2
        if rows and abs(rows[-1]["cy"] - cy) <= tol:
            rows[-1]["items"].append(b)
            rows[-1]["cy"] = (rows[-1]["cy"] * (len(rows[-1]["items"]) - 1) + cy) / len(rows[-1]["items"])
        else:
            rows.append({"cy": cy, "items": [b]})
    return [sorted(r["items"], key=lambda b: b[0]) for r in rows]


def ocr_image_text(image_bytes, media_type="image/png"):
    """Best-effort OCR -> (text, engine). engine is 'rapidocr', 'claude' or ''."""
    lines = boxes_to_lines(ocr_boxes(image_bytes))
    if lines:
        text = "\n".join("  ".join(b[4] for b in line) for line in lines)
        if len(text.strip()) >= 10:
            return text, "rapidocr"
    if llm.available():
        try:
            text = llm.complete(
                "You transcribe study material images (printed or handwritten) into plain text.",
                "Transcribe all readable text in this image exactly, preserving line breaks and list structure. "
                "Write equations in plain text. Output only the transcription.",
                max_tokens=8000,
                images=[(image_bytes, media_type)],
            )
            return text, "claude"
        except llm.LLMError:
            pass
    return "", ""


# ------------------------------------------------------------ extraction --

def extract_pages(data, ext):
    """Return (pages, ocr_used). Raises ExtractionError for unreadable files."""
    if ext == "pdf":
        return _pdf_pages(data)
    if ext == "docx":
        return [{"page": 1, "text": docx_text(data), "ocr": False}], False
    if ext in ("txt", "md"):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1", errors="ignore")
        return [{"page": 1, "text": text, "ocr": False}], False
    if ext in IMAGE_EXTS:
        text, engine = ocr_image_text(data, MEDIA_TYPES[ext])
        return [{"page": 1, "text": text, "ocr": bool(engine)}], bool(engine)
    raise ExtractionError("Unsupported file type.")


def _pdf_pages(data):
    pages, ocr_used = [], False
    try:
        import pymupdf
    except ImportError:
        pymupdf = None
    if pymupdf is not None:
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ExtractionError(f"This PDF could not be opened ({exc}).") from exc
        if doc.needs_pass:
            raise ExtractionError("This PDF is password-protected. Remove the password and upload it again.")
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            used = False
            if len(text.strip()) < MIN_PAGE_CHARS and i <= 60:
                png = page.get_pixmap(dpi=200).tobytes("png")
                ocr_text, engine = ocr_image_text(png, "image/png")
                if engine and len(ocr_text.strip()) > len(text.strip()):
                    text, used = ocr_text, True
            ocr_used = ocr_used or used
            pages.append({"page": i, "text": text, "ocr": used})
        return pages, ocr_used
    # pypdf fallback (no OCR possible without a renderer)
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError(f"This PDF could not be opened ({exc}).") from exc
    for i, page in enumerate(reader.pages, start=1):
        try:
            pages.append({"page": i, "text": page.extract_text() or "", "ocr": False})
        except Exception:
            pages.append({"page": i, "text": "", "ocr": False})
    return pages, False


def docx_text(data):
    import docx

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError(f"This Word file could not be opened ({exc}).") from exc
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = []
            for cell in row.cells:
                t = cell.text.strip()
                if not cells or cells[-1] != t:  # merged cells repeat their text
                    cells.append(t)
            parts.append(" | ".join(cells))
    return "\n".join(parts)


def docx_tables(data):
    """DOCX tables as grids (list of rows of cell strings), keeping merged-cell repeats."""
    import docx

    document = docx.Document(io.BytesIO(data))
    grids = []
    for table in document.tables:
        grids.append([[cell.text.strip() for cell in row.cells] for row in table.rows])
    return grids


def pdf_tables(data):
    """Tables detected by PyMuPDF (empty when unavailable)."""
    try:
        import pymupdf
    except ImportError:
        return []
    grids = []
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        for page in doc:
            try:
                found = page.find_tables()
            except Exception:
                continue
            for table in found.tables:
                rows = table.extract() or []
                grids.append([[(c or "").strip() for c in row] for row in rows])
    except Exception as exc:
        log.info("PDF table detection failed: %s", exc)
    return grids


# ------------------------------------------------------- clean and chunk --

_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_PAGE_NUM_LINE = re.compile(r"(?m)^\s*(page\s*)?\d{1,3}\s*(of\s*\d{1,3})?\s*$", re.I)


def clean_text(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    text = text.replace("", "-").replace("•", "-").replace("●", "-")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = _PAGE_NUM_LINE.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# sentence ends, and every line break (a heading line must not be glued onto the next sentence)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])|\n+")


def chunk_pages(pages, target_words=170, overlap_words=35):
    """Sentence-aware chunks that never straddle a page boundary: [{'text', 'page'}]."""
    chunks = []
    for page in pages:
        text = clean_text(page["text"])
        if not text:
            continue
        units = [u.strip() for u in _SENT_SPLIT.split(text) if u and u.strip()]
        buf, count = [], 0
        for unit in units:
            words = unit.split()
            if len(words) > target_words * 1.5:  # a giant run-on block: hard-split it
                for i in range(0, len(words), target_words):
                    piece = " ".join(words[i:i + target_words])
                    if buf:
                        chunks.append({"text": "\n".join(buf), "page": page["page"]})
                        buf, count = [], 0
                    chunks.append({"text": piece, "page": page["page"]})
                continue
            if count + len(words) > target_words and buf:
                chunks.append({"text": "\n".join(buf), "page": page["page"]})
                # overlap by whole trailing sentences (never a cut-off fragment glued across lines)
                tail, tail_words = [], 0
                for prev in reversed(buf):
                    w = len(prev.split())
                    if tail_words + w > overlap_words:
                        break
                    tail.insert(0, prev)
                    tail_words += w
                buf, count = tail, tail_words
            buf.append(unit)
            count += len(words)
        if buf and (count > overlap_words or not chunks or chunks[-1]["page"] != page["page"]):
            chunks.append({"text": "\n".join(buf), "page": page["page"]})
    return [c for c in chunks if len(c["text"].split()) >= 3]
