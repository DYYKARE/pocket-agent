"""The built-in tools: search_files, read_file (read) and write_note (write)."""

from __future__ import annotations

from ..ingest import SUPPORTED_EXTENSIONS, iter_files
from ..ingest import read_file as extract_text
from .base import Tool, ToolContext

MAX_READ_CHARS = 6000  # don't flood a small model's memory with a huge file
MAX_SEARCH_RESULTS = 20


def search_files(ctx: ToolContext, query: str) -> str:
    """Find lines that contain all the words of `query` (case-insensitive)."""
    ctx.guard.check("search_files", ".", "read")
    words = query.lower().split()
    if not words:
        return "Please give some words to search for."

    folder = ctx.guard.folder
    max_bytes = int(ctx.config.max_file_mb * 1024 * 1024)
    matches = []
    for path in iter_files(folder, max_bytes):
        rel = path.relative_to(folder).as_posix()
        try:
            pages = extract_text(path)
        except Exception:
            continue  # skip files we can't read
        for page, text in pages:
            for line in text.splitlines():
                if all(word in line.lower() for word in words):
                    where = f"{rel} (page {page})" if page else rel
                    matches.append(f"{where}: {line.strip()[:200]}")
                    if len(matches) >= MAX_SEARCH_RESULTS:
                        return "\n".join(matches) + "\n(more results not shown)"
    return "\n".join(matches) if matches else f"No lines found containing: {query}"


def read_file(ctx: ToolContext, path: str) -> str:
    """Return the text of one file inside the folder."""
    safe_path = ctx.guard.check("read_file", path, "read")
    if not safe_path.is_file():
        return f"File not found: {path}"
    if safe_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return f"Can't read this type of file: {safe_path.suffix}"
    parts = []
    for page, text in extract_text(safe_path):
        parts.append(f"[page {page}]\n{text}" if page else text)
    text = "\n\n".join(parts)
    if len(text) > MAX_READ_CHARS:
        text = text[:MAX_READ_CHARS] + "\n... (file truncated)"
    return text


def write_note(ctx: ToolContext, filename: str, content: str) -> str:
    """Save a NEW markdown file inside the folder. Never overwrites."""
    if not filename.lower().endswith(".md"):
        filename += ".md"
    safe_path = ctx.guard.check("write_note", filename, "write")
    if safe_path.exists():
        # 'write' may only create files; changing existing ones needs 'modify'.
        return f"A file called {filename} already exists. Choose a different name."
    safe_path.parent.mkdir(parents=True, exist_ok=True)
    safe_path.write_text(content, encoding="utf-8")
    return f"Saved the note as {filename}"


SEARCH_FILES = Tool(
    name="search_files",
    description="Search all files in the folder for lines containing the given words.",
    permission="read",
    func=search_files,
    parameters={"query": "the words to look for"},
)

READ_FILE = Tool(
    name="read_file",
    description="Read the full text of one file in the folder.",
    permission="read",
    func=read_file,
    parameters={"path": "path of the file, relative to the folder, e.g. notes/week1.md"},
)

WRITE_NOTE = Tool(
    name="write_note",
    description="Save text (e.g. a summary) as a new markdown file in the folder.",
    permission="write",
    func=write_note,
    parameters={
        "filename": "name for the new file, e.g. summary.md",
        "content": "the text to save",
    },
)
