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


OLLAMA_DOWN = (
    "Can't reach Ollama. Is it running?\n"
    "  Fix: install it from https://ollama.com and start it "
    "(open the Ollama app, or run `ollama serve`)."
)


def missing_models(*models: str) -> list[str] | None:
    """Which of `models` are not pulled yet. None if Ollama can't be reached."""
    try:
        installed = {normalize(m) for m in list_models()}
    except Exception:  # connection refused, timeout, ...
        return None
    return [m for m in models if normalize(m) not in installed]


def check_ollama(*models: str) -> list[str]:
    """Check Ollama is running and the given models are pulled.

    Returns a list of problems, each with a suggested fix.
    An empty list means everything is fine.
    """
    missing = missing_models(*models)
    if missing is None:
        return [OLLAMA_DOWN]
    return [f"Model '{m}' is not pulled.\n  Fix: ollama pull {m}" for m in missing]


# Some embedding models search much better when told whether a text is a
# document being stored or a question being asked. (See each model's page
# on ollama.com.) Models not listed here get no prefix.
EMBED_PREFIXES: dict[str, tuple[str, str]] = {
    # model name start: (prefix for documents, prefix for questions)
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "mxbai-embed-large": ("", "Represent this sentence for searching relevant passages: "),
}


def embed_prefix(model: str, kind: str) -> str:
    for name, (doc_prefix, query_prefix) in EMBED_PREFIXES.items():
        if model.startswith(name):
            return query_prefix if kind == "query" else doc_prefix
    return ""


def embed(texts: list[str], model: str, kind: str = "document") -> list[list[float]]:
    """Turn texts into embedding vectors (one vector per text).

    kind is "document" (text being stored) or "query" (a user question).
    """
    if not texts:
        return []
    prefix = embed_prefix(model, kind)
    response = ollama.embed(model=model, input=[prefix + t for t in texts])
    return [list(v) for v in response.embeddings]


def chat_stream(model: str, messages: list[dict], options: dict | None = None) -> Iterator[str]:
    """Ask the model and yield the answer piece by piece as it is generated.

    options: e.g. {"num_ctx": 8192, "temperature": 0.2}. num_ctx matters:
    without it Ollama may silently cut off the start of a long prompt
    (which is where the documents are!).
    """
    for part in ollama.chat(model=model, messages=messages, stream=True, options=options):
        text = part.message.content
        if text:
            yield text


def chat_once(model: str, messages: list[dict], options: dict | None = None) -> str:
    """One non-streaming chat call; returns the whole reply text."""
    response = ollama.chat(model=model, messages=messages, options=options)
    return response.message.content or ""


def chat_with_tools(
    model: str, messages: list[dict], tools: list[dict], options: dict | None = None
) -> dict:
    """One (non-streaming) chat call that may return tool calls.

    Returns {"content": str, "tool_calls": [{"name": str, "arguments": dict}, ...]}

    Raises ToolsNotSupported if the model can't use tools.
    """
    try:
        response = ollama.chat(model=model, messages=messages, tools=tools, options=options)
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


def pull(model: str, on_progress=None) -> None:
    """Download a model into Ollama.

    on_progress(status, completed_bytes, total_bytes) is called as it goes.
    """
    for update in ollama.pull(model, stream=True):
        if on_progress:
            on_progress(update.status or "", update.completed or 0, update.total or 0)


# Models we suggest when nothing is installed yet (name, size, description).
RECOMMENDED_CHAT_MODELS = [
    ("llama3.2", "2.0 GB", "small and fast, fine on 8 GB RAM, supports tools"),
    ("qwen2.5:7b", "4.7 GB", "better answers, needs about 16 GB RAM, supports tools"),
    ("qwen2.5:3b", "1.9 GB", "small, good with many languages"),
]
RECOMMENDED_EMBED_MODEL = ("nomic-embed-text", "274 MB")


class ToolsNotSupported(Exception):
    """The chosen model does not support tool calling."""
