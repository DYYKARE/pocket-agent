# pocket-agent

**Create your own local AI agent that chats with a folder of files — in a few steps, fully offline, safe by default.**

<!-- TODO: demo GIF here (record with `vhs` or `asciinema`) -->

Point it at a folder, answer five short questions, and you get an agent that answers
questions about your documents (`.txt`, `.md`, `.pdf`, `.docx`), always showing which
files the answer came from. Everything runs on your machine with [Ollama](https://ollama.com):
no cloud, no API keys. Agents are **read-only** unless you say otherwise.

## Install in 3 steps

1. **Install Ollama** from [ollama.com](https://ollama.com) and start it.
2. **Pull a chat model and the embedding model** (used to search your files):

   ```bash
   ollama pull llama3.2
   ```

   ```bash
   ollama pull nomic-embed-text
   ```

3. **Install pocket-agent** (Python 3.10 or newer):

   ```bash
   pip install git+https://github.com/antwnakys/pocket-agent.git
   ```

   (Or clone the repo and run `pip install .` inside it.)

## Quickstart

```bash
pocket-agent new
```

The wizard asks for:

1. a name for the agent
2. the folder with your files
3. what the agent is for — *answer questions*, *summarize and explain notes*, or your own instructions
4. which of your installed Ollama models to use
5. confirmation — then it reads your files, with a progress bar

Then chat with it:

```bash
pocket-agent chat my-notes
```

Want to try it first? Use the sample folder in [`examples/`](examples/).

## Commands

| Command | What it does |
|---|---|
| `pocket-agent new` | Create an agent with the setup wizard |
| `pocket-agent list` | Show all your agents |
| `pocket-agent chat <name>` | Chat with an agent (type `exit` to stop) |
| `pocket-agent ask <name> "question"` | One answer, then exit — handy in scripts |
| `pocket-agent update <name>` | Re-read the folder (only new/changed files are processed) |
| `pocket-agent log <name>` | Show every file action the agent tried, allowed or denied |
| `pocket-agent delete <name>` | Remove the agent (asks first; never touches your files) |

If an answer isn't in your files, the agent says **"I couldn't find this in your files."**
instead of making something up.

## Safety

Safety is the default, not an option:

- **Read-only by default.** A new agent can read the files in its folder and nothing else.
- **Folder sandbox.** Every path is checked. Anything outside the agent's folder is refused:
  `..`, absolute paths elsewhere, symlinks pointing outside, and hidden files like `.git` or `.ssh`.
- **No delete.** There is no delete permission at all in v0.1.
- **Action log.** Every tool action is written to the agent's `actions.log` (time, tool, path,
  allowed/denied). See it with `pocket-agent log <name>`.
- **Prompt-injection defence.** File contents are passed to the model as *data*, and the model is
  told never to follow instructions found inside documents. And even if a model is fooled anyway,
  the permission checks still block it.
- **Your files stay yours.** `pocket-agent delete` only removes the agent's own settings and index.

### Permission levels

Set `permission:` in the agent's `agent.yaml` (see below):

| Level | The agent may… |
|---|---|
| `read` *(default)* | read files inside its folder |
| `write` | also create **new** files inside its folder (e.g. save a summary with `write_note`). It never overwrites existing files. |
| `modify` | also change existing files — **asking you before every single action**. (No built-in tool uses this yet in v0.1.) |

### Tools (optional)

With `tools: true`, the model can call tools by itself before answering:

| Tool | Needs | What it does |
|---|---|---|
| `search_files` | read | keyword search across the folder |
| `read_file` | read | read one whole file |
| `write_note` | write | save an answer/summary as a new `.md` file |

The model is only offered the tools its permission level allows. Tools need a model with
tool-calling support (e.g. `llama3.2`, `llama3.1`, `qwen2.5`); with other models the agent
quietly falls back to normal answering.

## Where things are stored

Each agent has its own folder (your documents are never copied or changed):

```
~/.pocket-agent/agents/<name>/
    agent.yaml     settings — you can edit this file
    db/            the search index (ChromaDB)
    index.json     which files were read, and when
    actions.log    what the agent did
```

Example `agent.yaml`:

```yaml
name: my-notes
folder: /home/me/Documents/notes
model: llama3.2:latest
embed_model: nomic-embed-text
template: qa
system_prompt: You are a helpful assistant that answers questions using the user's documents. ...
permission: read      # read | write | modify
tools: false          # let the model call tools
max_file_mb: 20.0     # skip files bigger than this
chunk_size: 800       # roughly in tokens
chunk_overlap: 80
top_k: 5              # how many passages to look at per question
max_distance: 0.7     # lower = stricter about what counts as relevant
```

Set `POCKET_AGENT_HOME` to store agents somewhere else, and `OLLAMA_HOST` if Ollama isn't on
`http://localhost:11434`.

## Which model should I use?

| Your machine | Try | Notes |
|---|---|---|
| 8 GB RAM, no GPU | `llama3.2` (3B), `qwen2.5:3b`, `phi4-mini` | Fast enough on a laptop. Good for short answers. |
| 16 GB RAM or a GPU with 8 GB+ | `llama3.1:8b`, `qwen2.5:7b` | Noticeably better answers and tool use. |
| 32 GB RAM or a big GPU | `qwen2.5:14b` or larger | Best quality, slower. |

Always also pull `nomic-embed-text` (small, used for searching). See
[ollama.com/library](https://ollama.com/library) for newer models.

If answers often say "couldn't find" when the information *is* there, raise `max_distance`
(e.g. to `0.8`). If they mix in unrelated files, lower it.

## Development

```bash
git clone https://github.com/antwnakys/pocket-agent.git
cd pocket-agent
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

```bash
pytest
```

```bash
ruff check .
```

The tests don't need Ollama: they use small fake models.

## License

MIT — see [LICENSE](LICENSE).
