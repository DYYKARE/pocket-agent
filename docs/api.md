# CLI reference

The public interface is the `pocket-agent` command (entry point `pocket_agent.cli:app`). The only HTTP interface is the local web UI started by [`web`](#web), described at the end of this page.

All commands that take `NAME` exit with code `1` if no agent with that name exists (`No agent called '<name>'.`) or if its `agent.yaml` is invalid.

## Commands

| Command | Purpose |
|---|---|
| [`new`](#new) | Create an agent |
| [`chat`](#chat) | Interactive chat |
| [`ask`](#ask) | One-shot answer |
| [`update`](#update) | Re-index the folder |
| [`web`](#web) | Chat in the browser |
| [`eval`](#eval) | Score retrieval against known questions |
| [`export`](#export) / [`import`](#import) | Move an agent to another computer |
| [`list`](#list) | List agents |
| [`doctor`](#doctor) | Diagnose the setup |
| [`log`](#log) | Show tool actions |
| [`delete`](#delete) | Delete an agent |
| [`version`](#version) | Print the version |

---

### `new`

```text
pocket-agent new [FOLDER] [OPTIONS]
```

Creates an agent, saves `agent.yaml` and indexes the folder. Questions answered by options are skipped. With `--yes`, the remaining questions take their defaults.

| Argument / option | Default | Description |
|---|---|---|
| `FOLDER` | prompted | Folder to index; must exist, and can't be the home directory or a drive root |
| `--name`, `-n` | folder name, slugified and made unique | Agent name, `^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$` |
| `--template`, `-t` | `qa` with `--yes`, otherwise prompted | `qa`, `notes`, `manual` or `clinic` |
| `--instructions` | — | Custom system prompt; sets `template: custom` |
| `--model`, `-m` | first installed chat model with `--yes`, otherwise prompted | Chat model; with Ollama, offered for download if missing |
| `--tools` / `--no-tools` | `--no-tools` with `--yes`, otherwise prompted | Enable tool calling |
| `--provider` | `ollama`, or `POCKET_AGENT_PROVIDER` | `ollama` or `openai` (LM Studio, llama.cpp and other OpenAI-compatible servers) |
| `--base-url` | `http://localhost:1234/v1`, or `POCKET_AGENT_BASE_URL` | Server address for `--provider openai` |
| `--yes`, `-y` | off | Don't prompt |

**Behaviour**

- If no embedding model is installed, it offers to download `nomic-embed-text` (automatic with `--yes`).
- If no chat model is installed, it offers `llama3.2`, `qwen2.5:7b` or `qwen2.5:3b` for download.
- With `--provider openai`, nothing is downloaded: the models must already be loaded in the server. The embedding model is the first listed model with `embed` in its name.

```bash
pocket-agent new ~/Documents/manuals --provider openai --base-url http://localhost:1234/v1 --model qwen2.5-7b-instruct --yes
```

**Exit codes:** `0` when the agent is created. `1` when Ollama is unreachable, a model download is declined or fails, an option is invalid, or you cancel the wizard.

```bash
pocket-agent new ~/Documents/manuals --name manuals --template manual --model llama3.2 --yes
```

---

### `chat`

```text
pocket-agent chat NAME
```

Starts an interactive session. In a terminal, it offers to download missing models and to re-index files changed since the last update.

| Input | Action |
|---|---|
| any text | Ask a question |
| `/sources` | Show the passages behind the last answer, with `meaning` (1 − cosine distance) and `words` (keyword coverage) scores |
| `/reset` | Clear conversation history |
| `/update` | Re-index and refresh the keyword index |
| `/help` | List commands |
| `exit`, `quit`, `:q`, `/exit`, `/quit`, Ctrl+D | Quit |
| Ctrl+C while answering | Stop the answer; stay in the chat |

**Exit codes:** `0` on normal exit. `1` if Ollama is unreachable or a required model is missing (and not downloaded).

---

### `ask`

```text
pocket-agent ask NAME QUESTION [--update]
```

Prints one answer followed by the numbered sources. When stdout isn't a terminal, the answer is plain text.

| Option | Default | Description |
|---|---|---|
| `--update`, `-u` | off | Re-index changed files before answering; without it, a notice is printed when files changed |

**Exit codes:** `0` whenever an answer is printed, including `I couldn't find this in your files.`. `1` if Ollama or a model is unavailable.

```bash
pocket-agent ask manuals "What does error E-17 mean?" --update > answer.txt
```

---

### `update`

```text
pocket-agent update NAME [--watch] [--interval SECONDS]
```

Embeds new and changed files and removes chunks of deleted files. Prints `N added, N updated, N removed, N unchanged`, plus `N failed` with each error. If indexing settings changed, it rebuilds the index and prefixes the summary with `Rebuilt the search index (settings changed).`.

| Option | Default | Description |
|---|---|---|
| `--watch`, `-w` | off | After the first run, check for changes every `--interval` seconds until Ctrl+C |
| `--interval` | `5.0` | Seconds between checks in watch mode |

**Exit codes:** `0` on success. `1` if the embedding model is unavailable or the folder no longer exists.

---

### `web`

```text
pocket-agent web NAME [--port PORT] [--open/--no-open]
```

Serves a chat page at `http://127.0.0.1:PORT/` and opens it in the browser. Answers stream in, with the numbered sources below them. **New topic** clears the conversation, like `/reset`. Ctrl+C stops the server.

| Option | Default | Description |
|---|---|---|
| `--port`, `-p` | `8765` | Port on `127.0.0.1` |
| `--open` / `--no-open` | `--open` | Open the default browser |

Actions that need `modify` permission are always refused in the browser, because they can only be confirmed in the terminal.

**Exit codes:** `0` after Ctrl+C. `1` if the model server or a model is unavailable, or the port is in use.

---

### `eval`

```text
pocket-agent eval NAME QUESTIONS.yaml [--answers] [--json] [--fail-under X]
```

Asks every question in the YAML file and checks whether the expected source was retrieved. Each conversation starts fresh. The file format is in [usage.md](usage.md#6-measure-retrieval-quality).

| Option | Default | Description |
|---|---|---|
| `--answers`, `-a` | off | Also generate answers (needs the chat model) and check `expect_answer` and `expect_not_found` against them |
| `--json` | off | Print scores and per-question results as JSON |
| `--fail-under` | — | Exit with code `1` if the hit rate is below this value (0–1); useful in scripts |

Scores: **hit rate** (share of questions whose expected source was retrieved), **MRR** (mean reciprocal rank of that source), **not-found** (share of `expect_not_found` questions where nothing was retrieved) and **answers** (with `--answers`).

**Exit codes:** `0`, or `1` if the file can't be read, a model is unavailable, or the hit rate is below `--fail-under`.

```bash
pocket-agent eval demo examples/sample-questions.yaml --fail-under 0.8
```

---

### `export`

```text
pocket-agent export NAME [FILE] [--force]
```

Writes `agent.yaml`, the vector store (`db/`), `index.json` and `keywords.json` to a zip file (default `NAME.zip`). The documents and `actions.log` are not included. The vector store holds the text of every passage, so share the zip only with people who may read the documents.

| Option | Default | Description |
|---|---|---|
| `--force`, `-f` | off | Overwrite an existing file |

---

### `import`

```text
pocket-agent import FILE [--folder PATH] [--name NAME]
```

Creates an agent from an export. Nothing is re-embedded: the next `update` only hashes the files and finds them unchanged.

| Option | Default | Description |
|---|---|---|
| `--folder` | the folder stored in the export, if it exists | Where the documents are on this computer |
| `--name`, `-n` | the name stored in the export | Name of the new agent; must not exist yet |

Every zip entry is checked before anything is written. Absolute paths, `..`, links, unknown files and archives larger than 20 GB unpacked are refused.

---

### `list`

```text
pocket-agent list
```

Prints a table: name, folder, model, permission, number of indexed files. Agents with an unreadable config show `broken config: <error>`. Always exits `0`.

---

### `doctor`

```text
pocket-agent doctor
```

| Check | Fails when |
|---|---|
| Python | Version < 3.10 |
| Ollama / Model server | Server unreachable (`OLLAMA_HOST`, or `POCKET_AGENT_BASE_URL` with `POCKET_AGENT_PROVIDER=openai`) |
| Chat models / Embedding models | None installed |
| Each agent | Invalid `agent.yaml`, missing folder, or model not installed on the agent's own server |

These are warnings, not failures: no agents yet, files changed since the last update, the index needs a rebuild, or the model server is on another computer. The OCR line is informational: it says whether scanned PDFs can be read.

**Exit codes:** `0` if no check failed, `1` otherwise.

---

### `log`

```text
pocket-agent log NAME [--last N]
```

Shows the agent's `actions.log` as a table: time, tool, path, allowed/denied, reason.

| Option | Default | Description |
|---|---|---|
| `--last`, `-n` | `50` | Number of most recent entries |

---

### `delete`

```text
pocket-agent delete NAME [--yes]
```

Removes `POCKET_AGENT_HOME/agents/NAME/` (settings, vector store, index, log). The document folder is never touched.

| Option | Default | Description |
|---|---|---|
| `--yes`, `-y` | off | Skip the confirmation prompt (default answer is "no") |

**Exit codes:** `0` when deleted, `1` when cancelled.

---

### `version`

```text
pocket-agent version
```

Prints `pocket-agent <version>` from `pocket_agent.__version__`.

## Model-callable tools

Available only with `tools: true` in `agent.yaml`. The model sees only the tools its permission level allows.

| Tool | Parameters | Permission | Returns |
|---|---|---|---|
| `search_files` | `query` | `read` | Up to 20 lines containing every query word (case-insensitive), as `path (page N): line` |
| `read_file` | `path` | `read` | File text, truncated to 6000 characters; PDF pages are marked `[page N]` |
| `write_note` | `filename`, `content` | `write` | Creates `<filename>.md` inside the folder; refuses if the file exists |
| `append_to_file` | `path`, `text` | `modify` | Adds text to the end of an existing `.md`, `.txt`, `.org`, `.rst` or `.log` file, after the user confirms a preview; at most 20,000 characters |

Denied calls return `Not allowed: <reason>` to the model and are logged. Without a terminal (for example `ask` in a script, or the web UI), `modify` actions are refused. Calls to unknown tools return `There is no tool called '<name>'.` and are logged as denied.

## Python API

The modules can be used directly. The stable entry points are:

```python
from pocket_agent.config import load_config
from pocket_agent.ingest import ingest
from pocket_agent.agent import Agent

config = load_config("manuals")
ingest(config)  # incremental re-index
agent = Agent(config)
answer = agent.ask("What does error E-17 mean?", on_token=lambda t: print(t, end=""))
print(answer.sources, answer.found)
```

`Answer` has `text`, `sources` (where `sources[0]` is citation `[1]`), `found` and `chunks` (the passages the model saw).

`Agent(config)` and `ingest(config)` connect to the server named in the config (`provider`, `base_url`). To use another server for all calls, call `pocket_agent.llm.connect("openai", "http://localhost:1234/v1")`.

## Web UI endpoints

`web.py` serves these routes on `127.0.0.1` only. Every request must carry `Host: 127.0.0.1:PORT` or `localhost:PORT`, otherwise it gets `403`. POST requests also need the header `X-Token`, whose value is embedded in the page and changes at every start.

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/` | — | The chat page |
| `GET` | `/app.js`, `/app.css` | — | Page script and style |
| `POST` | `/api/ask` | `{"question": "..."}`, at most 4000 characters | `application/x-ndjson`: lines `{"type": "token", "text"}`, `{"type": "tool", "text", "ok"}`, then `{"type": "done", "sources", "found"}` or `{"type": "error", "text"}` |
| `POST` | `/api/reset` | `{}` | `{"ok": true}` |

All responses carry `Content-Security-Policy: default-src 'none'; script-src 'self'; ...`, `X-Frame-Options: DENY` and `Cache-Control: no-store`.
