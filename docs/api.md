# CLI reference

The public interface is the `pocket-agent` command (entry point `pocket_agent.cli:app`). The project exposes no HTTP endpoints.

All commands that take `NAME` exit with code `1` if no agent with that name exists (`No agent called '<name>'.`) or if its `agent.yaml` is invalid.

## Commands

| Command | Purpose |
|---|---|
| [`new`](#new) | Create an agent |
| [`chat`](#chat) | Interactive chat |
| [`ask`](#ask) | One-shot answer |
| [`update`](#update) | Re-index the folder |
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
| `--template`, `-t` | `qa` with `--yes`, otherwise prompted | `qa`, `notes` or `manual` |
| `--instructions` | — | Custom system prompt; sets `template: custom` |
| `--model`, `-m` | first installed chat model with `--yes`, otherwise prompted | Ollama chat model; offered for download if missing |
| `--tools` / `--no-tools` | `--no-tools` with `--yes`, otherwise prompted | Enable tool calling |
| `--yes`, `-y` | off | Don't prompt |

**Behaviour**

- If no embedding model is installed, it offers to download `nomic-embed-text` (automatic with `--yes`).
- If no chat model is installed, it offers `llama3.2`, `qwen2.5:7b` or `qwen2.5:3b` for download.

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
| Ollama | Server unreachable at `OLLAMA_HOST` |
| Chat models / Embedding models | None installed |
| Each agent | Invalid `agent.yaml`, missing folder, or model not installed |

These are warnings, not failures: no agents yet, files changed since the last update, or the index needs a rebuild.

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

Denied calls return `Not allowed: <reason>` to the model and are logged. Calls to unknown tools return `There is no tool called '<name>'.` and are logged as denied.

## Python API

The modules can be used directly. The stable entry points are:

```python
from pocket_agent.config import load_config
from pocket_agent.ingest import ingest
from pocket_agent.agent import Agent

config = load_config("manuals")
ingest(config)                      # incremental re-index
agent = Agent(config)
answer = agent.ask("What does error E-17 mean?", on_token=lambda t: print(t, end=""))
print(answer.sources, answer.found)
```

`Answer` has `text`, `sources` (where `sources[0]` is citation `[1]`), `found` and `chunks` (the passages the model saw).
