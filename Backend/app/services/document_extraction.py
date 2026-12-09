"""Detect uploaded file types from their content and extract plain text.

Never trust the filename or the client's Content-Type alone: the extension
must be allowed AND the bytes must look like that format.
"""

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePath

from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from pypdf.errors import PdfReadError

EXTENSIONS = {".pdf": "pdf", ".docx": "docx", ".txt": "txt", ".md": "md", ".markdown": "md"}
CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
}
# Guards against zip bombs disguised as .docx files.
MAX_DOCX_UNCOMPRESSED = 200 * 1024 * 1024


class UnsupportedFileError(Exception):
    """The upload isn't an allowed, well-formed file. Message is safe to show users."""


class ExtractionError(Exception):
    """Text couldn't be extracted. Message is safe to show users."""


@dataclass
class Section:
    text: str
    page: int | None = None  # 1-based, PDFs only


def clean_filename(name: str | None) -> str:
    base = PurePath((name or "").replace("\\", "/")).name
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return base[:255] or "document"


def detect_file_type(filename: str, data: bytes) -> str:
    ext = PurePath(filename.lower()).suffix
    file_type = EXTENSIONS.get(ext)
    if file_type is None:
        raise UnsupportedFileError("Unsupported file type. Upload a PDF, Word (.docx), .txt or .md file.")
    if not data:
        raise UnsupportedFileError("The file is empty.")

    if file_type == "pdf" and not data.startswith(b"%PDF-"):
        raise UnsupportedFileError("This file has a .pdf extension but isn't a valid PDF.")
    if file_type == "docx":
        _check_docx(data)
    if file_type in ("txt", "md"):
        if b"\x00" in data:
            raise UnsupportedFileError("This doesn't look like a text file.")
        _decode_text(data)  # raises if undecodable
    return file_type


def _check_docx(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            total = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as e:
        raise UnsupportedFileError("This file has a .docx extension but isn't a valid Word document.") from e
    if "word/document.xml" not in names:
        raise UnsupportedFileError("This file has a .docx extension but isn't a valid Word document.")
    if total > MAX_DOCX_UNCOMPRESSED:
        raise UnsupportedFileError("This Word document is too large once uncompressed.")


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            if encoding == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError as e:
        raise UnsupportedFileError("Couldn't read this text file. Save it as UTF-8 and try again.") from e


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+\n", "\n", text)  # trailing whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)  # at most one blank line
    return text.strip()


def extract(file_type: str, data: bytes) -> tuple[list[Section], int | None]:
    """Returns text sections (one per page for PDFs) and the page count when known. CPU-bound."""
    if file_type == "pdf":
        return _extract_pdf(data)
    if file_type == "docx":
        return [Section(_extract_docx(data))], None
    return [Section(normalize_text(_decode_text(data)))], None


def _extract_pdf(data: bytes) -> tuple[list[Section], int]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("This PDF is password-protected. Upload an unprotected copy.")
        sections = [
            Section(normalize_text(page.extract_text() or ""), page=i)
            for i, page in enumerate(reader.pages, 1)
        ]
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError) as e:
        raise ExtractionError("This PDF couldn't be read. It may be damaged.") from e
    return sections, len(sections)


def _extract_docx(data: bytes) -> str:
    try:
        document = DocxDocument(io.BytesIO(data))
    except Exception as e:  # python-docx raises a variety of errors for malformed files
        raise ExtractionError("This Word document couldn't be read. It may be damaged.") from e
    blocks: list[str] = []
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue
            style = (block.style.name if block.style is not None else "") or ""
            # Keep headings recognisable so chunks carry their section titles.
            if style.startswith("Heading") and style[-1:].isdigit():
                text = f"{'#' * int(style[-1])} {text}"
            blocks.append(text)
        elif isinstance(block, Table):
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    blocks.append(" | ".join(cells))
    return normalize_text("\n\n".join(blocks))
