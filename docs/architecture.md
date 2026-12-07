# Architecture

`pocket-agent` is a single-process CLI application. It has no server of its own: it talks to a local Ollama server over HTTP and stores each agent's state in files under `POCKET_AGENT_HOME` (default `~/.pocket-agent`).

## Components

| Component | Module | Responsibility |
|---|---|---|
| CLI | `cli.py` | Typer app; parses commands, loads the agent config, checks Ollama, wires the other components together |
| Wizard | `wizard.py` | Builds an `AgentConfig` from prompts or command-line options; downloads missing models |
| Chat loop | `chat.py` | Interactive prompt, slash commands, change detection at startup |
| Configuration | `config.py` | `AgentConfig` dataclass, YAML load/save, name validation, templates, `ANSWER_RULES`, `SAFETY_RULES` |
| Ingestion | `ingest.py` | File discovery, text extraction, chunking, embedding, ChromaDB writes, `index.json` bookkeeping |
| Keyword search | `search.py` | Tokenizer (accent stripping, light stemming, code-aware), BM25 index, reciprocal rank fusion |
| Agent | `agent.py` | Hybrid retrieval, relevance filtering, context budgeting, prompt building, streaming answers, tool loop |
| LLM gateway | `llm.py` | The only module that imports `ollama`: list, pull, embed (with task prefixes), chat, chat with tools |
| Safety | `safety.py` | Permission levels, path sandbox, `Guard`, JSONL action log |
| Tools | `tools/` | `Tool` interface, `search_files`, `read_file`, `write_note`, `run_tool` dispatcher |
| Diagnostics | `doctor.py` | Checks Python, Ollama, models and every agent; prints fixes |
| Terminal UI | `ui.py` | Shared `rich` console, progress bars, `AnswerPrinter` (spinner and live markdown, or plain text when not a TTY) |

## Ingestion flow

```mermaid
flowchart LR
    A[Folder] --> B[iter_files<br/>skip hidden, binary,<br/>too big, escaping symlinks]
    B --> C{mtime + size<br/>unchanged?}
    C -- yes --> K[keep]
    C -- no --> D{sha256<br/>unchanged?}
    D -- yes --> K
    D -- no --> E[read_file<br/>pdf / docx / html / csv / text]
    E --> F[chunk_document<br/>sections → paragraphs]
    F --> G[embed via Ollama<br/>path › section + text]
    G --> H[(ChromaDB<br/>collection 'chunks')]
    H --> I[index.json]
```

1. `iter_files` walks the folder with `os.walk`, pruning hidden directories, and applies `skip_reason`.
2. Each file is compared with `index.json`. The mtime/size check is cheap; the SHA-256 check avoids re-embedding files that were only touched.
3. `read_file` returns `(page, text)` pairs. PDFs give one pair per page. Word and HTML headings are turned into markdown headings, and CSV rows become `column: value | …` lines grouped 10 per paragraph.
4. `chunk_document` splits markdown-like files at headings (`split_sections`), then packs whole paragraphs into chunks of about `chunk_size` tokens (`pack_paragraphs`). Only paragraphs larger than a chunk are cut by words, with overlap.
5. Each chunk is embedded as `"<path> › <section>\n\n<text>"`. Only the text is stored as the document; `source`, `page` and `section` go into the metadata. Embeddings are sent in batches of 32.
6. Deleted files have their chunks removed. If the settings fingerprint (`INDEX_VERSION`, `embed_model`, `chunk_size`, `chunk_overlap`) differs from the one in `index.json`, the collection is emptied and every file is embedded again.

A file that fails to parse is reported in `IngestResult.failed`; its previous chunks are kept and the run continues.

## Question-answering flow

```mermaid
flowchart TD
    Q[Question] --> V[Vector search<br/>top_k × 3, query = previous + current question]
    Q --> W[BM25 keyword search<br/>top_k × 3]
    V --> R[Relevance filter<br/>distance ≤ min max_distance, best + 0.2]
    W --> S[Relevance filter<br/>IDF-weighted coverage ≥ 0.5]
    R --> F[Reciprocal rank fusion]
    S --> F
    F --> T[top_k, trimmed to context_window − 1536 tokens]
    T --> N{any passage?}
    N -- no, tools off --> X["I couldn't find this in your files."]
    N -- yes --> P[Prompt: system prompt + ANSWER_RULES + SAFETY_RULES,<br/>history, numbered document tags]
    P --> M[Ollama chat, streamed<br/>num_ctx, temperature]
    M --> O[Answer + numbered sources]
```

- The keyword index is built lazily from `collection.get()` on the first question and cached on the `Agent` until `refresh()` (called after `/update` or `ask --update`).
- Passages get one number per unique source label (`path, page N › section`), so `[N]` in the answer matches line N of the printed sources.
- Conversation history keeps the last 3 exchanges and is counted against the context budget.

## Tool loop

When `tools: true` and the model supports tool calling, `Agent._ask_with_tools` replaces the streaming call:

1. The model receives only the tool schemas allowed by the agent's permission level (`tools_for`).
2. Each returned tool call goes to `run_tool`, which calls the tool function. The function asks `Guard.check` for a sandboxed path before touching the file system.
3. Tool results are wrapped in `<document source="tool:...">` tags and appended as `role: tool` messages.
4. The loop ends when the model answers without tool calls, or after 5 rounds.

If Ollama rejects the request with an error mentioning tools, `llm.ToolsNotSupported` is raised. The agent sets `tools_supported = False` and falls back to plain retrieval for the rest of the session.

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

## Persistence

| Path (under `POCKET_AGENT_HOME/agents/<name>/`) | Written by | Contents |
|---|---|---|
| `agent.yaml` | `config.save_config` | Serialized `AgentConfig` |
| `db/` | ChromaDB | Persistent collection `chunks` (cosine space, no Chroma embedding function, telemetry disabled) |
| `index.json` | `ingest.save_index` | `{"settings": fingerprint, "files": {path: {mtime, size, sha256}}}` |
| `actions.log` | `safety.write_log` | JSONL: `time`, `tool`, `path`, `result`, `reason` |

The user's document folder is only ever read, except by `write_note` under `write` permission, which creates new `.md` files.
