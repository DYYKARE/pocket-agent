import os

import docx

from pocket_agent import ingest
from pocket_agent.ingest import chunk_text, iter_files, read_file

from .conftest import fake_embed, make_pdf

MB = 1024 * 1024


# --- finding files -----------------------------------------------------------


def test_iter_files_finds_supported_files(docs):
    found = [p.relative_to(docs).as_posix() for p in iter_files(docs, MB)]
    assert found == ["france.md", "sub/pets.txt"]


def test_iter_files_skips_hidden_binary_big_and_unsupported(docs):
    (docs / ".secret.md").write_text("hidden")
    (docs / ".git").mkdir()
    (docs / ".git" / "notes.md").write_text("inside a hidden folder")
    (docs / "image.png").write_bytes(b"\x89PNG")
    (docs / "fake.txt").write_bytes(b"abc\x00def")  # binary pretending to be text
    (docs / "huge.txt").write_text("x" * 2000)
    found = {p.name for p in iter_files(docs, max_bytes=1000)}
    assert found == {"france.md", "pets.txt"}


def test_iter_files_skips_symlinks_that_escape(docs, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("private stuff")
    os.symlink(outside, docs / "link.md")
    found = {p.name for p in iter_files(docs, MB)}
    assert "link.md" not in found


# --- reading files -----------------------------------------------------------


def test_read_text_file(docs):
    assert read_file(docs / "france.md") == [(None, docs.joinpath("france.md").read_text())]


def test_read_docx(tmp_path):
    path = tmp_path / "letter.docx"
    document = docx.Document()
    document.add_paragraph("Hello from Word")
    document.add_paragraph("Second paragraph")
    document.save(path)
    assert read_file(path) == [(None, "Hello from Word\nSecond paragraph")]


def test_read_pdf_keeps_page_numbers(tmp_path):
    path = tmp_path / "manual.pdf"
    make_pdf(path, ["First page text", "Second page text"])
    pages = read_file(path)
    assert [p for p, _ in pages] == [1, 2]
    assert "Second page text" in pages[1][1]


# --- chunking ----------------------------------------------------------------


def test_chunk_short_text_is_one_chunk():
    assert chunk_text("one two three", 800, 80) == ["one two three"]


def test_chunk_empty_text():
    assert chunk_text("   \n ", 800, 80) == []


def test_chunks_have_overlap_and_cover_everything():
    words = [f"w{i}" for i in range(100)]
    # 20 tokens ~ 15 words per chunk, 4 tokens ~ 3 words overlap
    chunks = chunk_text(" ".join(words), chunk_tokens=20, overlap_tokens=4)
    assert all(len(c.split()) <= 15 for c in chunks)
    assert chunks[0].split()[-3:] == chunks[1].split()[:3]  # overlap
    covered = {w for c in chunks for w in c.split()}
    assert covered == set(words)


# --- full ingest -------------------------------------------------------------


def test_ingest_adds_then_skips_unchanged(config):
    first = ingest.ingest(config, embed_fn=fake_embed)
    assert sorted(first.added) == ["france.md", "sub/pets.txt"]
    assert ingest.open_collection(config).count() == 2

    second = ingest.ingest(config, embed_fn=fake_embed)
    assert second.added == [] and second.updated == []
    assert second.unchanged == 2


def test_ingest_only_reembeds_changed_files(config, docs):
    ingest.ingest(config, embed_fn=fake_embed)
    calls = []

    def counting_embed(texts):
        calls.append(texts)
        return fake_embed(texts)

    (docs / "france.md").write_text("Paris is big. Lyon is smaller.")
    result = ingest.ingest(config, embed_fn=counting_embed)
    assert result.updated == ["france.md"]
    assert len(calls) == 1 and "Lyon" in calls[0][0]


def test_touched_but_same_content_is_not_reembedded(config, docs):
    ingest.ingest(config, embed_fn=fake_embed)
    path = docs / "france.md"
    os.utime(path, (1, 1))  # change modification time only

    def failing_embed(texts):
        raise AssertionError("should not embed again")

    result = ingest.ingest(config, embed_fn=failing_embed)
    assert result.unchanged == 2


def test_ingest_removes_deleted_files(config, docs):
    ingest.ingest(config, embed_fn=fake_embed)
    (docs / "sub" / "pets.txt").unlink()
    result = ingest.ingest(config, embed_fn=fake_embed)
    assert result.removed == ["sub/pets.txt"]
    assert ingest.open_collection(config).count() == 1


def test_broken_file_does_not_stop_ingest(config, docs):
    (docs / "broken.pdf").write_bytes(b"%PDF-1.4 this is not really a pdf")
    result = ingest.ingest(config, embed_fn=fake_embed)
    assert "broken.pdf" in result.failed
    assert sorted(result.added) == ["france.md", "sub/pets.txt"]


def test_example_folder_ingests(tmp_path):
    from pathlib import Path

    from pocket_agent.config import AgentConfig

    examples = Path(__file__).parent.parent / "examples" / "sample-docs"
    config = AgentConfig(name="demo", folder=str(examples), model="m")
    result = ingest.ingest(config, embed_fn=fake_embed)
    assert len(result.added) == 3 and not result.failed
