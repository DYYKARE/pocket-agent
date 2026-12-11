# Architecture

`pocket-agent` is a single-process CLI application. It talks to a local model server over HTTP: Ollama by default, or any OpenAI-compatible server such as LM Studio or llama.cpp. Each agent's state is stored in files under `POCKET_AGENT_HOME` (default `~/.pocket-agent`). The `app` and `web` commands add a small HTTP server of their own, bound to `127.0.0.1`. The double-click apps are the same Python code packaged with PyInstaller, running `desktop.py`.

## Components

| Component | Module | Responsibility |
|---|---|---|
| CLI | `cli.py` | Typer app; parses commands, loads the agent config, connects `llm.py` to the agent's server, checks the models, wires the other components together |
| Wizard | `wizard.py` | Builds an `AgentConfig` from prompts or command-line options; downloads missing models |
| Chat loop | `chat.py` | Interactive prompt, slash commands, change detection at startup |
| Web UI | `web.py` | `ThreadingHTTPServer` on `127.0.0.1`: Host check, per-start token, CSP, NDJSON answer stream; page, script and style are embedded strings |
| App server | `app.py` | The app: setup API (hardware report, server status, model downloads, folder check, agent creation) and chat with any agent. One `AppState` keeps the loaded agents, each with a lock; built on `web.py`'s `SecureHandler` |
| App page | `static/app.html`, `app.js`, `app.css` | Plain JavaScript, no build step and no libraries. Setup steps, sidebar, chat, settings. Builds the page with `textContent` only, never `innerHTML` |
| Hardware check | `hardware.py` | Reads memory, free disk, CPU and NVIDIA GPU with the standard library; `recommend()` picks a model from a fixed list; per-system Ollama install steps; `start_ollama()` |
| Folder window | `folder_picker.py` | tkinter's folder dialog, run as a separate process (macOS only allows windows on a program's main thread) |
| Desktop starter | `desktop.py` | Starts the app server in a thread, shows it in a pywebview window or the browser, `--self-test` / `--pick-folder` modes; the packaged apps' entry point |
| Evaluation | `evaluate.py` | Loads question files, runs retrieval (and optionally answers) per question, computes hit rate, MRR, not-found and answer accuracy |
| Sharing | `share.py` | `export` to zip and validated `import` (entry whitelist, no `..`/absolute paths/links, size cap, staging folder) |
| Configuration | `config.py` | `AgentConfig` dataclass, YAML load/save, name validation, templates, `ANSWER_RULES`, `SAFETY_RULES` |
| Ingestion | `ingest.py` | File discovery, chunking, embedding, ChromaDB writes, `index.json` bookkeeping |
| Readers | `readers.py` | Text extraction per file type. PDF via `pypdf` with optional OCR (`pytesseract` + `pypdfium2`), DOCX via `python-docx`, XLSX/PPTX/ODT/EPUB with `zipfile` + `xml.etree`, HTML, CSV/TSV and plain text |
| Keyword search | `search.py` | Tokenizer (accent stripping, light stemming, code-aware), BM25 index, reciprocal rank fusion |
| Agent | `agent.py` | Hybrid retrieval, relevance filtering, optional LLM reranking, keyword-index cache, context budgeting, prompt building, streaming answers, tool loop |
| LLM gateway | `llm.py` | Every model call: list, pull, embed (with task prefixes), chat, chat with tools. Sends each call to Ollama or to `openai_compat.py`, depending on `connect()`, or, per thread, `using()` (the app serves agents on different servers at the same time) |
| OpenAI-compatible client | `openai_compat.py` | `urllib` client for `/v1/models`, `/v1/embeddings`, `/v1/chat/completions` (SSE streaming, tool calls); converts Ollama-style tool messages to OpenAI ones |
| Safety | `safety.py` | Permission levels, path sandbox, `Guard`, JSONL action log |
| Tools | `tools/` | `Tool` interface, `search_files`, `read_file`, `write_note`, `append_to_file`, `run_tool` dispatcher |
| Diagnostics | `doctor.py` | Checks Python, the model server, models, OCR and every agent (each against its own server); prints fixes |
| Terminal UI | `ui.py` | Shared `rich` console, progress bars, `AnswerPrinter` (spinner and live markdown, or plain text when not a TTY) |

