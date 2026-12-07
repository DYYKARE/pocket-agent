# pocket-agent

A command-line tool that builds a local question-answering agent over a folder of documents. It indexes the files into a per-agent vector store, answers questions with an [Ollama](https://ollama.com) model, and cites the file and section behind each answer. All processing runs on your machine. Agents are read-only by default.

```bash
pocket-agent new ~/Documents/manuals --yes
pocket-agent chat manuals
```

## Contents

- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Commands](#commands)
- [Configuration](#configuration)
- [Supported file types](#supported-file-types)
- [How retrieval works](#how-retrieval-works)
- [Safety model](#safety-model)
- [Data layout](#data-layout)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [License](#license)

## Requirements

| Requirement | Version / notes |
|---|---|
| Python | 3.10 or newer |
| Ollama | Running locally, or reachable through `OLLAMA_HOST` |
| Chat model | Any Ollama chat model; tool calling needs a model that supports it |
| Embedding model | `nomic-embed-text` by default (274 MB) |

Runtime dependencies, from `pyproject.toml`: `typer`, `rich`, `pyyaml`, `ollama`, `chromadb`, `pypdf`, `python-docx`.

## Installation

The package is not published on PyPI. Install it from the repository:

```bash
pip install git+https://github.com/antwnakys/pocket-agent.git
```

Or from a local clone:

```bash
git clone https://github.com/antwnakys/pocket-agent.git
cd pocket-agent
pip install .
```

This installs the `pocket-agent` console script (entry point `pocket_agent.cli:app`).

You don't need to pull models in advance. When a model is missing, `pocket-agent new` offers to download it, and so do `chat` and `ask` when run in an interactive terminal. To pull models manually:

```bash
ollama pull nomic-embed-text
```

```bash
ollama pull llama3.2
```

## Quick start

Create an agent with the interactive wizard:

```bash
pocket-agent new
```

The wizard asks for:

1. **Folder.** It must exist, and it can't be your home directory or a drive root.
2. **Agent name.** It's suggested from the folder name and may contain letters, digits, `-` and `_`, up to 50 characters.
3. **Template:** `qa`, `notes`, `manual`, or custom instructions.
4. **Chat model.** You pick from the installed models. If none are installed, it offers `llama3.2`, `qwen2.5:7b` or `qwen2.5:3b` to download.
5. **Tools.** Whether the agent may call read-only tools (default: no).
6. **Confirmation.** It then saves the agent and indexes the folder.

Skip all prompts by passing the answers as options:

```bash
pocket-agent new ~/Documents/manuals --name manuals --template manual --yes
```

Ask questions:

```bash
pocket-agent chat manuals
```

```bash
pocket-agent ask manuals "How often should the machine be descaled?"
```

Each answer ends with a numbered source list. The `[N]` citations in the answer refer to it:

```text
Sources:
  [1] coffee-machine-manual.md › BrewMate 300 — User Manual › Descaling
```

When no relevant passage is found and tools are off, the agent replies `I couldn't find this in your files.` without calling the model.

[`examples/sample-docs/`](examples/sample-docs/) holds a small sample folder; see [`examples/README.md`](examples/README.md).

## Commands

| Command | Description |
|---|---|
| `pocket-agent new [FOLDER]` | Create an agent with the wizard, or non-interactively with `--yes` |
| `pocket-agent chat NAME` | Start an interactive chat |
| `pocket-agent ask NAME "QUESTION"` | Print a single answer and exit |
| `pocket-agent update NAME` | Re-index new and changed files, and drop deleted ones |
| `pocket-agent list` | List agents with folder, model, permission and indexed file count |
| `pocket-agent doctor` | Check Python, Ollama, installed models and every agent |
| `pocket-agent log NAME` | Show the agent's tool action log |
| `pocket-agent delete NAME` | Delete the agent's data directory; your files are not touched |
| `pocket-agent version` | Print the installed version |

### Options

| Command | Option | Default | Description |
|---|---|---|---|
| `new` | `--name`, `-n` | from folder name | Agent name |
| `new` | `--template`, `-t` | `qa` (with `--yes`) | `qa`, `notes` or `manual` |
| `new` | `--instructions` | — | Custom system prompt; sets the template to `custom` |
| `new` | `--model`, `-m` | first installed chat model (with `--yes`) | Ollama chat model; offered for download if missing |
| `new` | `--tools` / `--no-tools` | `--no-tools` | Enable tool calling |
| `new` | `--yes`, `-y` | off | Use defaults for every unanswered prompt |
| `ask` | `--update`, `-u` | off | Re-index changed files before answering |
| `update` | `--watch`, `-w` | off | Keep running and re-index whenever files change |
| `update` | `--interval` | `5.0` | Seconds between checks in watch mode |
| `log` | `--last`, `-n` | `50` | Number of recent actions to show |
| `delete` | `--yes`, `-y` | off | Skip the confirmation prompt |

### Chat commands

| Input | Action |
|---|---|
| `/sources` | Show the passages behind the last answer, with meaning and keyword match scores |
| `/reset` | Clear the conversation history |
| `/update` | Re-index the folder |
| `/help` | List the chat commands |
| `exit`, `quit`, `/exit`, Ctrl+D | Leave the chat |
| Ctrl+C during an answer | Stop the answer and stay in the chat |

When you start `chat` in an interactive terminal, it checks for files changed since the last index and offers to re-index them. `ask` prints a notice instead, unless you pass `--update`.

## Configuration

### Environment variables

| Variable | Default | Description |
|---|---|---|
| `POCKET_AGENT_HOME` | `~/.pocket-agent` | Root directory for agent data |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server address (read by the `ollama` client) |

### `agent.yaml`

Each agent stores its settings in `<POCKET_AGENT_HOME>/agents/<name>/agent.yaml`. You can edit the file by hand; unknown keys are ignored.

| Key | Default | Description |
|---|---|---|
| `name` | — | Agent name (`^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$`) |
| `folder` | — | Absolute path of the indexed folder |
| `model` | — | Ollama chat model |
| `embed_model` | `nomic-embed-text` | Ollama embedding model |
| `template` | `qa` | `qa`, `notes`, `manual` or `custom` |
| `system_prompt` | `qa` template text | Instructions sent to the model |
| `permission` | `read` | `read`, `write` or `modify` (see [Safety model](#safety-model)) |
| `tools` | `false` | Allow the model to call tools |
| `max_file_mb` | `20.0` | Skip files larger than this |
| `chunk_size` | `500` | Target chunk size, in approximate tokens |
| `chunk_overlap` | `50` | Overlap between chunks; must be smaller than `chunk_size` |
| `top_k` | `6` | Maximum passages passed to the model per question |
| `max_distance` | `0.7` | Largest cosine distance that counts as relevant |
| `keyword_search` | `true` | Combine BM25 keyword search with vector search |
| `context_window` | `8192` | Sent to Ollama as `num_ctx` |
| `temperature` | `0.2` | Sent to Ollama as `temperature` |

If you change `embed_model`, `chunk_size` or `chunk_overlap`, the next `update` rebuilds the whole index.

### Templates

| Template | Behaviour |
|---|---|
| `qa` | Answers questions strictly from the retrieved context |
| `notes` | Summarizes and explains notes in short paragraphs and bullet points |
| `manual` | Gives step-by-step procedures, quotes exact values and repeats safety warnings |
| `custom` | Uses the text from `--instructions` or the wizard |

Every template also gets fixed rules for citations, answer language and prompt-injection handling (`ANSWER_RULES` and `SAFETY_RULES` in `src/pocket_agent/config.py`).

## Supported file types

| Extensions | Handling |
|---|---|
| `.txt` `.text` `.md` `.markdown` `.rst` `.org` `.log` `.tex` `.json` `.yaml` `.yml` `.xml` `.ini` `.toml` | Read as UTF-8 text |
| `.pdf` | Text extracted page by page with `pypdf`; sources include the page number |
| `.docx` | Paragraphs extracted with `python-docx`; Word headings become sections |
| `.html` `.htm` | Visible text kept, `<script>`/`<style>` removed, `<h1>`–`<h6>` become sections |
| `.csv` `.tsv` | Each row stored as `column: value \| column: value`, 10 rows per paragraph |

The indexer skips:

- hidden files and directories
- unsupported extensions
- symlinks that point outside the folder
- files larger than `max_file_mb`
- text files containing NUL bytes in their first 4 KB

PDFs with no text layer (scanned pages) yield no text.

## How retrieval works

1. **Chunking** (`ingest.py`). Markdown, Word and HTML files are split at headings. Each section is packed into chunks of whole paragraphs, so tables and lists stay intact. Every chunk records its source path, page and heading path. The embedded text is prefixed with the file path and heading path.
2. **Embedding.** Chunks go to the embedding model through Ollama. `nomic-embed-text` and `mxbai-embed-large` get their document and query prefixes. Vectors are stored in a persistent ChromaDB collection (cosine distance).
3. **Incremental updates.** `index.json` records each file's mtime, size and SHA-256. A file is embedded again only when its content hash changes.
4. **Retrieval** (`agent.py`, `search.py`). Each question runs through a vector search and a BM25 keyword search, and the results are merged with reciprocal rank fusion. A vector hit counts as relevant only if its distance is within `max_distance` and within 0.2 of the best hit. A keyword hit counts if it covers at least half of the question's IDF-weighted terms. In chat, the vector query also includes the previous question.
5. **Prompting.** Passages are numbered (`<document id="N">`) and trimmed to fit `context_window` minus 1536 reserved tokens. The answer streams back; the last 3 exchanges are kept as history.

## Safety model

| Control | Behaviour |
|---|---|
| Default permission | `read` |
| Folder sandbox | Every tool path is resolved and must stay inside the agent folder; `..`, absolute paths outside it, escaping symlinks and hidden paths are refused |
| Delete | No delete permission or delete tool exists |
| Action log | Every tool call is appended to `actions.log` as JSON (time, tool, path, allowed/denied, reason) |
| Prompt injection | Document text and tool results are wrapped in `<document>` tags as data, embedded tags are escaped, and the system prompt forbids following instructions found in documents |
| Agent deletion | `delete` removes only `<POCKET_AGENT_HOME>/agents/<name>/` |

### Permission levels

| Level | Allows |
|---|---|
| `read` | Reading files inside the folder |
| `write` | `read`, plus creating new files inside the folder; existing files are never overwritten |
| `modify` | `write`, plus changing existing files, with a confirmation prompt before each action (no built-in tool uses this yet) |

### Tools

Tools are active only with `tools: true`, and the model is offered only the tools its permission level allows. If the model rejects tool calling, the agent falls back to plain retrieval. A single answer may use at most 5 tool rounds.

| Tool | Permission | Description |
|---|---|---|
| `search_files` | `read` | Returns up to 20 lines containing all query words |
| `read_file` | `read` | Returns a file's text, truncated to 6000 characters |
| `write_note` | `write` | Creates a new `.md` file; refuses if the file exists |

## Data layout

```text
<POCKET_AGENT_HOME>/agents/<name>/
├── agent.yaml    # settings
├── db/           # ChromaDB persistent store, collection "chunks"
├── index.json    # index settings fingerprint + per-file mtime, size, sha256
└── actions.log   # tool actions, one JSON object per line
```

## Development

```bash
git clone https://github.com/antwnakys/pocket-agent.git
cd pocket-agent
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run the tests (they use fake models, so Ollama isn't needed):

```bash
pytest
```

Lint and format:

```bash
ruff check .
```

```bash
ruff format .
```

CI (`.github/workflows/ci.yml`) runs `ruff check .` and `pytest -q` on Python 3.10 and 3.12 for every push and pull request.

### Project layout

```text
src/pocket_agent/
├── cli.py        # Typer app: all commands
├── wizard.py     # `new` wizard and option handling
├── chat.py       # chat loop and slash commands
├── config.py     # AgentConfig, templates, prompt rules, agent storage
├── ingest.py     # file discovery, text extraction, chunking, indexing
├── search.py     # tokenizer, BM25 index, reciprocal rank fusion
├── agent.py      # retrieval, prompt building, answering, tool loop
├── llm.py        # Ollama wrapper: list, pull, embed, chat
├── safety.py     # permissions, sandbox, Guard, action log
├── doctor.py     # `doctor` checks
├── ui.py         # console, progress bars, answer rendering
└── tools/        # tool interface and file tools
tests/            # pytest suite; tests/data/injection.md is the prompt-injection fixture
examples/         # sample document folder
```

## Troubleshooting

Run `pocket-agent doctor` first. It reports each problem with the command that fixes it.

| Message | Fix |
|---|---|
| `Can't reach Ollama. Is it running?` | Start Ollama, or set `OLLAMA_HOST` |
| `Model '<name>' is not pulled.` | `ollama pull <name>` |
| `No agent called '<name>'.` | Check the name with `pocket-agent list` |
| `Folder not found: <path>` | Fix `folder` in `agent.yaml`, or recreate the agent |
| Frequent `I couldn't find this in your files.` | Inspect matches with `/sources`; raise `max_distance` or `top_k` |
| `this model can't use tools, answering without them` | Use a model with tool support, or set `tools: false` |

## License

MIT. See [LICENSE](LICENSE).
