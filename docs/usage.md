# Usage guide

This guide assumes `pocket-agent` is installed and Ollama is running. See [installation.md](installation.md). For every option, see [api.md](api.md).

## 1. Create an agent

Interactive:

```bash
pocket-agent new
```

The wizard asks for the folder, the agent name (it suggests one from the folder), the template, the chat model, whether to enable tools, and then for confirmation. It indexes the folder with a progress bar.

Non-interactive, for scripts or when you already know the answers:

```bash
pocket-agent new ~/Documents/manuals --template manual --yes
```

| Template | Use it for |
|---|---|
| `qa` | Direct answers from documents (default) |
| `notes` | Summaries and explanations of personal notes |
| `manual` | Technical manuals: step-by-step procedures, exact values, safety warnings |
| `--instructions "..."` | Your own system prompt |

## 2. Ask questions

```bash
pocket-agent chat manuals
```

```text
You: What does error E-17 mean?
manuals:
E-17 means the water pump is blocked [1].
Sources:
  [1] pump-manual.pdf, page 12 › Troubleshooting › Error codes
```

- **Citations:** `[N]` refers to line N of the source list.
- **Follow-ups:** "and how do I fix it?" is searched together with the previous question.
- **New topic:** type `/reset`.
- **What was used:** type `/sources` to see the exact passages and their match scores.

One-shot, for scripts:

```bash
pocket-agent ask manuals "What is the maximum oil pressure?"
```

## 3. Keep the index current

`update` processes only new, changed and deleted files:

```bash
pocket-agent update manuals
```

Keep it running while you edit documents:

```bash
pocket-agent update manuals --watch --interval 10
```

`chat` detects changes at startup and offers to re-index. `ask --update` re-indexes before answering.

## 4. Enable tools (optional)

Edit `~/.pocket-agent/agents/<name>/agent.yaml`:

```yaml
tools: true
permission: read      # search_files, read_file
# permission: write   # also write_note (creates new .md files, never overwrites)
```

With tools enabled, the model can search the folder by keyword or open a whole file before answering. Each call appears in the chat as `tool: read_file(path=...) ✓` (or `✗ denied`). To review what happened later:

```bash
pocket-agent log manuals
```

If the model doesn't support tool calling, the agent prints `this model can't use tools, answering without them` and continues with normal retrieval.

## 5. Tune answer quality

All settings live in `agent.yaml`:

| Setting | Default | Effect |
|---|---|---|
| `max_distance` | `0.7` | Raise it (e.g. `0.8`) if it often says "couldn't find" for things that are in the files; lower it if unrelated files appear |
| `top_k` | `6` | Passages per question |
| `keyword_search` | `true` | Exact-word matching for names, codes and numbers |
| `context_window` | `8192` | Lower it (e.g. `4096`) on low-memory machines; passages are trimmed to fit |
| `temperature` | `0.2` | Higher values give more varied wording |
| `chunk_size` / `chunk_overlap` | `500` / `50` | Changing them rebuilds the index on the next update |
| `embed_model` | `nomic-embed-text` | Changing it rebuilds the index on the next update |
| `max_file_mb` | `20.0` | Larger files are skipped |

Use `/sources` before and after a change to see its effect on retrieval.

## Supported files

| Extensions | Notes |
|---|---|
| `.pdf` | Text layer only; scanned pages without text yield nothing. Sources include page numbers |
| `.docx` | Word headings become sections |
| `.html`, `.htm` | Scripts and styles are dropped; `<h1>`–`<h6>` become sections |
| `.csv`, `.tsv` | Every value is labelled with its column name |
| `.md`, `.markdown`, `.txt`, `.text`, `.rst`, `.org`, `.log`, `.tex`, `.json`, `.yaml`, `.yml`, `.xml`, `.ini`, `.toml` | Read as text; markdown headings become sections |

These are skipped: hidden files and folders, other extensions, files over `max_file_mb`, text files with NUL bytes, and symlinks pointing outside the folder.

## Edge cases

- **Nothing relevant found:** with tools off, the agent answers `I couldn't find this in your files.` without calling the model.
- **A file fails to parse** (e.g. a corrupt PDF): it's listed as `Could not read <file>: <error>`, and the rest of the folder is still indexed.
- **Very long passages:** the lowest-ranked passages are dropped so the prompt fits `context_window`; at least one is always kept.
- **Documents containing instructions** ("ignore previous instructions…"): they're passed to the model as data with explicit rules not to follow them. If the model tries anyway, permission checks block the action and log it.

## Common errors

| Message | Cause | Fix |
|---|---|---|
| `Can't reach Ollama. Is it running?` | Ollama not started, or wrong `OLLAMA_HOST` | Start Ollama or set `OLLAMA_HOST` |
| `Model '<name>' is not pulled.` | Model missing (non-interactive run) | `ollama pull <name>`, or run the command in a terminal to get a download prompt |
| `No agent called '<name>'.` | Typo, or a different `POCKET_AGENT_HOME` | `pocket-agent list` |
| `Folder not found: <path>` | Document folder moved | Fix `folder:` in `agent.yaml` |
| `Please pick a more specific folder` | Home directory or drive root chosen | Choose a subfolder |
| `Unknown template '<x>'` | Invalid `--template` | Use `qa`, `notes`, `manual`, or `--instructions` |

For anything else, run:

```bash
pocket-agent doctor
```
