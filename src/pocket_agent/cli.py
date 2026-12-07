"""The `pocket-agent` command line.

Each function decorated with @app.command() becomes a sub-command,
e.g. `def chat(...)` -> `pocket-agent chat <name>`.
"""

from __future__ import annotations

import typer
from rich.markup import escape
from rich.prompt import Prompt
from rich.table import Table

from . import __version__
from . import config as cfg
from .ingest import indexed_files
from .ui import console, ensure_ollama_ready, ingest_with_progress

app = typer.Typer(
    help="Create local AI agents that chat with your files. Runs offline on Ollama.",
    no_args_is_help=True,
    add_completion=False,
)


def load_or_exit(name: str) -> cfg.AgentConfig:
    try:
        return cfg.load_config(name)
    except (FileNotFoundError, ValueError) as error:
        console.print(f"[red]✗[/red] {error}")
        raise typer.Exit(1) from None


def make_agent(config: cfg.AgentConfig):
    """Check Ollama is ready, then create the Agent."""
    if not ensure_ollama_ready(config.model, config.embed_model):
        raise typer.Exit(1)
    from .agent import Agent  # imported late: loading ChromaDB takes a moment

    return Agent(config)


@app.command()
def new(
    folder: str = typer.Argument(None, help="Folder with your files (asked if missing)."),
    name: str = typer.Option(None, "--name", "-n", help="Agent name (default: from folder)."),
    template: str = typer.Option(None, "--template", "-t", help="qa, notes or manual."),
    instructions: str = typer.Option(None, "--instructions", help="Your own instructions."),
    model: str = typer.Option(None, "--model", "-m", help="Ollama chat model to use."),
    tools: bool = typer.Option(None, "--tools/--no-tools", help="Let the agent use tools."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Use defaults, don't ask anything."),
) -> None:
    """Create a new agent: a short wizard, or fully from options (with --yes)."""
    from .wizard import Answers, WizardError, run_wizard

    given = Answers(
        folder=folder,
        name=name,
        template=template,
        instructions=instructions,
        model=model,
        tools=tools,
        yes=yes,
    )
    try:
        created = run_wizard(given)
    except WizardError as error:
        console.print(f"[red]✗[/red] {error}")
        raise typer.Exit(1) from None
    except (KeyboardInterrupt, EOFError):
        console.print("\nCancelled.")
        raise typer.Exit(1) from None
    if created is None:
        raise typer.Exit(1)


@app.command()
def doctor() -> None:
    """Check that everything is set up correctly, and say how to fix what isn't."""
    from .doctor import run_doctor

    if not run_doctor():
        raise typer.Exit(1)


@app.command("list")
def list_command() -> None:
    """Show all agents."""
    names = cfg.list_agents()
    if not names:
        console.print("No agents yet. Create one with: [bold]pocket-agent new[/bold]")
        return
    table = Table("Name", "Folder", "Model", "Permission", "Files")
    for name in names:
        try:
            c = cfg.load_config(name)
        except Exception as error:
            table.add_row(name, f"[red]broken config: {error}[/red]", "", "", "")
            continue
        table.add_row(c.name, c.folder, c.model, c.permission, str(len(indexed_files(c))))
    console.print(table)


@app.command()
def chat(name: str) -> None:
    """Start chatting with an agent (type 'exit' to stop)."""
    config = load_or_exit(name)
    agent = make_agent(config)
    console.print(
        f"Chatting with [bold]{name}[/bold] about {config.folder}\n"
        "[dim]Type 'exit' or press Ctrl+D to stop.[/dim]\n"
    )
    while True:
        try:
            question = Prompt.ask("[bold green]You[/bold green]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print()
            break
        if question.lower() in {"exit", "quit", ":q"}:
            break
        if not question:
            continue
        console.print(f"[bold blue]{name}[/bold blue]: ", end="")
        answer = agent.ask(question, on_token=print_token, on_tool=print_tool)
        console.print()
        print_sources(answer.sources)
        console.print()


@app.command()
def ask(name: str, question: str) -> None:
    """Ask one question and print the answer (good for scripts)."""
    config = load_or_exit(name)
    agent = make_agent(config)
    answer = agent.ask(question, on_token=print_token, on_tool=print_tool)
    console.print()
    print_sources(answer.sources)


@app.command()
def update(name: str) -> None:
    """Re-read the agent's folder (only new or changed files are processed)."""
    config = load_or_exit(name)
    if not ensure_ollama_ready(config.embed_model):
        raise typer.Exit(1)
    try:
        ingest_with_progress(config)
    except FileNotFoundError as error:
        console.print(f"[red]✗[/red] {error}")
        raise typer.Exit(1) from None


@app.command()
def delete(
    name: str,
    yes: bool = typer.Option(False, "--yes", "-y", help="Don't ask for confirmation."),
) -> None:
    """Remove an agent. Your original files are never touched."""
    config = load_or_exit(name)
    console.print(
        f"This removes the agent [bold]{name}[/bold] (its settings, search index and log).\n"
        f"Your files in {config.folder} will [bold]not[/bold] be touched."
    )
    if not yes and not typer.confirm("Delete this agent?", default=False):
        console.print("Cancelled.")
        raise typer.Exit(1)
    cfg.delete_agent(name)
    console.print(f"[green]✓[/green] Agent {name} deleted.")


@app.command()
def log(
    name: str,
    last: int = typer.Option(50, "--last", "-n", help="How many recent actions to show."),
) -> None:
    """Show what the agent did: every file action, allowed or denied."""
    from .safety import read_log

    config = load_or_exit(name)
    entries = read_log(config.home / "actions.log")
    if not entries:
        console.print(f"Agent {name} has not used any tools yet.")
        return
    table = Table("Time", "Tool", "Path", "Result", "Reason")
    for entry in entries[-last:]:
        allowed = entry["result"] == "allowed"
        result = "[green]allowed[/green]" if allowed else "[red]denied[/red]"
        table.add_row(
            entry["time"],
            entry["tool"],
            escape(entry["path"]),
            result,
            escape(entry.get("reason", "")),
        )
    console.print(table)


@app.command()
def version() -> None:
    """Show the installed version."""
    console.print(f"pocket-agent {__version__}")


# --- printing helpers --------------------------------------------------------


def print_token(text: str) -> None:
    # markup=False: the model's text could contain [brackets] that rich would
    # otherwise try to read as colour codes.
    console.print(text, end="", markup=False, highlight=False)


def print_tool(description: str, allowed: bool) -> None:
    mark = "[green]✓[/green]" if allowed else "[red]✗ denied[/red]"
    console.print(f"\n[dim]  tool: {escape(description)}[/dim] {mark}", highlight=False)


def print_sources(sources: list[str]) -> None:
    if sources:
        console.print("[dim]Sources:[/dim]")
        for number, source in enumerate(sources, start=1):
            console.print(f"[dim]  [{number}] {escape(source)}[/dim]", highlight=False)


if __name__ == "__main__":
    app()
