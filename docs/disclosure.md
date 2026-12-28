# AI-usage disclosure

One line per work session: the week, the tool and what it did, and how the result was checked.

Format: `- WNN · <tool and model> · Used for: <what it did> · Checked by: <how you checked it; what you changed or rejected>`

## My log

- W09 · Claude (Opus 5.6) · Used for: the CI workflow, this file, and the .gitignore entries for secrets and run logs · Checked by: the agent ran the 14 tests in a clean Python 3.12 environment; TODO(Ori): add your own check
- W09 · Claude (Opus 5.6) · Used for: drafting `docs/spec.md`, `AGENTS.md`, `GLOSSARY.md` and the `check-physics` skill (M3) · Checked by: the agent computed the SC3 and SC4 numbers separately from the simulator; TODO(Ori): add your own check
