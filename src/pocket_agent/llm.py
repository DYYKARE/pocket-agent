"""A thin wrapper around the `ollama` Python package.

Keeping every Ollama call in one small file makes the rest of the code
easier to read, and lets the tests swap these functions for fakes
(so the tests run without Ollama installed).

Ollama's address can be changed with the OLLAMA_HOST environment variable
(default: http://localhost:11434). The `ollama` package reads it for us.
"""

from __future__ import annotations

from collections.abc import Iterator

import ollama


def normalize(model: str) -> str:
    """'llama3.2' and 'llama3.2:latest' are the same model in Ollama."""
    return model if ":" in model else f"{model}:latest"


def list_models() -> list[str]:
    """Names of the models already pulled into Ollama.

    Raises ConnectionError if Ollama is not running.
    """
    response = ollama.list()
    return sorted(m.model for m in response.models if m.model)


def is_embedding_model(name: str) -> bool:
    """A simple guess based on the name (e.g. nomic-embed-text, mxbai-embed-large)."""
    return "embed" in name.lower()


def check_ollama(*models: str) -> list[str]:
    """Check Ollama is running and the given models are pulled.

    Returns a list of problems, each with a suggested fix.
    An empty list means everything is fine.
    """
    try:
        installed = {normalize(m) for m in list_models()}
    except Exception:  # connection refused, timeout, ...
        message = (
            "Can't reach Ollama. Is it running?\n"
            "  Fix: install it from https://ollama.com and start it "
            "(open the Ollama app, or run `ollama serve`)."
        )
        return [message]
    problems = []
    for model in models:
        if normalize(model) not in installed:
            problems.append(f"Model '{model}' is not pulled.\n  Fix: ollama pull {model}")
    return problems


def embed(texts: list[str], model: str) -> list[list[float]]:
    """Turn texts into embedding vectors (one vector per text)."""
    if not texts:
        return []
    response = ollama.embed(model=model, input=texts)
    return [list(v) for v in response.embeddings]


def chat_stream(model: str, messages: list[dict]) -> Iterator[str]:
    """Ask the model and yield the answer piece by piece as it is generated."""
    for part in ollama.chat(model=model, messages=messages, stream=True):
        text = part.message.content
        if text:
            yield text


def chat_with_tools(model: str, messages: list[dict], tools: list[dict]) -> dict:
    """One (non-streaming) chat call that may return tool calls.

    Returns {"content": str, "tool_calls": [{"name": str, "arguments": dict}, ...]}

    Raises ToolsNotSupported if the model can't use tools.
    """
    try:
        response = ollama.chat(model=model, messages=messages, tools=tools)
    except ollama.ResponseError as error:
        if "tool" in str(error).lower():
            raise ToolsNotSupported(str(error)) from error
        raise
    message = response.message
    calls = [
        {"name": call.function.name, "arguments": dict(call.function.arguments or {})}
        for call in (message.tool_calls or [])
    ]
    return {"content": message.content or "", "tool_calls": calls}


class ToolsNotSupported(Exception):
    """The chosen model does not support tool calling."""
