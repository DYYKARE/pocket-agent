"""Run the real CLI commands, with Ollama replaced by fakes."""

import pytest
from typer.testing import CliRunner

from pocket_agent import config as cfg
from pocket_agent import llm
from pocket_agent.cli import app

from .conftest import fake_embed

runner = CliRunner()


@pytest.fixture
def fake_ollama(monkeypatch):
    monkeypatch.setattr(llm, "list_models", lambda: ["llama3.2:latest", "nomic-embed-text:latest"])
    monkeypatch.setattr(llm, "embed", lambda texts, model, kind="document": fake_embed(texts))
    monkeypatch.setattr(llm, "chat_stream", lambda model, messages, options=None: iter(["Paris!"]))


@pytest.fixture
def ollama_down(monkeypatch):
    def refuse():
        raise ConnectionError("connection refused")

    monkeypatch.setattr(llm, "list_models", refuse)


def wizard_input(name, folder, template="1", model="1", tools="n", confirm="y"):
    return "\n".join([name, str(folder), template, model, tools, confirm]) + "\n"


def test_new_wizard_creates_and_ingests(fake_ollama, docs):
    result = runner.invoke(app, ["new"], input=wizard_input("notes", docs))
    assert result.exit_code == 0, result.output
    config = cfg.load_config("notes")
    assert config.model == "llama3.2:latest"
    assert config.embed_model == "nomic-embed-text"
    assert config.permission == "read"
    assert "2 added" in result.output


def test_wizard_custom_template_and_retry_bad_answers(fake_ollama, docs, tmp_path):
    answers = [
        "bad name",  # rejected
        "custom-bot",
        str(tmp_path / "missing"),  # rejected
        str(docs),
        "4",  # custom
        "Talk like a pirate.",
        "1",
        "y",  # tools
        "y",
    ]
    result = runner.invoke(app, ["new"], input="\n".join(answers) + "\n")
    assert result.exit_code == 0, result.output
    created = cfg.load_config("custom-bot")
    assert created.system_prompt == "Talk like a pirate."
    assert created.tools is True and created.permission == "read"


def test_wizard_cancel_saves_nothing(fake_ollama, docs):
    result = runner.invoke(app, ["new"], input=wizard_input("notes", docs, confirm="n"))
    assert result.exit_code == 1
    assert cfg.list_agents() == []


def test_wizard_explains_when_ollama_is_down(ollama_down):
    result = runner.invoke(app, ["new"])
    assert result.exit_code == 1
    assert "Can't reach Ollama" in result.output


def test_wizard_explains_missing_embedding_model(monkeypatch):
    monkeypatch.setattr(llm, "list_models", lambda: ["llama3.2:latest"])
    result = runner.invoke(app, ["new"])
    assert "ollama pull nomic-embed-text" in result.output


def test_list_ask_update_delete(fake_ollama, docs):
    runner.invoke(app, ["new"], input=wizard_input("notes", docs))

    result = runner.invoke(app, ["list"])
    assert "notes" in result.output

    result = runner.invoke(app, ["ask", "notes", "What is the capital of France?"])
    assert result.exit_code == 0, result.output
    assert "Paris!" in result.output and "france.md" in result.output

    (docs / "new.md").write_text("A brand new note")
    result = runner.invoke(app, ["update", "notes"])
    assert "1 added" in result.output and "2 unchanged" in result.output

    result = runner.invoke(app, ["delete", "notes"], input="n\n")
    assert result.exit_code == 1 and cfg.list_agents() == ["notes"]
    result = runner.invoke(app, ["delete", "notes"], input="y\n")
    assert result.exit_code == 0 and cfg.list_agents() == []
    assert (docs / "france.md").exists()


def test_chat_loop(fake_ollama, docs):
    runner.invoke(app, ["new"], input=wizard_input("notes", docs))
    result = runner.invoke(app, ["chat", "notes"], input="capital of France?\nexit\n")
    assert result.exit_code == 0, result.output
    assert "Paris!" in result.output


def test_chat_checks_model_is_pulled(fake_ollama, docs, monkeypatch):
    runner.invoke(app, ["new"], input=wizard_input("notes", docs))
    monkeypatch.setattr(llm, "list_models", lambda: ["nomic-embed-text:latest"])
    result = runner.invoke(app, ["chat", "notes"])
    assert result.exit_code == 1
    assert "ollama pull llama3.2:latest" in result.output


def test_unknown_agent():
    result = runner.invoke(app, ["chat", "ghost"])
    assert result.exit_code == 1 and "No agent called" in result.output


def test_log_command(fake_ollama, docs):
    from pocket_agent.safety import write_log

    runner.invoke(app, ["new"], input=wizard_input("notes", docs))
    result = runner.invoke(app, ["log", "notes"])
    assert "has not used any tools" in result.output

    home = cfg.load_config("notes").home
    write_log(home / "actions.log", "read_file", "france.md", True)
    write_log(home / "actions.log", "write_note", "x.md", False, "needs 'write' permission")
    result = runner.invoke(app, ["log", "notes"])
    assert "read_file" in result.output and "denied" in result.output
