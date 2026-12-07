# pocket-agent

**Create your own local AI agent that chats with a folder of files — in one command, fully offline, safe by default.**

<!-- TODO: demo GIF here (record with `vhs` or `asciinema`) -->

```bash
pocket-agent new ~/Documents/manuals
pocket-agent chat manuals
```

Point it at a folder and you get an agent that answers questions about your documents,
**citing exactly which file and section** each fact came from. Everything runs on your
machine with [Ollama](https://ollama.com): no cloud, no API keys, no data leaves your computer.
Agents are **read-only** unless you say otherwise.

- 📄 Reads `.pdf`, `.docx`, `.md`, `.txt`, `.html`, `.csv`, `.json`, `.yaml` and more
- 🔎 Finds answers by meaning *and* by exact words, so part numbers and error codes like `E-17` are found too
- 📌 Numbered citations `[1]` that match the sources listed under every answer
- 🤷 Says *"I couldn't find this in your files"* instead of making things up
- 🔒 Read-only by default, folder sandbox, no delete, a log of every action
- ⚡ Only re-reads files that changed; `--watch` keeps it up to date automatically

## Install in 3 steps

1. **Install Ollama** from [ollama.com](https://ollama.com) and start it.
2. **Install pocket-agent** (Python 3.10 or newer):

   ```bash
   pip install git+https://github.com/antwnakys/pocket-agent.git
   ```

   (Or clone the repo and run `pip install .` inside it.)

3. **Create your first agent:**

   ```bash
   pocket-agent new
   ```

   No models yet? The wizard offers to download what's needed (a small embedding model
   for searching, and a chat model of your choice) with a progress bar.

Something not working? Run `pocket-agent doctor`: it checks everything and tells you the fix.

## Quickstart

The wizard asks five short questions:

1. the folder with your files
2. a name for the agent (it suggests one from the folder name)
3. what the agent is for:
   - *Answer questions from my documents*
   - *Summarize and explain my notes*
   - *Expert on technical manuals and procedures* (quotes exact values and safety warnings)
   - or your own instructions
4. which Ollama model to use
5. confirmation, and then it reads your files

Or skip all the questions:

```bash
pocket-agent new ~/Documents/manuals --template manual --yes
```

Then chat:

```bash
pocket-agent chat manuals
```

```
You: How often should I descale the machine?
manuals:
Descale every 2 months, or every month in a hard-water area [1]. Mix 1 part white
vinegar with 2 parts water and run a full cycle, then two cycles with clean water [1].
Sources:
  [1] coffee-machine-manual.md › BrewMate 300 — User Manual › Descaling
```

Want to try it first? Use the sample folder in [`examples/`](examples/).

## Commands

| Command | What it does |
|---|---|
| `pocket-agent new [FOLDER]` | Create an agent (wizard, or all options with `--yes`) |
| `pocket-agent chat NAME` | Chat with an agent |
| `pocket-agent ask NAME "question"` | One answer, then exit — handy in scripts (`--update` re-reads changed files first) |
| `pocket-agent update NAME` | Re-read the folder (only new/changed files); `--watch` keeps running and updates on every change |
| `pocket-agent list` | Show all your agents |
| `pocket-agent doctor` | Check Ollama, models and every agent, and show how to fix problems |
| `pocket-agent log NAME` | Show every file action the agent tried, allowed or denied |
| `pocket-agent delete NAME` | Remove the agent (asks first; never touches your files) |

Options for `new`: `--name`, `--template qa|notes|manual`, `--instructions "your own"`,
`--model`, `--tools/--no-tools`, `--yes`.

### Inside a chat

| Type | To |
|---|---|
| `/sources` | see the exact passages the last answer was based on, and how well each matched |
| `/reset` | forget the conversation and start a new topic |
| `/update` | re-read the folder now |
| `/help` | list the commands |
| `exit`, `/exit` or Ctrl+D | stop |
| Ctrl+C while it's answering | stop that answer |

Follow-up questions work: *"and how long does that take?"* is understood together with
the previous question. When you start a chat, it notices files that changed since the
last update and offers to re-read them.

## How it finds answers

1. **Reading.** Each file is cut into chunks that follow its structure: headings, paragraphs,
   tables and lists stay together, and each chunk remembers its section (e.g.
   *Manual › Descaling*). Word and HTML headings are understood too. Each spreadsheet row
   is stored with its column names.
2. **Searching.** Every question is searched two ways: by *meaning* (embeddings) and by
   *exact words* (BM25 keyword search, the classic search-engine method). The two result
   lists are merged. Small embedding models often miss names, codes and numbers, and the
   keyword search catches those.
3. **Answering.** The best passages are numbered and given to the model with strict rules:
   answer only from these passages, cite them like `[1]`, and say so when the answer isn't
   there. pocket-agent also tells Ollama how much text the model must read at once
   (`context_window`). Without that, Ollama can silently cut off the passages.

## Safety

Safety is the default, not an option:

- **Read-only by default.** A new agent can read the files in its folder and nothing else.
- **Folder sandbox.** Every path is checked. Anything outside the agent's folder is refused:
  `..`, absolute paths elsewhere, symlinks pointing outside, and hidden files like `.git` or `.ssh`.
- **No delete.** There is no delete permission at all in v0.1.
- **Action log.** Every tool action is written to the agent's `actions.log` (time, tool, path,
  allowed/denied). See it with `pocket-agent log NAME`.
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

With `tools: true` (or `--tools` when creating the agent), the model can call tools
by itself before answering:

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
name: manuals
folder: /home/me/Documents/manuals
model: llama3.2:latest
embed_model: nomic-embed-text
template: manual
system_prompt: You are an expert on the technical manuals ...
permission: read        # read | write | modify
tools: false            # let the model call tools
max_file_mb: 20.0       # skip files bigger than this
chunk_size: 500         # roughly in tokens
chunk_overlap: 50
top_k: 6                # how many passages the model reads per question
max_distance: 0.7       # lower = stricter about what counts as relevant
keyword_search: true    # also search by exact words
context_window: 8192    # how much text the model can read at once
temperature: 0.2        # low = factual and steady
```

If you change `embed_model`, `chunk_size` or `chunk_overlap`, the next update rebuilds
the index automatically.

Set `POCKET_AGENT_HOME` to store agents somewhere else, and `OLLAMA_HOST` if Ollama isn't on
`http://localhost:11434`.

## Which model should I use?

| Your machine | Try | Notes |
|---|---|---|
| 8 GB RAM, no GPU | `llama3.2` (3B), `qwen2.5:3b`, `phi4-mini` | Fast enough on a laptop. Good for short answers. Use `context_window: 4096` if it's slow. |
| 16 GB RAM or a GPU with 8 GB+ | `llama3.1:8b`, `qwen2.5:7b` | Noticeably better answers and tool use. |
| 32 GB RAM or a big GPU | `qwen2.5:14b` or larger | Best quality, slower. |

The embedding model `nomic-embed-text` (274 MB) is used for searching and is downloaded
for you. See [ollama.com/library](https://ollama.com/library) for newer models.

**Tuning tips**

- Answers say "couldn't find" when the information *is* there → raise `max_distance` (e.g. `0.8`)
  or `top_k`. Check what it found with `/sources`.
- Answers mix in unrelated files → lower `max_distance`.
- Questions about one exact phrase or code fail → make sure `keyword_search: true`.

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
