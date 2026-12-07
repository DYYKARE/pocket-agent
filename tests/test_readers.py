"""Tests for the file readers in readers.py.

The .xlsx/.pptx/.odt/.epub files in tests/data were made with the real
programs' libraries (openpyxl, python-pptx, odfpy, ebooklib), so these tests
check that our small standard-library readers understand real files.
"""

import zipfile
from pathlib import Path

import pytest

from pocket_agent import ingest, readers
from pocket_agent.ingest import chunk_document, iter_files

from .conftest import fake_embed, make_pdf

DATA = Path(__file__).parent / "data"


def test_xlsx_sheets_become_sections_with_labelled_rows():
    [(page, text)] = readers.read_file(DATA / "parts.xlsx")
    assert page is None
    assert "# Parts" in text and "# Contacts" in text
    assert "part: Pump A | price: 120 | in stock: TRUE" in text
    assert "part: Filter B | price: 15.5 | in stock: FALSE" in text
    assert "name: Maria | phone: 555-0101" in text
    # A cell under an empty header still gets a label.
    assert "column 4: lonely cell" in text


def test_pptx_slides_become_pages_with_title_headings():
    pages = readers.read_file(DATA / "briefing.pptx")
    assert [number for number, _ in pages] == [1, 2]
    assert pages[0][1].startswith("# Safety briefing")
    assert "Wear gloves at all times" in pages[0][1]
    assert "Replace filter every 500 hours" in pages[1][1]


def test_odt_headings_keep_their_level():
    [(_, text)] = readers.read_file(DATA / "rules.odt")
    assert text == (
        "# Engine room\n\nKeep the doors closed.\n\n"
        "## Fire safety\n\nExtinguishers are checked monthly."
    )


def test_epub_chapters_in_reading_order_without_the_contents_page():
    [(_, text)] = readers.read_file(DATA / "stories.epub")
    assert text.index("# The storm") < text.index("# The harbour")
    assert "They reached port at dawn." in text
    assert "Sea Stories" not in text  # the table-of-contents page is skipped


def test_spreadsheet_chunks_know_their_sheet():
    pieces = chunk_document(readers.read_file(DATA / "parts.xlsx"), ".xlsx", 500, 50)
    sections = {piece.section for piece in pieces}
    assert sections == {"Parts", "Contacts"}


def test_iter_files_finds_the_new_formats(tmp_path):
    for name in ["parts.xlsx", "briefing.pptx", "rules.odt", "stories.epub"]:
        (tmp_path / name).write_bytes((DATA / name).read_bytes())
    found = {p.name for p in iter_files(tmp_path, max_bytes=10_000_000)}
    assert found == {"parts.xlsx", "briefing.pptx", "rules.odt", "stories.epub"}


def test_ingest_new_formats(config, docs):
    for name in ["parts.xlsx", "briefing.pptx"]:
        (docs / name).write_bytes((DATA / name).read_bytes())
    result = ingest.ingest(config, embed_fn=fake_embed)
    assert not result.failed and not result.empty
    assert "parts.xlsx" in ingest.load_index(config)["files"]


def test_broken_zip_is_reported_not_crashing(config, docs):
    (docs / "broken.xlsx").write_bytes(b"PK\x03\x04 not really a zip")
    result = ingest.ingest(config, embed_fn=fake_embed)
    assert list(result.failed) == ["broken.xlsx"]


def test_huge_zip_member_is_refused(tmp_path, monkeypatch):
    path = tmp_path / "big.odt"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("content.xml", "<a>" + "x" * 5000 + "</a>")
    monkeypatch.setattr(readers, "MAX_MEMBER_BYTES", 1000)
    with pytest.raises(ValueError, match="too large"):
        readers.read_file(path)


def test_scanned_pdf_pages_use_ocr_when_available(tmp_path, monkeypatch):
    path = tmp_path / "scan.pdf"
    make_pdf(path, ["Typed page", ""])  # the second page has no text layer
    calls = []
    monkeypatch.setattr(readers, "ocr_available", lambda: True)
    monkeypatch.setattr(
        readers, "ocr_pdf_page", lambda p, index: calls.append(index) or "Scanned words"
    )
    pages = readers.read_file(path)
    assert pages == [(1, "Typed page"), (2, "Scanned words")]
    assert calls == [1]  # only the empty page was sent to OCR


def test_ocr_is_skipped_when_not_installed_or_turned_off(tmp_path, monkeypatch):
    path = tmp_path / "scan.pdf"
    make_pdf(path, [""])
    monkeypatch.setattr(readers, "ocr_pdf_page", lambda p, i: pytest.fail("OCR was called"))
    monkeypatch.setattr(readers, "ocr_available", lambda: False)
    assert readers.read_file(path) == [(1, "")]
    monkeypatch.setattr(readers, "ocr_available", lambda: True)
    assert readers.read_file(path, ocr=False) == [(1, "")]


def test_old_imports_from_ingest_still_work():
    assert ingest.read_file is readers.read_file
    assert ".xlsx" in ingest.SUPPORTED_EXTENSIONS


def test_scanned_pdfs_are_read_again_once_ocr_is_installed(config, docs, monkeypatch):
    make_pdf(docs / "scan.pdf", [""])
    monkeypatch.setattr(readers, "ocr_available", lambda: False)
    first = ingest.ingest(config, embed_fn=fake_embed)
    assert first.empty == ["scan.pdf"]
    assert ingest.ingest(config, embed_fn=fake_embed).empty == []  # no point retrying
    assert not ingest.scan_changes(config)

    # The user installs OCR: the scan (and only the scan) is read again.
    monkeypatch.setattr(readers, "ocr_available", lambda: True)
    monkeypatch.setattr(readers, "ocr_pdf_page", lambda path, index: "Pump pressure 3 bar")
    assert ingest.scan_changes(config).changed == ["scan.pdf"]
    second = ingest.ingest(config, embed_fn=fake_embed)
    assert second.updated == ["scan.pdf"] and second.empty == []
    assert ingest.ingest(config, embed_fn=fake_embed).updated == []
