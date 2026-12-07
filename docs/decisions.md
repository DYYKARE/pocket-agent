# Technical decisions

## Local-only stack: Ollama + ChromaDB

**Decision:** all inference goes through a local Ollama server, and vectors live in an embedded ChromaDB `PersistentClient` per agent.

**Why:** the project's premise is that documents never leave the machine. Ollama provides chat, embeddings, tool calling and model downloads behind one HTTP API. Embedded ChromaDB needs no separate service. Chroma telemetry is turned off explicitly (`anonymized_telemetry=False`).

**Trade-off:** only Ollama is supported. Other local runtimes (LM Studio, llama.cpp server) are listed in `TODO.md` as a later idea.

## One gateway module for Ollama

**Decision:** `llm.py` is the only module importing `ollama`. `Agent` and `ingest()` accept `embed_fn`, `chat_fn` and `tool_chat_fn` parameters that default to the real calls.

**Why:** it keeps model access in one place and makes the full pipeline, including CLI commands, testable with deterministic fakes and no server.

## Bring-your-own embeddings in Chroma

**Decision:** collections are created with `embedding_function=None`, and vectors are always supplied by pocket-agent.

**Why:** Chroma's default embedding function would download an ONNX model on first use, which breaks the offline promise and would mix two embedding spaces. It also allows the task prefixes that `nomic-embed-text` (`search_document:` / `search_query:`) and `mxbai-embed-large` expect.

## Structure-aware chunking

**Decision:** split at markdown headings (including converted Word and HTML headings), then pack whole paragraphs. Only oversized paragraphs are cut by words.

**Why:** a fixed word window splits tables, lists and procedures mid-step, and loses the section context. Keeping the section path in metadata and in the embedded text helps retrieval ("descaling" matches the *Descaling* section) and gives readable citations.

**Trade-off:** chunk sizes vary. Plain text and PDFs with no blank-line paragraphs fall back to word windows.

## Word counts instead of a tokenizer

**Decision:** sizes are counted in words, using `WORDS_PER_TOKEN = 0.75`.

**Why:** a real tokenizer would be model-specific and add a dependency. The numbers are only used for chunk sizing and context budgeting, where an approximation is enough. `RESERVED_TOKENS = 1536` leaves headroom for the error.

## Hybrid retrieval with a standard-library BM25

**Decision:** every question runs a vector search and a BM25 keyword search, merged with reciprocal rank fusion (`k = 60`). BM25 is implemented in `search.py`, not taken from a library.

**Why:**
- Small local embedding models are weak at exact tokens such as part numbers, error codes (`E-17`) and names. BM25 catches these.
- Reciprocal rank fusion merges the two lists without calibrating BM25 scores against cosine distances.
- The implementation is about 60 lines, so it doesn't justify a dependency.

**Trade-off:** the BM25 index is built in memory from `collection.get()` on the first question of each session. For very large folders this adds startup cost and memory. The tokenizer's stemmer is a small English suffix stripper, and the stopword list covers only English and Greek.

## Two-sided relevance gate and a hard "not found"

**Decision:**
- A vector hit is relevant only if `distance ≤ min(max_distance, best_distance + 0.2)`.
- A keyword hit is relevant only if it covers at least half of the question's IDF-weighted terms.
- If nothing passes and tools are off, the agent returns `I couldn't find this in your files.` without calling the model.

**Why:** small models answer from irrelevant context with confidence. Not calling the model at all is the only reliable way to prevent a made-up answer. The relative margin drops loosely related passages when a clearly better one exists.

**Trade-off:** the defaults (`0.7`, `0.2`, `0.5`) are heuristics and haven't been tuned against real `nomic-embed-text` runs. `max_distance` is configurable per agent, and `/sources` exposes the scores for tuning.

## Explicit `num_ctx`

**Decision:** every chat request sends `options={"num_ctx": context_window, "temperature": temperature}`, and retrieved passages are trimmed to fit.

**Why:** Ollama's default context window can be smaller than the prompt. The prompt then gets cut from the start, which is where the documents are, and the model answers without its context and without any error.

## Incremental indexing with a settings fingerprint

**Decision:** files are re-embedded only when their SHA-256 changes (checked after a cheap mtime/size comparison). `index.json` stores a fingerprint of `INDEX_VERSION`, `embed_model`, `chunk_size` and `chunk_overlap`; a mismatch rebuilds the whole collection.

**Why:** embedding is the slow step. Vectors from different models or chunkings can't share a collection, so a full rebuild is the only correct reaction to those changes. `INDEX_VERSION` lets code changes to chunking trigger the same rebuild.

## Safety as layered, default-deny policy

**Decisions:**
- Permission levels `read < write < modify`, `read` by default, and no delete permission at all.
- Defence in depth: the model is only offered tools its level allows (`tools_for`), *and* every tool calls `Guard.check`, *and* `run_tool` denies unknown tool names.
- The sandbox refuses `..` even when the path would resolve inside the folder, follows symlinks before the containment check, and blocks hidden path parts (`.git`, `.ssh`).
- `write_note` never overwrites. Changing existing files needs `modify`, which asks for confirmation on every action.
- Every decision, allowed or denied, is logged as JSONL.

**Why:** prompt injection can't be fully prevented in the prompt. The `<document>` wrapping and `SAFETY_RULES` reduce the risk, and the policy layer makes a fooled model harmless. `tests/test_tools.py::test_injected_instructions_cannot_write_or_escape` drives a fake model through the injection document and asserts that every attempt is denied.

**Trade-off:** no built-in tool uses `modify` yet; the confirmation path exists for future tools.

## Data stays in tags, tags get escaped

**Decision:** retrieved chunks and tool results are wrapped in `<document ...>` tags. Any `<document` or `</document` inside them is escaped, and attribute values (file names, headings) are entity-escaped.

**Why:** without escaping, a document could close the tag early and inject text that looks like a user turn.

## Non-streaming tool rounds

**Decision:** tool-calling rounds use non-streaming requests; the final answer is emitted in one piece. Plain retrieval answers stream.

**Why:** parsing tool calls out of a stream adds complexity for little gain, since tool-mode answers come after several model round trips anyway.

## CLI ergonomics

- **Typer + rich:** typed options and help for free; `rich` gives prompts, progress bars and live markdown. `AnswerPrinter` switches to plain text when stdout isn't a terminal, so `ask` output stays clean in scripts.
- **Lazy imports:** `chromadb`, `pypdf` and `python-docx` are imported inside the functions that need them, so commands like `list`, `log` and `--help` start quickly.
- **Interactive vs scripted:** model downloads and "re-index now?" prompts are offered only when stdin is a TTY. Otherwise the command prints the fix and exits with code 1.
- **Agent names are folder names:** they are restricted to `^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$`, and `delete_agent` checks that the target is directly inside the agents directory before calling `rmtree`.
- **The wizard refuses the home directory or a drive root** as the document folder, because indexing either is slow and exposes too much.