## Ingestion flow

```mermaid
flowchart LR
    A[Folder] --> B[iter_files<br/>skip hidden, binary,<br/>too big, escaping symlinks]
    B --> C{mtime + size<br/>unchanged?}
    C -- yes --> K[keep]
    C -- no --> D{sha256<br/>unchanged?}
    D -- yes --> K
    D -- no --> E[read_file<br/>pdf + OCR / docx / xlsx / pptx /<br/>odt / epub / html / csv / text]
    E --> F[chunk_document<br/>sections → paragraphs]
    F --> G[embed via Ollama<br/>path › section + text]
    G --> H[(ChromaDB<br/>collection 'chunks')]
    H --> I[index.json]
```

1. `iter_files` walks the folder with `os.walk`, pruning hidden directories, and applies `skip_reason`.
2. Each file is compared with `index.json`. The mtime/size check is cheap; the SHA-256 check avoids re-embedding files that were only touched.
3. `read_file` (in `readers.py`) returns `(page, text)` pairs.
   - PDFs and PowerPoint files give one pair per page or slide. A PDF page with no text layer goes through OCR when `ocr_available()` says it's installed.
   - Word, ODT, HTML and EPUB headings become markdown headings, and so do spreadsheet sheet names and slide titles.
   - CSV and spreadsheet rows become `column: value | …` lines, grouped 10 per paragraph.
   - Zip-based formats refuse members over 200 MB unpacked.
4. `chunk_document` splits markdown-like files at headings (`split_sections`), then packs whole paragraphs into chunks of about `chunk_size` tokens (`pack_paragraphs`). Only paragraphs larger than a chunk are cut by words, with overlap.
5. Each chunk is embedded as `"<path> › <section>\n\n<text>"`. Only the text is stored as the document; `source`, `page` and `section` go into the metadata. Embeddings are sent in batches of 32.
6. Deleted files have their chunks removed. If the settings fingerprint (`INDEX_VERSION`, `embed_model`, `chunk_size`, `chunk_overlap`) differs from the one in `index.json`, the collection is emptied and every file is embedded again.

A file that fails to parse is reported in `IngestResult.failed`; its previous chunks are kept and the run continues. A file that yields no text is reported in `IngestResult.empty`. A PDF of that kind is marked `no_text` in `index.json`, together with whether OCR was available, so the first `update` after OCR is installed reads it again.

## Question-answering flow

```mermaid
flowchart TD
    Q[Question] --> V[Vector search<br/>top_k × 3, query = previous + current question]
    Q --> W[BM25 keyword search<br/>top_k × 3]
    V --> R[Relevance filter<br/>distance ≤ min max_distance, best + 0.2]
    W --> S[Relevance filter<br/>IDF-weighted coverage ≥ 0.5]
    R --> F[Reciprocal rank fusion]
    S --> F
    F --> RR{rerank?}
    RR -- yes --> L[Chat model orders the top 12<br/>JSON id list; failure keeps the order]
    RR -- no --> T
    L --> T[top_k, trimmed to context_window − 1536 tokens]
    T --> N{any passage?}
    N -- no, tools off --> X["I couldn't find this in your files."]
    N -- yes --> P[Prompt: system prompt + ANSWER_RULES + SAFETY_RULES,<br/>history, numbered document tags]
    P --> M[Chat, streamed<br/>num_ctx, temperature]
    M --> O[Answer + numbered sources]
```

- The keyword index is built lazily from `collection.get()` on the first question and cached on the `Agent` until `refresh()` (called after `/update` or `ask --update`). It is also saved to `keywords.json`, with a stamp of `index.json`'s size and mtime and the chunk count. A new process whose stamp matches loads the saved word counts instead of reading and tokenizing every chunk: about 0.24 s instead of 3.6 s for 20,000 chunks.
- Passages get one number per unique source label (`path, page N › section`), so `[N]` in the answer matches line N of the printed sources.
- Conversation history keeps the last 3 exchanges and is counted against the context budget.

