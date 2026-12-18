import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MAX_XML_BYTES = 50 * 1024 * 1024


class ExtractionError(Exception):
    pass


@dataclass
class Segment:
    text: str
    page: int | None = None


def _extract_pdf(path: Path) -> list[Segment]:
    reader = PdfReader(str(path))
    segments = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            segments.append(Segment(text=text, page=number))
    return segments


def _extract_docx(path: Path) -> list[Segment]:
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > MAX_XML_BYTES:
            raise ExtractionError("DOCX content too large")
        root = ET.fromstring(archive.read(info))
    paragraphs = []
    for paragraph in root.iter(f"{W_NS}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{W_NS}t")).strip()
        if text:
            paragraphs.append(text)
    return [Segment(text="\n\n".join(paragraphs))] if paragraphs else []


def _extract_text(path: Path) -> list[Segment]:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    return [Segment(text=text)] if text else []


def extract_segments(path: Path, extension: str) -> list[Segment]:
    try:
        if extension == ".pdf":
            segments = _extract_pdf(path)
        elif extension == ".docx":
            segments = _extract_docx(path)
        elif extension in {".md", ".txt"}:
            segments = _extract_text(path)
        else:
            raise ExtractionError(f"Unsupported type: {extension}")
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(f"Could not read document: {exc}") from exc
    if not segments:
        raise ExtractionError("No extractable text found")
    return segments