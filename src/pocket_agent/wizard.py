"""The interactive `pocket-agent new` wizard.

It asks a few questions, saves agent.yaml and reads the folder:
  1. Agent name
  2. Folder to use
  3. What the agent is for (template)
  4. Which Ollama model to use
  5. Confirm -> ingest files with a progress bar
(plus one optional yes/no: let the agent use read-only tools)
"""

from __future__ import annotations

from pathlib import Path

from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from . import llm
from .config import TEMPLATE_LABELS, TEMPLATES, AgentConfig, agent_dir, is_valid_name, save_config
from .ui import console, ingest_with_progress

PREFERRED_EMBED_MODEL = "nomic-embed-text"


def run_wizard() -> AgentConfig | None:
    """Ask the questions and create the agent. Returns None if cancelled."""
    console.print(Panel("Let's create a local AI agent. Press Ctrl+C at any time to cancel."))

    # Check Ollama first, so we don't ask questions and then fail.
    try:
        installed = llm.list_models()
    except Exception:
        console.print(f"[red]✗[/red] {llm.check_ollama()[0]}")
        return None

    chat_models = [m for m in installed if not llm.is_embedding_model(m)]
    embed_model = pick_embedding_model(installed)
    if not chat_models:
        console.print(
            "[red]✗[/red] No chat models installed in Ollama.\n"
            "  Fix: ollama pull llama3.2   (small and fast; see README for others)"
        )
        return None
    if embed_model is None:
        console.print(
            "[red]✗[/red] No embedding model installed (needed to search your files).\n"
            f"  Fix: ollama pull {PREFERRED_EMBED_MODEL}"
        )
        return None

    name = ask_name()
    folder = ask_folder()
    template, system_prompt = ask_template()
    model = ask_choice("Which model should the agent use?", chat_models)
    tools = Confirm.ask(
        "   Let the agent search and open files by itself (tools, read-only)?", default=False
    )

    config = AgentConfig(
        name=name,
        folder=str(folder),
        model=model,
        embed_model=embed_model,
        template=template,
        system_prompt=system_prompt,
        tools=tools,
    )

    # Step 5: confirm
    show_summary(config)
    if not Confirm.ask("Create this agent?", default=True):
        console.print("Cancelled. Nothing was saved.")
        return None

    path = save_config(config)
    console.print(f"[green]✓[/green] Saved settings to {path}")
    ingest_with_progress(config)
    console.print(
        f"\nDone! Start chatting with:  [bold]pocket-agent chat {name}[/bold]\n"
        f"Your agent is [bold]read-only[/bold]: it can read files in {folder} and nothing else."
    )
    return config


def pick_embedding_model(installed: list[str]) -> str | None:
    """Prefer nomic-embed-text, otherwise any installed embedding model."""
    for model in installed:
        if llm.normalize(model) == llm.normalize(PREFERRED_EMBED_MODEL):
            return PREFERRED_EMBED_MODEL
    embedders = [m for m in installed if llm.is_embedding_model(m)]
    return embedders[0] if embedders else None


# --- the individual questions ----------------------------------------------


def ask_name() -> str:
    while True:
        name = Prompt.ask("[bold]1.[/bold] Agent name (e.g. my-notes)").strip()
        if not is_valid_name(name):
            console.print("  Use letters, digits, '-' or '_' only (no spaces).")
        elif (agent_dir(name) / "agent.yaml").exists():
            console.print(f"  An agent called {name!r} already exists. Pick another name.")
        else:
            return name


def ask_folder() -> Path:
    while True:
        answer = Prompt.ask("[bold]2.[/bold] Folder with your files").strip().strip("'\"")
        folder = Path(answer).expanduser().resolve()
        if not folder.is_dir():
            console.print(f"  Folder not found: {folder}")
        elif folder == Path.home().resolve() or folder == Path(folder.anchor):
            # Indexing a whole home folder or disk is slow and risky.
            console.print("  Please pick a more specific folder (not your whole home or disk).")
        else:
            return folder


def ask_template() -> tuple[str, str]:
    """Returns (template_key, system_prompt)."""
    keys = list(TEMPLATE_LABELS)
    label = ask_choice(
        "[bold]3.[/bold] What is the agent for?", [TEMPLATE_LABELS[k] for k in keys], number=False
    )
    key = keys[[TEMPLATE_LABELS[k] for k in keys].index(label)]
    if key == "custom":
        instructions = Prompt.ask("  Write the agent's instructions").strip()
        return key, instructions or TEMPLATES["qa"]
    return key, TEMPLATES[key]


def ask_choice(question: str, options: list[str], number: bool = True) -> str:
    """Show a numbered list and return the chosen option."""
    if number:
        question = f"[bold]4.[/bold] {question}"
    console.print(question)
    for i, option in enumerate(options, start=1):
        console.print(f"   {i}) {option}")
    choices = [str(i) for i in range(1, len(options) + 1)]
    answer = Prompt.ask("  Choose a number", choices=choices, default="1")
    return options[int(answer) - 1]


def show_summary(config: AgentConfig) -> None:
    table = Table(title="New agent", show_header=False)
    table.add_row("Name", config.name)
    table.add_row("Folder", config.folder)
    table.add_row("Purpose", TEMPLATE_LABELS[config.template])
    table.add_row("Model", config.model)
    table.add_row("Embeddings", config.embed_model)
    table.add_row("Tools", "on (read-only)" if config.tools else "off")
    table.add_row("Permission", "read-only")
    console.print(table)
