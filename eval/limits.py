"""The inputs the agent may change, and their limits (docs/spec.md, Boundary). Anything else is refused."""

from __future__ import annotations

from itertools import combinations
from typing import Any, Mapping, Sequence

import numpy as np

BOX_CM = (10, 15, 20, 30)
METHODS = ("srp_phat",)          # GCC-PHAT and MUSIC are allowed by the spec but not built yet
SETTINGS = {"doa_method", "frame_length_ms", "freq_range_hz", "nfft", "hop_fraction", "weighting",
            "max_coherence", "grid"}


def check_pipeline(cfg: Mapping[str, Any]) -> None:
    unknown = set(cfg) - SETTINGS
    if unknown:
        raise ValueError(f"unknown pipeline settings: {sorted(unknown)}")
    if cfg.get("doa_method", "srp_phat") not in METHODS:
        raise ValueError(f"doa_method must be one of {METHODS}, got {cfg['doa_method']!r}")
    low, high = cfg["freq_range_hz"]
    if not 80 <= low < high <= 7900:
        raise ValueError(f"freq_range_hz must be inside 80 to 7900 with low < high, got {[low, high]}")
    if not 20 <= cfg["frame_length_ms"] <= 500:
        raise ValueError(f"frame_length_ms must be 20 to 500, got {cfg['frame_length_ms']}")


def check_layout(mics: Sequence[Sequence[float]], box_cm: int) -> None:
    if box_cm not in BOX_CM:
        raise ValueError(f"box must be one of {BOX_CM} cm, got {box_cm}")
    if not 4 <= len(mics) <= 7:
        raise ValueError(f"4 to 7 microphones allowed, got {len(mics)}")
    from_corner_cm = np.asarray(mics, dtype=float) * 100 + box_cm / 2
    if from_corner_cm.shape != (len(mics), 3) or not np.all(np.isfinite(from_corner_cm)):
        raise ValueError("each microphone needs x, y and z in metres")
    if from_corner_cm.min() < -1e-6 or from_corner_cm.max() > box_cm + 1e-6:
        raise ValueError(f"a microphone is outside the {box_cm} cm box")
    if np.abs(from_corner_cm - np.round(from_corner_cm)).max() > 1e-6:
        raise ValueError("microphones must sit on the 1 cm grid")
    if min(np.linalg.norm(a - b) for a, b in combinations(from_corner_cm, 2)) < 4 - 1e-6:
        raise ValueError("microphones must be at least 4 cm apart")


def square_layout(box_cm: int) -> list[list[float]]:
    """The starting layout: one microphone at each vertical edge, as close to mid-height as the grid allows."""
    h = box_cm / 200
    z = 0.0 if box_cm % 2 == 0 else -0.005
    return [[-h, -h, z], [h, -h, z], [h, h, z], [-h, h, z]]
