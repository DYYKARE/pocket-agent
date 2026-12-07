"""Read the files in a folder, cut them into chunks, embed and store them.

The steps:
  1. iter_files()  - find the files we can read (skip hidden, binary, huge files)
  2. read_file()   - get the text out of .txt / .md / .pdf / .docx
  3. chunk_text()  - cut long text into overlapping pieces
  4. ingest()      - embed the pieces with Ollama and save them in ChromaDB,
                     but only for files that are new or have changed
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from . import llm
from .config import AgentConfig
from .safety import is_inside

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}

# Rough rule of thumb: 1 token is about 0.75 English words.
WORDS_PER_TOKEN = 0.75

# A function that turns a list of texts into a list of vectors.
EmbedFn = Callable[[list[str]], list[list[float]]]

# ---------------------------------------------------------------------------
# 1. Finding files
# ---------------------------------------------------------------------------


def iter_files(folder: Path, max_bytes: int) -> Iterator[Path]:
    """Yield every readable file in `folder` (and its subfolders).

    Skipped: hidden files/folders (names starting with '.'), unsupported
    types, files bigger than `max_bytes`, text files that look binary,
    and symlinks pointing outside the folder.
    """
    folder = Path(folder).resolve()
    for current, dirnames, filenames in os.walk(folder):
        # Editing `dirnames` in place tells os.walk not to go into hidden folders.
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for filename in sorted(filenames):
            path = Path(current) / filename
            if skip_reason(folder, path, max_bytes) is None:
                yield path


def skip_reason(folder: Path, path: Path, max_bytes: int) -> str | None:
    """Why we would skip this file, or None if it's fine to read."""
    if path.name.startswith("."):
        return "hidden"
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return "unsupported type"
    if not is_inside(folder, path):
        return "outside the folder (symlink)"
    if not path.is_file():
        return "not a file"
    if path.stat().st_size > max_bytes:
        return "too big"
    if path.suffix.lower() in {".txt", ".md"} and looks_binary(path):
        return "binary"
    return None


def looks_binary(path: Path) -> bool:
    """A text file should not contain NUL bytes in its first few KB."""
    with open(path, "rb") as f:
        return b"\x00" in f.read(4096)


# ---------------------------------------------------------------------------
# 2. Reading files
# ---------------------------------------------------------------------------


def read_file(path: Path) -> list[tuple[int | None, str]]:
    """Return the text of a file as a list of (page_number, text).

    PDFs give one entry per page (pages counted from 1).
    Other files give a single entry with page_number None.
    """
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return [(None, path.read_text(encoding="utf-8", errors="replace"))]
    if suffix == ".pdf":
        from pypdf import PdfReader  # imported here so startup stays fast

        reader = PdfReader(path)
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if suffix == ".docx":
        import docx

        document = docx.Document(str(path))
        return [(None, "\n".join(p.text for p in document.paragraphs))]
    raise ValueError(f"Unsupported file type: {path.suffix}")


# ---------------------------------------------------------------------------
# 3. Chunking
# ---------------------------------------------------------------------------


def chunk_text(text: str, chunk_tokens: int = 800, overlap_tokens: int = 80) -> list[str]:
    """Cut text into pieces of about `chunk_tokens` tokens.

    Neighbouring pieces share `overlap_tokens` tokens, so a sentence that
    falls on a border still appears whole in at least one piece.
    We count words (not real tokens) to keep it simple.
    """
    words = text.split()
    if not words:
        return []
    size = max(1, int(chunk_tokens * WORDS_PER_TOKEN))
    overlap = int(overlap_tokens * WORDS_PER_TOKEN)
    step = max(1, size - overlap)
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return chunks


# ---------------------------------------------------------------------------
# 4. The vector store (ChromaDB) and the index of ingested files
# ---------------------------------------------------------------------------


