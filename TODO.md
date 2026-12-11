# TODO — Local AI Agent Builder (v0.1)

> Project name: **`pocket-agent`** (package `pocket_agent`). Note: `pocket-agent` is already taken on PyPI — pick a different PyPI name before publishing.

## Goal

An open-source Python tool that lets anyone create their own **local AI agent in a few steps**:
point it at a folder, answer a short setup wizard, and get a working agent that chats with
those files — running fully offline on **Ollama**, with **safe defaults** (no file is changed
or deleted without permission).

Starting point: my existing script `ask_my_files.py` (asks questions about my own files using Ollama).
Reuse its logic where possible instead of starting from scratch.

## Tech choices

- Python 3.10+
- Ollama (local models) via its HTTP API / `ollama` Python package
- CLI: `typer` + `rich` (nice terminal output)
- Embeddings + vector store: Ollama embedding model (e.g. `nomic-embed-text`) + `chromadb` (local, file-based)
- Config: one YAML file per agent
- Packaging: `pyproject.toml`, installable with `pip install .` (later `pipx install pocket-agent`)
- Tests: `pytest`
- License: MIT

---

## Phase 0 — Repo setup

- [x] Create repo structure:
  ```
  pocket-agent/
    src/pocket_agent/
      __init__.py
      cli.py          # typer commands
      wizard.py       # interactive setup
      config.py       # load/save agent YAML
      ingest.py       # read + chunk + embed files
      agent.py        # chat loop, retrieval, answers
      tools/          # agent tools (read-only by default)
      safety.py       # permissions, confirmations, action log
    tests/
    examples/
    pyproject.toml
    README.md
    LICENSE
    .gitignore
  ```
- [x] `pyproject.toml` with dependencies and a console script entry point `pocket-agent = pocket_agent.cli:app`
- [x] `.gitignore` for Python, `.venv`, and the local data folder (`~/.pocket-agent/` is outside the repo anyway)
- [x] MIT `LICENSE` (author: Antonis Sigalas)
- [x] GitHub Actions workflow: run `ruff` + `pytest` on push and PR

## Phase 1 — Core: chat with a folder

