# Example folder

`sample-docs/` is a tiny folder you can point an agent at to try pocket-agent.
The files were written for this project and are dedicated to the public domain
(CC0) — copy, change and share them freely.

```bash
pocket-agent new examples/sample-docs --name demo --template manual --yes
pocket-agent ask demo "How often should I descale the coffee machine?"
pocket-agent ask demo "What do I need for the lentil soup?"
pocket-agent ask demo "When is the team meeting?"
```

Try a question that is *not* in the files, too (e.g. "What is the capital of Peru?").
The agent should answer "I couldn't find this in your files." instead of guessing.

In a chat (`pocket-agent chat demo`), type `/sources` after an answer to see exactly
which passages it used.
