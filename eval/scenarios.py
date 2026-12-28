"""Generates scenario suites. The development and held-out suites come from this same recipe.

Each suite has 12 flights of 4 s: 4 that start near, 4 medium, 4 far. Within each group every
noise level, speed and ground reflection appears exactly once, in random combinations.

    python -m eval.scenarios        rewrites configs/suites/dev.yaml
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

DEV_SEED = 2026
START_M = {"near": (10, 49), "medium": (51, 149), "far": (151, 300)}
SNR_DB = (-10.0, -5.0, 0.0, 10.0)
SPEED_M_S = (0.0, 5.0, 10.0, 20.0)
REFLECTION = (0.0, 0.4, 0.7, 0.9)


def make_suite(seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    suite = []
    for group, (low, high) in START_M.items():
        mixes = zip(rng.permutation(SNR_DB), rng.permutation(SPEED_M_S), rng.permutation(REFLECTION))
        for i, (snr, speed, reflection) in enumerate(mixes, 1):
            distance, height = rng.uniform(low, high), rng.uniform(10, 80)
            azimuth, heading = rng.uniform(-np.pi, np.pi, 2)
            climb = rng.uniform(-2, 2) if speed > 0 else 0.0
            suite.append({
                "name": f"{group}-{i}",
                "seed": int(rng.integers(2**31)),
                "duration_s": 4.0,
                "snr_db": float(snr),
                "ground_reflection": float(reflection),
                # Drones differ in loudness, so level alone does not give away the distance.
                "loudness_db": round(float(rng.uniform(-6, 6)), 1),
                "drone": {
                    "position": [round(float(v), 2) for v in
                                 (distance * np.cos(azimuth), distance * np.sin(azimuth), height)],
                    "velocity": [round(float(v), 2) for v in
                                 (speed * np.cos(heading), speed * np.sin(heading), climb)],
                    "fundamental_hz": round(float(rng.uniform(100, 250)), 1),
                    "harmonics": int(rng.integers(3, 9)),
                },
            })
    return suite


def dump(suite: list[dict]) -> str:
    return yaml.safe_dump(suite, sort_keys=False)


if __name__ == "__main__":
    path = Path(__file__).resolve().parent.parent / "configs/suites/dev.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text("# Development suite. Made by eval/scenarios.py; do not edit by hand.\n" + dump(make_suite(DEV_SEED)))