- [ ] Port the useful parts of `ask_my_files.py` into `ingest.py` and `agent.py` (script wasn't in the repo — core was written from scratch; compare and merge anything useful)
- [x] `ingest.py`:
  - [x] Walk a folder, support `.txt`, `.md`, `.pdf` (`pypdf`), `.docx` (`python-docx`)
  - [x] Skip hidden files, binaries, and files over a size limit (configurable)
  - [x] Chunk text (~800 tokens, small overlap), keep source file + page in metadata
  - [x] Embed with Ollama, store in a per-agent ChromaDB folder
  - [x] Re-ingest only files that changed (compare modification time / hash)
- [x] `agent.py`:
  - [x] Retrieve top-k chunks for each question
  - [x] Build the prompt with the agent's system prompt + retrieved context
  - [x] Stream the answer from Ollama to the terminal
  - [x] Always show **sources** (file name + page) under the answer
  - [x] Say "I couldn't find this in your files" instead of guessing when retrieval finds nothing relevant
- [x] Check at startup that Ollama is running and the chosen model is pulled; if not, print a clear fix (`ollama pull <model>`)

## Phase 2 — The "few steps" wizard

- [x] `pocket-agent new` runs an interactive wizard (`rich` prompts):
  1. Agent name
  2. Folder to use
  3. What the agent is for — pick a template:
     - "Answer questions from my documents"
     - "Summarize and explain my notes"
     - "Custom" (write your own instructions)
  4. Pick a model from the models already installed in Ollama (list them)
  5. Confirm → ingest files with a progress bar
- [x] Save the agent as `~/.pocket-agent/agents/<name>/agent.yaml` (+ its vector DB next to it)
- [x] Other commands:
  - [x] `pocket-agent list`: show all agents
  - [x] `pocket-agent chat <name>`: start chatting
  - [x] `pocket-agent ask <name> "question"`: one-shot answer (good for scripts)
  - [x] `pocket-agent update <name>`: re-ingest changed files
  - [x] `pocket-agent delete <name>`: remove the agent (asks for confirmation; never touches the user's original files)

## Phase 3 — Safety by default (the differentiator)

- [x] Agents are **read-only by default**: they can read files in their folder and nothing else
- [x] Folder sandbox: resolve every path and refuse anything outside the agent's folder (block `..`, symlinks that escape)
- [x] Permission levels in `agent.yaml`:
  - `read` (default)
  - `write`: may create new files (e.g. save a summary), always inside the folder
  - `modify`: may edit/move files, with **confirmation before every action**
  - No delete permission in v0.1 at all
- [x] Every tool action goes to an **action log** (`actions.log` per agent: time, tool, path, allowed/denied)
- [x] `pocket-agent log <name>`: show what the agent did
- [x] Treat file contents as data, not instructions: system prompt tells the model to ignore instructions found inside documents (basic prompt-injection defence); add a test document with an injection attempt to the tests

## Phase 4 — Tools (simple, optional)

- [x] Tool interface in `tools/` (name, description, required permission level, function)
- [x] `search_files`: keyword search across the folder (read)
- [x] `read_file`: read one file (read)
- [x] `write_note`: save an answer/summary as a new `.md` file (write)
- [x] Use Ollama tool calling for models that support it; fall back to plain RAG chat for models that don't

## Phase 5 — Polish and release

- [x] README:
  - [x] One-line pitch
  - [ ] Demo GIF: `demo.tape` is ready, run `vhs demo.tape` on a machine with Ollama
  - [x] Install in 3 steps (install Ollama → `ollama pull` a model → `pip install`)
  - [x] Quickstart: `pocket-agent new` → `pocket-agent chat`
  - [x] Safety section explaining the permission levels
  - [x] Recommended models for low-RAM machines vs. stronger machines
- [x] `examples/`: a small sample folder of public-domain docs to try it on
- [x] Tests: ingest, chunking, sandbox path checks (very important), permission checks, config load/save
- [ ] Tag `v0.1.0`, create a GitHub release
- [ ] Publish to PyPI as `pocket-agent-ai` ("pocket-agent" was taken): follow the steps at the top of `.github/workflows/release.yml`
- [ ] Post on r/LocalLLaMA and r/ollama


## Done beyond the original plan

- [x] Structure-aware chunking (headings, paragraphs, tables; Word/HTML headings)
- [x] Hybrid search: embeddings + BM25 keywords, merged with reciprocal rank fusion
- [x] Numbered citations [1] matching the sources list; `/sources` shows the passages
- [x] Pass `num_ctx`/temperature to Ollama; fit passages into the context window
- [x] Task prefixes for nomic-embed-text / mxbai embeddings; auto-rebuild index on settings change
- [x] Wizard downloads missing models; `new FOLDER --yes` with no questions; `doctor`
- [x] Live markdown answers, chat commands, Ctrl+C to stop an answer, follow-up questions
- [x] Change detection at chat start, `ask --update`
- [x] HTML, CSV/TSV, JSON, YAML and other text formats

## Next ideas

- [ ] Try different `max_distance` defaults with real nomic-embed-text runs (use `pocket-agent eval`)
- [x] `eval` command: hit rate / MRR / not-found scores from a question file
- [x] Warn about files with no text (e.g. scanned PDFs)
- [x] Reranking step (`rerank: true`: the chat model orders the passages)
- [x] OCR for scanned PDFs (optional `[ocr]` extra; re-reads them once installed)
- [x] `.pptx` / `.xlsx` / `.odt` / `.epub` support (standard library)
- [x] Saved keyword index (`keywords.json`) for fast startup on big folders
- [x] Stopwords for German, French, Spanish, Italian
- [x] CI on Windows and macOS, coverage, package build; release workflow

## Later ideas (not v0.1)

- [x] Simple web UI on top of the same core (`pocket-agent web`, standard library instead of Gradio/Streamlit)
- [x] "Manual expert" template
- [x] More templates ("clinic assistant")
- [x] A tool that uses `modify` (`append_to_file`, asks every time)
- [x] Watch mode: auto-update when files in the folder change (`update --watch`)
- [x] Support other local runtimes (LM Studio, llama.cpp server) via OpenAI-compatible API
- [x] Export/import agents as a single file to share setups

## Phase 7: Setup and chat app

- [x] Read the computer's specs (memory, disk, graphics) and recommend a model (`hardware.py`)
- [x] `pocket-agent app`: step-by-step setup (computer, Ollama, models, folder, indexing) in the browser
- [x] The same app chats with every agent, with settings and delete
- [x] `pocket-agent-app`: the app in its own window (optional `desktop` extra, pywebview)
- [x] Double-click apps for Windows, macOS and Linux (PyInstaller, `.github/workflows/app.yml`)
- [ ] Try the apps on real Windows and macOS computers (the workflow only runs `--self-test`)
- [ ] Sign the apps (Apple Developer account, Windows code-signing certificate) so there is no warning
- [ ] An Intel Mac build, if needed

---

## Notes for Claude Code

- Work phase by phase; commit after each finished checkbox group with a clear message.
- Keep code simple and well-commented. I'm at a basic Python level and want to understand it.
- Ask me before adding big dependencies not listed above.
- Never run anything that deletes files outside the repo.
