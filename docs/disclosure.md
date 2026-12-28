# AI-usage disclosure

One line per work session: the week, the tool and what it did, and how the result was checked.

Format: `- WNN · <tool and model> · Used for: <what it did> · Checked by: <how you checked it; what you changed or rejected>`

## My log

- W09 · Claude (Opus 5.6) · Used for: the CI workflow, this file, and the .gitignore entries for secrets and run logs · Checked by: the agent ran the 14 tests in a clean Python 3.12 environment; TODO(Ori): add your own check
- W09 · Claude (Opus 5.6) · Used for: drafting `docs/spec.md`, `AGENTS.md`, `GLOSSARY.md` and the `check-physics` skill (M3) · Checked by: the agent computed the SC3 and SC4 numbers separately from the simulator; Ori read `AGENTS.md` and `GLOSSARY.md` and accepted them, approved the spec, then asked for the agent to choose the number and positions of the microphones
- W09 · Claude (Opus 5.6) · Used for: writing Ori's changes (movable microphones, several box sizes) into `docs/spec.md` and `GLOSSARY.md` · Checked by: TODO(Ori): add your own check
- W09 · Claude (Opus 5.6) · Used for: motion and ground reflection in `sim/engine.py`, with tests for SC3 and SC4 written first · Checked by: the agent broke the physics on purpose three ways and the tests caught each one; TODO(Ori): add your own check
- W09 · Claude (Opus 5.6) · Used for: the scenario suites, the scorer, the input limits and the held-out seal, and a faster direction search · Checked by: the agent confirmed that the faster search gives the same suite scores; TODO(Ori): add your own check
- W09 · Claude (Opus 5.6) · Used for: the MCP server `drone_server.py`, its boundary tests and the move to a uv project (M4) · Checked by: the agent called both tools with the checker from Tutorial 8; Ori connected the server to Copilot and approved both tool calls
- W09 · GitHub Copilot CLI (GPT-6 Luna, sandbox on) · Used for: finding the worst development flight through the two `drone-ground` tools; it answered medium-2, 13.99 degrees · Checked by: a separate run of the ground gave the same flight and number. Two earlier tries failed: once the sandbox was off, and once Copilot had not loaded the server and said so instead of inventing numbers
