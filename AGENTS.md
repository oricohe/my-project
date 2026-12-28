# Rules for agents in this repository

`docs/spec.md` is the source of truth. `GLOSSARY.md` fixes the words.

## Commands

- Install: `uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt`
- Tests: `.venv/bin/python -m pytest -v`
- One end-to-end run: `.venv/bin/python run_slice.py`
- Development suite: `.venv/bin/python -m eval.suite --box 20`

## Rules

- Every number you report comes from a run you made. Never estimate one.
- Write tests from the spec before the code. Put the criterion ID in the test name.
- Never edit, delete or skip a committed test to make it pass.
- Ask Ori before changing `docs/spec.md`, `sim/`, `eval/`, `tests/` or `configs/`, unless the task asks for that change.
- Never open or print held-out scenarios or their scores.
- Work only inside this project. If the sandbox blocks something, stop and say so.
- Never commit secrets or audio recordings. Never push unless Ori says so.
- Add a line to `docs/disclosure.md` at the end of each session. Never fill in Ori's own check for him.

Done means: all tests pass, and you listed every file you changed.
