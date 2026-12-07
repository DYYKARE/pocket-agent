# pocket-agent

## 📚 Documentation
| | |
|---|---|
| [⚙️ Architecture](docs/architecture.md) | System design, components and flow |
| [📁 Structure](docs/structure.md) | Project organization and responsibilities |
| [🚀 Installation](docs/installation.md) | Requirements and steps to run the project |
| [🧠 Technical decisions](docs/decisions.md) | Trade-offs and design justifications |
| [📖 Usage guide](docs/usage.md) | How to use the project, flows and examples |
| [🔌 CLI reference](docs/api.md) | Every command, argument, option and exit code |
| [🧪 Testing](docs/testing.md) | How to run tests and coverage strategy |

---

## Description

`pocket-agent` is a Python CLI that turns a folder of documents into a local question-answering agent.

- **What it does:** indexes `.pdf`, `.docx`, `.md`, `.txt`, `.html`, `.csv` and other text files into a per-agent vector store. It answers questions with a local [Ollama](https://ollama.com) model and cites the file, page and section behind every statement.
- **What problem it solves:** you can ask questions about private documents without sending them to a cloud service, and without an agent that can change or delete your files. Agents are read-only by default, sandboxed to their folder, and every tool action is logged.
- **Real use case:** technicians querying equipment manuals (`--template manual` quotes exact values and repeats safety warnings), or anyone searching their own notes, reports and spreadsheets offline.

## Quick start

```bash
pocket-agent new examples/sample-docs --name demo --template manual --yes
pocket-agent ask demo "How often should the coffee machine be descaled?"
```

```text
Descale the machine every 2 months, or every month in a hard-water area [1].
Sources:
  [1] coffee-machine-manual.md › BrewMate 300 — User Manual › Descaling
```

For an interactive session with `/sources`, `/reset` and `/update`:

```bash
pocket-agent chat demo
```

## Technologies used

| Category | Technology | Role |
|---|---|---|
| Language | Python ≥ 3.10 | Runtime |
| LLM runtime | Ollama, via the `ollama` package | Chat, embeddings, tool calling, model downloads |
| Vector store | `chromadb` (`PersistentClient`) | One on-disk collection per agent, cosine distance |
| Keyword search | Standard library (`search.py`) | BM25 index and reciprocal rank fusion |
| Document parsing | `pypdf`, `python-docx`, `html.parser`, `csv` | Text extraction |
| CLI and terminal UI | `typer`, `rich` | Commands, prompts, progress bars, live markdown |
| Configuration | `pyyaml` | One `agent.yaml` per agent |
| Tooling | `pytest`, `ruff`, GitHub Actions | Tests, lint, CI on Python 3.10 and 3.12 |

## Quick installation

1. Install and start [Ollama](https://ollama.com).
2. Install the package:

   ```bash
   pip install git+https://github.com/antwnakys/pocket-agent.git
   ```

3. Run `pocket-agent new`. It downloads any missing models for you.

Full steps, verification and development setup: [docs/installation.md](docs/installation.md).

## Architecture (summary)

A Typer CLI (`cli.py`) drives three pipelines.

- **Ingest** (`ingest.py`) walks the folder, extracts text, cuts it into chunks that follow headings and paragraphs, and embeds the chunks with Ollama into ChromaDB. A SHA-256 index means only changed files are processed again.
- **Answer** (`agent.py`) runs a vector search and a BM25 keyword search (`search.py`), merges the results with reciprocal rank fusion, filters out irrelevant passages, and sends numbered passages to the model, which streams back a cited answer.
- **Tools** (`tools/`), when enabled, go through a `Guard` (`safety.py`) that enforces permission level and folder sandbox, and logs every call.

Details: [docs/architecture.md](docs/architecture.md).

## Project structure

```text
src/pocket_agent/
├── cli.py         # commands
├── wizard.py      # `new` wizard
├── chat.py        # chat loop
├── config.py      # AgentConfig, templates, prompt rules
├── ingest.py      # extract, chunk, embed, index
├── search.py      # BM25 + rank fusion
├── agent.py       # retrieval and answering
├── llm.py         # Ollama wrapper
├── safety.py      # permissions, sandbox, action log
├── doctor.py      # setup diagnostics
├── ui.py          # console rendering
└── tools/         # search_files, read_file, write_note
tests/             # pytest suite (no Ollama needed)
examples/          # sample document folder
```

Full tree and responsibilities: [docs/structure.md](docs/structure.md).

## License

MIT. See [LICENSE](LICENSE).
