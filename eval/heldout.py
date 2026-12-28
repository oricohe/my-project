"""Makes the held-out suite on Ori's computer and seals it. Run once; never show the file to an agent.

    python -m eval.heldout ~/drone-heldout

The scenarios are drawn from a random secret seed that is not saved. The file stays outside the
project. Only its SHA-256 goes into the repository, so any later change to the file is caught.
"""

from __future__ import annotations

import hashlib
import secrets
import sys
from pathlib import Path

import yaml

from eval.scenarios import dump, make_suite

ROOT = Path(__file__).resolve().parent.parent
SEAL = ROOT / "configs/suites/heldout.sha256"


def create(folder: str | Path, seal: Path = SEAL) -> Path:
    folder = Path(folder).expanduser().resolve()
    if folder.is_relative_to(ROOT):
        raise ValueError("the held-out suite must be kept outside the project folder")
    if seal.exists():
        raise ValueError(f"a held-out suite is already sealed in {seal}")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "heldout.yaml"
    with path.open("x") as f:                       # never overwrite an existing suite
        f.write(dump(make_suite(secrets.randbits(128))))
    seal.write_text(hashlib.sha256(path.read_bytes()).hexdigest() + "\n")
    return path


def load(path: str | Path, seal: Path = SEAL) -> list[dict]:
    data = Path(path).expanduser().read_bytes()
    if hashlib.sha256(data).hexdigest() != seal.read_text().strip():
        raise ValueError("the held-out suite has changed since it was sealed")
    return yaml.safe_load(data)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m eval.heldout FOLDER   (outside the project, e.g. ~/drone-heldout)")
    print(f"Saved to {create(sys.argv[1])}\nSealed in {SEAL.relative_to(ROOT)}: commit that file, never the suite.")
