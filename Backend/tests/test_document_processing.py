import io
import zipfile

import pytest

from app.services.chunking import chunk_text
from app.services.document_extraction import (
    ExtractionError,
    UnsupportedFileError,
    clean_filename,
    detect_file_type,
    extract,
)
from tests.files import make_docx, make_pdf


def test_detects_valid_types():
    assert detect_file_type("a.pdf", make_pdf(["hi"])) == "pdf"
    assert detect_file_type("A.DOCX", make_docx()) == "docx"
    assert detect_file_type("notes.txt", b"hello") == "txt"
    assert detect_file_type("readme.markdown", b"# hi") == "md"


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("virus.exe", b"MZ..."),
        ("fake.pdf", b"not a pdf"),
        ("fake.docx", b"PK not really"),
        ("binary.txt", b"abc\x00def"),
        ("empty.md", b""),
    ],
)
def test_rejects_bad_files(name, data):
    with pytest.raises(UnsupportedFileError):
        detect_file_type(name, data)


def test_rejects_zip_that_is_not_docx():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("hello.txt", "hi")
    with pytest.raises(UnsupportedFileError):
        detect_file_type("x.docx", buf.getvalue())


def test_clean_filename_strips_paths_and_control_chars():
    assert clean_filename("../../etc/passwd") == "passwd"
    assert clean_filename("C:\\Users\\me\\price\x07list.pdf") == "pricelist.pdf"
    assert clean_filename("") == "document"


def test_pdf_extraction_keeps_pages():
    sections, pages = extract("pdf", make_pdf(["Corolla brochure", "RAV4 Hybrid specs"]))
    assert pages == 2
    assert [s.page for s in sections] == [1, 2]
    assert "Corolla" in sections[0].text and "RAV4" in sections[1].text


def test_broken_pdf_fails_cleanly():
    with pytest.raises(ExtractionError):
        extract("pdf", b"%PDF-1.4 garbage")


def test_docx_extraction_includes_headings_and_tables():
    [section], pages = extract("docx", make_docx())
    assert pages is None
    assert "# Warranty" in section.text
    assert "3-year basic warranty" in section.text
    assert "Corolla | $22,000" in section.text


def test_text_decoding_and_normalisation():
    [section], _ = extract("txt", "Caf\u00e9  \r\n\r\n\r\n\r\nNext".encode("utf-8-sig"))
    assert section.text == "Café\n\nNext"
    [latin], _ = extract("txt", "na\u00efve".encode("cp1252"))
    assert latin.text == "naïve"


def test_chunking_respects_size_and_overlaps():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(40))
    chunks = chunk_text(text, size=500, overlap=100)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    # Every paragraph survives, and neighbours share some text.
    for i in range(40):
        assert any(f"Paragraph {i}." in c for c in chunks)
    assert any(chunks[i][-40:] in chunks[i + 1] for i in range(len(chunks) - 1))


def test_chunking_handles_unbroken_text():
    chunks = chunk_text("x" * 2500, size=1000, overlap=0)
    assert [len(c) for c in chunks] == [1000, 1000, 500]


def test_chunking_empty():
    assert chunk_text("   ") == []


# ---------- heading-aware chunking ----------

from app.services.chunking import chunk_document, split_sections  # noqa: E402

DOC = """Intro before any heading.

# Warranty

All vehicles include coverage.

## Hybrid battery

10 years / 150,000 miles.

## Powertrain

5 years / 60,000 miles.

# Service

Book online.
"""


def test_split_sections_builds_heading_paths():
    assert split_sections(DOC) == [
        (None, "Intro before any heading."),
        ("Warranty", "All vehicles include coverage."),
        ("Warranty > Hybrid battery", "10 years / 150,000 miles."),
        ("Warranty > Powertrain", "5 years / 60,000 miles."),
        ("Service", "Book online."),
    ]


def test_heading_without_body_stays_in_path():
    text = "# 2. Model Lineup\n\n## SUVs\n\nRAV4 | Compact SUV"
    assert split_sections(text) == [("2. Model Lineup > SUVs", "RAV4 | Compact SUV")]


def test_headings_inside_code_fences_are_ignored():
    text = "# Setup\n\n```\n# not a heading\n```\nDone."
    [(path, body)] = split_sections(text)
    assert path == "Setup" and "# not a heading" in body


def test_chunks_never_span_sections():
    chunks = chunk_document(DOC, headings=True)
    assert [(c.section, c.content) for c in chunks][2] == (
        "Warranty > Hybrid battery",
        "10 years / 150,000 miles.",
    )
    assert all("Book online" not in c.content for c in chunks if c.section != "Service")


def test_long_section_splits_and_keeps_path_within_budget():
    body = "\n\n".join(f"Paragraph {i}. " + "detail " * 40 for i in range(30))
    chunks = chunk_document(f"# Pricing\n\n## Current offers\n\n{body}", headings=True, size=600, overlap=100)
    assert len(chunks) > 3
    assert {c.section for c in chunks} == {"Pricing > Current offers"}
    # Section path + blank line + content must fit the size limit.
    assert all(len(c.section) + 2 + len(c.content) <= 600 for c in chunks)


def test_without_headings_hash_lines_are_plain_text():
    chunks = chunk_document("# looks like a heading\nbut this is a PDF page", headings=False)
    assert [(c.section, c.content) for c in chunks] == [
        (None, "# looks like a heading\nbut this is a PDF page")
    ]


def test_docx_chunks_carry_sections():
    [section], _ = extract("docx", make_docx())
    chunks = chunk_document(section.text, headings=True)
    assert chunks[0].section == "Warranty"
    assert "Corolla | $22,000" in chunks[0].content
