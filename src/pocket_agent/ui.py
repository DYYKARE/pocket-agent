"""Small terminal helpers shared by the CLI and the wizard."""

from __future__ import annotations

from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn

from . import llm
from .config import AgentConfig
from .ingest import IngestResult, ingest

console = Console()


def ensure_ollama_ready(*models: str) -> bool:
    """Print clear fixes if Ollama isn't running or a model is missing."""
    problems = llm.check_ollama(*models)
    for problem in problems:
        console.print(f"[red]✗[/red] {problem}")
    return not problems


def ingest_with_progress(config: AgentConfig) -> IngestResult:
    """Run ingest() and show a progress bar while it works."""
    with Progress(
        TextColumn("[bold blue]Reading files"),
        BarColumn(),
        MofNCompleteColumn(),
        TextColumn("{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("", total=None)

        def on_progress(name: str, done: int, total: int) -> None:
            progress.update(task, completed=done, total=total, description=name)

        result = ingest(config, on_progress=on_progress)

    console.print(f"[green]✓[/green] {result.summary()}")
    for name, error in result.failed.items():
        console.print(f"  [yellow]![/yellow] Could not read {name}: {error}")
    return result
