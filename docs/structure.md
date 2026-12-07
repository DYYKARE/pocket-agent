# Project structure

```text
pocket-agent/
├── .github/
│   └── workflows/
│       └── ci.yml               # ruff + pytest on Python 3.10 and 3.12
├── docs/                        # this documentation
├── examples/
│   ├── README.md                # how to try the sample folder
│   └── sample-docs/
│       ├── coffee-machine-manual.md
│       ├── recipes/
│       │   └── lentil-soup.md
│       └── team-notes.txt
├── src/
│   └── pocket_agent/
│       ├── __init__.py          # __version__
│       ├── cli.py               # Typer app and all commands
│       ├── wizard.py            # `new`: prompts, option handling, model downloads
│       ├── chat.py              # interactive chat loop and slash commands
│       ├── config.py            # AgentConfig, templates, prompt rules, agent storage
│       ├── ingest.py            # file discovery, extraction, chunking, indexing
│       ├── search.py            # tokenizer, BM25, reciprocal rank fusion
│       ├── agent.py             # retrieval, prompts, answers, tool loop
│       ├── llm.py               # Ollama wrapper
│       ├── safety.py            # permissions, sandbox, Guard, action log
│       ├── doctor.py            # `doctor` diagnostics
│       ├── ui.py                # console, progress bars, AnswerPrinter
│       └── tools/
│           ├── __init__.py      # ALL_TOOLS, tools_for, run_tool
│           ├── base.py          # Tool and ToolContext dataclasses
│           └── files.py         # search_files, read_file, write_note
├── tests/
│   ├── conftest.py              # fake embedder, isolated data dir, fixtures, PDF builder
│   ├── data/
│   │   └── injection.md         # prompt-injection test document
│   └── test_*.py                # one file per module area
├── .gitignore
├── LICENSE                      # MIT
├── pyproject.toml               # metadata, dependencies, entry point, ruff/pytest config
├── README.md
└── TODO.md                      # roadmap and progress
```

## Layers

| Layer | Modules | May depend on |
|---|---|---|
| Interface | `cli.py`, `wizard.py`, `chat.py`, `doctor.py`, `ui.py` | Everything below |
| Domain | `agent.py`, `ingest.py`, `search.py`, `tools/` | `config.py`, `safety.py`, `llm.py` |
| Policy | `safety.py`, `config.py` | Standard library, `pyyaml` |
| Gateway | `llm.py` | `ollama` |

The domain layer has no terminal output. Progress and streaming happen through callbacks (`on_progress`, `on_token`, `on_tool`) that the interface layer supplies. This keeps `agent.py` and `ingest.py` testable without a console.

## Folder responsibilities

### `src/pocket_agent/`

The installable package (`[tool.setuptools.packages.find] where = ["src"]`). The console script `pocket-agent` maps to `pocket_agent.cli:app`.

- **`llm.py`** is the only place that imports `ollama`. Other modules take injectable functions (`embed_fn`, `chat_fn`, `tool_chat_fn`), so tests never need a server.
- **`safety.py`** holds every file-access rule. Tools must call `Guard.check` before touching a path; they must not resolve paths themselves.
- **`config.py`** owns the on-disk layout (`data_dir`, `agent_dir`) and the prompt text appended to every system prompt.

What does not belong here: anything that writes to the user's document folder outside a tool guarded by `Guard`.

### `src/pocket_agent/tools/`

Model-callable tools. Each `Tool` declares a name, a description, the permission level it requires, a parameter map and a function `func(ctx, **arguments) -> str`. Tools return text for the model and never raise to the caller: `run_tool` converts `PermissionDenied` and other exceptions into messages.

To add a tool: define it in `files.py` (or a new module), register it in `ALL_TOOLS`, and call `ctx.guard.check(...)` with the correct permission level.

### `tests/`

pytest suite, one file per area: agent, chat, cli, config, ingest, safety, search, tools. `conftest.py` provides:

- `isolated_home`: an autouse fixture that points `POCKET_AGENT_HOME` at a temp directory.
- `fake_embed`: a deterministic bag-of-words embedder.
- `docs` and `config`: a small document folder and a matching `AgentConfig`.
- `make_pdf`: writes a minimal multi-page PDF without extra dependencies.

### `examples/`

Sample documents for trying the tool. `test_example_folder_ingests` keeps them parseable.

### `docs/`

Developer documentation. The user-facing summary lives in `README.md`.
