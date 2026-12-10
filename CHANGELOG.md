# Changelog

## 0.1.0 (unreleased)

First release, published on PyPI as `pocketagent` (the command is `pocket-agent`).

### Agents
- `pocket-agent new`: a wizard, or fully from options with `--yes`. It downloads missing Ollama models.
- Templates: `qa`, `notes`, `manual`, `clinic`, or your own instructions.
- `chat` (live markdown, `/sources`, `/reset`, `/update`), `ask` (plain text when piped), `web` (local browser UI).
- `update` with `--watch`; `chat` and `ask --update` notice changed files.
- `export` / `import` to move an agent, with its index, to another computer.
- `eval` to score retrieval (hit rate, MRR, not-found) against questions with known answers.
- `doctor`, `list`, `log`, `delete`, `version`.

### Retrieval
- Chunks follow headings and paragraphs; citations show file, page and section.
- Hybrid search: embeddings plus BM25 keywords, merged with reciprocal rank fusion. The keyword index is saved for fast startup.
- Relevance gates: if nothing relevant is found, the agent says so without calling the model.
- Optional reranking by the chat model (`rerank: true`).
- Stopwords for English, Greek, German, French, Spanish and Italian.

### Files
- PDF, DOCX, XLSX, PPTX, ODT, EPUB, HTML, CSV/TSV, Markdown and other text files.
- Optional OCR for scanned PDFs: `pip install "pocketagent[ocr]"` plus Tesseract.
- Files without text are reported after indexing.

### Models
- Ollama (default), or any OpenAI-compatible server such as LM Studio or llama.cpp (`--provider openai --base-url ...`).

### Safety
- Read-only by default; permission levels `read` < `write` < `modify`; no delete.
- Tools are sandboxed to the agent's folder, and every call is logged to `actions.log`.
- `append_to_file` (`modify`) asks before every change; scripts and the web UI always refuse.
- Document text is passed as escaped data with rules against following instructions in it.
- The web UI listens on 127.0.0.1 only, checks the Host header, requires a per-start token, and sends a strict Content-Security-Policy.
