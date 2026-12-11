# Installation

## Prerequisites

| Requirement | Details |
|---|---|
| Python | 3.10 or newer (`requires-python = ">=3.10"`) |
| Model server | Ollama, installed and running at `http://localhost:11434` or at `OLLAMA_HOST`. Or an OpenAI-compatible server (LM Studio, llama.cpp) |
| Tesseract (optional) | Only for reading scanned PDFs, together with the `ocr` extra |
| Disk | Room for models: `nomic-embed-text` is 274 MB; `llama3.2` is 2.0 GB, `qwen2.5:7b` 4.7 GB, `qwen2.5:3b` 1.9 GB |
| RAM | About 8 GB for `llama3.2`, about 16 GB for `qwen2.5:7b` (these are the wizard's own hints) |

No database server, API key or network service other than the model server is needed.

## The desktop app

No Python needed. The app does the rest of the setup itself: it checks the computer, recommends a model, shows how to install Ollama (and can start it), downloads the models and reads your folder.

1. Download the file for your system from the [releases page](https://github.com/antwnakys/pocket-agent/releases). The `App` workflow (`.github/workflows/app.yml`) builds and attaches them for every version tag:

   | System | File | Open it |
   |---|---|---|
   | Windows 10/11 | `pocket-agent-windows.zip` | Unzip, open the folder, double-click `pocket-agent.exe` |
   | macOS (Apple Silicon, M1 and newer) | `pocket-agent-macos.dmg` | Open the dmg, drag `pocket-agent` to Applications, open it |
   | Linux | `pocket-agent-linux.tar.gz` | `tar -xzf pocket-agent-linux.tar.gz && ./pocket-agent/pocket-agent` (opens in your browser) |

2. The apps are not signed (signing costs money every year), so the first start shows a warning:
   - **Windows:** "Windows protected your PC" → **More info** → **Run anyway**.
   - **macOS:** "can't be opened" → **System Settings → Privacy & Security** → scroll down → **Open Anyway**.

3. Follow the steps in the window.

Where the app keeps messages when it has no terminal (Windows): `~/.pocket-agent/app.log`.

### The app from Python

If `pocket-agent` is installed with pip (below), the same app opens in your browser with:

```bash
pocket-agent app
```

To get its own window instead of a browser tab, install the `desktop` extra ([pywebview](https://pywebview.flowrl.com/); on Linux it also needs GTK or Qt) and start `pocket-agent-app`:

```bash
pip install "pocket-agent-ai[desktop] @ git+https://github.com/antwnakys/pocket-agent.git"
```

```bash
pocket-agent-app
```

Without pywebview, `pocket-agent-app` opens the browser.

### Build the app yourself

```bash
pip install ".[desktop]" pyinstaller
```

```bash
python packaging/build.py
```

The app is in `dist/`. Check it with `dist/pocket-agent/pocket-agent --self-test` (macOS: `dist/pocket-agent.app/Contents/MacOS/pocket-agent --self-test`). PyInstaller only builds for the system it runs on.

## Install for use

The package is not on PyPI yet. When it is, its name will be `pocket-agent-ai` (`pip install pocket-agent-ai`); the command it installs is still `pocket-agent`.

1. Install and start Ollama from [ollama.com](https://ollama.com).
2. Install `pocket-agent`:

   ```bash
   pip install git+https://github.com/antwnakys/pocket-agent.git
   ```

3. Create an agent. The wizard downloads the embedding model and a chat model if they are missing:

   ```bash
   pocket-agent new
   ```

To read scanned PDFs, also install [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) and the `ocr` extra (`pytesseract`, `pypdfium2`):

```bash
pip install "pocket-agent-ai[ocr] @ git+https://github.com/antwnakys/pocket-agent.git"
```

To pull models yourself instead:

```bash
ollama pull nomic-embed-text
```

```bash
ollama pull llama3.2
```

## Install for development

1. Clone the repository:

   ```bash
   git clone https://github.com/antwnakys/pocket-agent.git
   cd pocket-agent
   ```

2. Create a virtual environment and install with dev extras (`pytest`, `pytest-cov`, `ruff`):

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

3. Run the tests. They use fake models and don't need Ollama:

   ```bash
   pytest
   ```

## Environment variables

There is no `.env` file. These variables change runtime behaviour:

| Variable | Default | Effect |
|---|---|---|
| `POCKET_AGENT_HOME` | `~/.pocket-agent` | Where agent settings, vector stores, indexes and logs are stored |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server address, read by the `ollama` client |
| `POCKET_AGENT_PROVIDER` | `ollama` | Server type for `new` and `doctor` when no agent says otherwise: `ollama` or `openai` |
| `POCKET_AGENT_BASE_URL` | `http://localhost:1234/v1` | Server address for `openai` (LM Studio's default) |
| `OPENAI_API_KEY` | — | Sent as a bearer token to OpenAI-compatible servers that require one; local servers ignore it |

An agent's own `provider` and `base_url` in `agent.yaml` take precedence over the two `POCKET_AGENT_*` variables.

```bash
export POCKET_AGENT_HOME="$HOME/agents-data"
export OLLAMA_HOST="http://192.168.1.20:11434"
```

## Verify the installation

```bash
pocket-agent version
```

```bash
pocket-agent-app --self-test
```

`--self-test` starts the app's server, loads its page, stores and finds one item in a throwaway search database, and exits with code 0 if all of that worked.

```bash
pocket-agent doctor
```

`doctor` checks the Python version, the model server, installed chat and embedding models, OCR, and every agent (config, folder, models, index freshness). It exits with code 1 if anything is broken and prints the fix next to each failed check.

End-to-end check with the bundled sample folder:

```bash
pocket-agent new examples/sample-docs --name demo --yes
pocket-agent ask demo "When is the weekly team meeting?"
```

The answer should cite `team-notes.txt`.

## Uninstall

```bash
pip uninstall pocket-agent-ai
```

Agent data is not removed by `pip`. Delete agents with `pocket-agent delete <name>`, or remove the `POCKET_AGENT_HOME` directory.