## Tool loop

When `tools: true` and the model supports tool calling, `Agent._ask_with_tools` replaces the streaming call:

1. The model receives only the tool schemas allowed by the agent's permission level (`tools_for`).
2. Each returned tool call goes to `run_tool`, which calls the tool function. The function asks `Guard.check` for a sandboxed path before touching the file system.
3. Tool results are wrapped in `<document source="tool:...">` tags and appended as `role: tool` messages.
4. The loop ends when the model answers without tool calls, or after 5 rounds.

If the server rejects the request with an error mentioning tools, `llm.ToolsNotSupported` is raised. The agent sets `tools_supported = False` and falls back to plain retrieval for the rest of the session.

## App flow

```mermaid
flowchart LR
    W[Window or browser] -- "GET / (token in page)" --> S[app.py on 127.0.0.1:8766]
    W -- "POST /api/... + X-Token" --> S
    S --> H[hardware.py<br/>specs, recommendation]
    S --> L[llm.py<br/>status, pull]
    S --> F[folder_picker.py<br/>separate process]
    S --> I[ingest.py<br/>create, update]
    S --> A[agent.py<br/>answers, one lock per agent]
```

1. `desktop.py` (or `pocket-agent app`) creates the server; a new random token is put into the page each start.
2. The page asks `/api/state`. With no agents it starts the setup steps, which call `/api/system`, `/api/server`, `/api/pull`, `/api/check-folder` and finally `/api/agents/create`, which saves `agent.yaml` and streams indexing progress.
3. Chat calls `/api/agents/NAME/ask`. The agent is loaded once and kept in `AppState.running`; its lock lets one question run at a time per agent while other agents answer in parallel. Each request runs inside `llm.using(provider, base_url)`, so agents on different servers don't interfere.
4. Changing settings saves `agent.yaml` and drops the loaded agent, so the next question uses the new settings.

The server is the security boundary: it only listens on `127.0.0.1`, rejects other `Host` headers (DNS rebinding), requires the token on every POST (other web pages can't read it), checks every input (model names by pattern, numbers by range, deletion needs the agent's name), and never runs tools that change files.

## Safety layer

```mermaid
flowchart LR
    T[Tool call] --> P{has_permission?}
    P -- no --> D[deny + log]
    P -- yes --> S{resolve_in_sandbox<br/>no '..', inside folder,<br/>no escaping symlink,<br/>no hidden part}
    S -- no --> D
    S -- yes --> C{required == modify?}
    C -- yes --> U{user confirms?}
    U -- no --> D
    U -- yes --> A[allow + log]
    C -- no --> A
```

Every decision is appended to `actions.log` as one JSON object per line. Unknown tool names (for example a `delete_file` invented by the model) are denied and logged by `run_tool`.

The confirmation function is set per front end. In `chat` and `ask` it is `AnswerPrinter.confirm`, which pauses the spinner, asks, and answers no when stdin isn't a terminal. In `web` and `app` it is `deny_modify`, which always answers no. `append_to_file` checks that the file exists and is plain text before asking, so the user is only asked about a change that can happen.

## Persistence

| Path (under `POCKET_AGENT_HOME/agents/<name>/`) | Written by | Contents |
|---|---|---|
| `agent.yaml` | `config.save_config` | Serialized `AgentConfig` |
| `db/` | ChromaDB | Persistent collection `chunks` (cosine space, no Chroma embedding function, telemetry disabled) |
| `index.json` | `ingest.save_index` | `{"settings": fingerprint, "files": {path: {mtime, size, sha256[, no_text, ocr]}}}` |
| `keywords.json` | `Agent._write_keyword_cache` | Stamp, chunk ids, texts, metadata and per-chunk word counts; safe to delete |
| `actions.log` | `safety.write_log` | JSONL: `time`, `tool`, `path`, `result`, `reason` |

The user's document folder is only ever read, with two exceptions: `write_note` under `write` permission, which creates new `.md` files, and `append_to_file` under `modify` permission, which appends to an existing text file after the user confirms.