def open_collection(config: AgentConfig):
    """Open (or create) this agent's ChromaDB collection."""
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=str(config.home / "db"),
        settings=Settings(anonymized_telemetry=False),  # stay fully offline
    )
    # embedding_function=None: we always give Chroma our own Ollama vectors.
    return client.get_or_create_collection(
        name="chunks",
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )


def load_index(config: AgentConfig) -> dict:
    """index.json remembers each ingested file: {path: {mtime, size, sha256}}"""
    path = config.home / "index.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_index(config: AgentConfig, index: dict) -> None:
    config.home.mkdir(parents=True, exist_ok=True)
    (config.home / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Putting it together
# ---------------------------------------------------------------------------


@dataclass
class IngestResult:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    unchanged: int = 0
    failed: dict[str, str] = field(default_factory=dict)  # path -> error message

    def summary(self) -> str:
        text = (
            f"{len(self.added)} added, {len(self.updated)} updated, "
            f"{len(self.removed)} removed, {self.unchanged} unchanged"
        )
        if self.failed:
            text += f", {len(self.failed)} failed"
        return text


def ingest(
    config: AgentConfig,
    embed_fn: EmbedFn | None = None,
    on_progress: Callable[[str, int, int], None] | None = None,
) -> IngestResult:
    """Bring the agent's database up to date with its folder.

    Only new or changed files are embedded again; chunks of deleted files
    are removed. `on_progress(file, done, total)` is called after each file
    (the CLI uses it for the progress bar).
    """
    if embed_fn is None:

        def embed_fn(texts):
            return llm.embed(texts, config.embed_model)

    folder = config.folder_path.resolve()
    if not folder.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder}")

    collection = open_collection(config)
    old_index = load_index(config)
    new_index: dict = {}
    result = IngestResult()

    files = list(iter_files(folder, int(config.max_file_mb * 1024 * 1024)))
    for done, path in enumerate(files, start=1):
        rel = path.relative_to(folder).as_posix()  # e.g. "notes/week1.md"
        stat = path.stat()
        old = old_index.get(rel)

        # Quick check first: same size and modification time -> unchanged.
        if old and old["mtime"] == stat.st_mtime and old["size"] == stat.st_size:
            new_index[rel] = old
            result.unchanged += 1
        else:
            digest = file_hash(path)
            if old and old["sha256"] == digest:
                # Touched but the content is the same: no need to re-embed.
                result.unchanged += 1
            else:
                try:
                    _embed_file(collection, path, rel, config, embed_fn)
                except Exception as error:  # a broken PDF should not stop everything
                    result.failed[rel] = str(error)
                    if old:
                        new_index[rel] = old  # keep the old chunks for now
                    if on_progress:
                        on_progress(rel, done, len(files))
                    continue
                (result.updated if old else result.added).append(rel)
            new_index[rel] = {"mtime": stat.st_mtime, "size": stat.st_size, "sha256": digest}

        if on_progress:
            on_progress(rel, done, len(files))

    # Files that were ingested before but are gone now.
    for rel in old_index:
        if rel not in new_index:
            collection.delete(where={"source": rel})
            result.removed.append(rel)

    save_index(config, new_index)
    return result


def _embed_file(collection, path: Path, rel: str, config: AgentConfig, embed_fn: EmbedFn):
    """Replace all chunks of one file in the database."""
    ids, texts, metadatas = [], [], []
    for page, text in read_file(path):
        for i, chunk in enumerate(chunk_text(text, config.chunk_size, config.chunk_overlap)):
            ids.append(f"{rel}::p{page or 0}::{i}")
            texts.append(chunk)
            # ChromaDB metadata can't be None, so 0 means "no page number".
            metadatas.append({"source": rel, "page": page or 0})

    collection.delete(where={"source": rel})  # remove the old version first
    if not texts:
        return
    batch = 32  # embed a few chunks at a time
    for start in range(0, len(texts), batch):
        end = start + batch
        collection.add(
            ids=ids[start:end],
            documents=texts[start:end],
            metadatas=metadatas[start:end],
            embeddings=embed_fn(texts[start:end]),
        )
