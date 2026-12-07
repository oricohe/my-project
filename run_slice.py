"""End-to-end vertical slice v0.1: simulate -> DOA -> evaluate."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from eval.metrics import format_summary, true_azimuth_deg
from pipeline.doa import estimate_azimuth_deg
from sim.engine import load_yaml, mic_positions_world, simulate_static_free_field

CONFIGS = Path(__file__).resolve().parent / "configs"


def run(array_path=CONFIGS / "array_4mic.yaml",
        scenario_path=CONFIGS / "scenario_static.yaml",
        pipeline_path=CONFIGS / "pipeline_v0.yaml") -> dict:
    array_cfg = load_yaml(array_path)
    scenario_cfg = load_yaml(scenario_path)
    pipeline_cfg = load_yaml(pipeline_path)

    t0 = time.perf_counter()
    audio, _ = simulate_static_free_field(array_cfg, scenario_cfg)
    est_az = estimate_azimuth_deg(audio, array_cfg, pipeline_cfg)
    runtime_ms = (time.perf_counter() - t0) * 1e3

    center = mic_positions_world(array_cfg).mean(axis=0)
    true_az = true_azimuth_deg(scenario_cfg["drone"]["position"], center)
    return {"true_az": true_az, "est_az": est_az, "runtime_ms": runtime_ms}


def main() -> None:
    r = run()
    print(format_summary(r["true_az"], r["est_az"], r["runtime_ms"]))


if __name__ == "__main__":
    main()
