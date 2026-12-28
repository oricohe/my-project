"""Runs a pipeline on a suite of scenarios and scores it against the drone's current position.

    python -m eval.suite                      development suite, 20 cm square
    python -m eval.suite --box 10             ... with the starting layout of a 10 cm box
    python -m eval.suite --heldout FILE       final scoring only; Ori opens it
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np

from eval.limits import check_pipeline, square_layout
from eval.metrics import compute_azimuth_error_deg, direction_error_deg, range_class, trend
from pipeline.run import run_pipeline
from sim.engine import load_yaml, simulate

CONFIGS = Path(__file__).resolve().parent.parent / "configs"
DEV_SUITE = CONFIGS / "suites/dev.yaml"
FIRST_S, EVERY_S = 0.5, 0.25          # estimates are due at 0.5 s, 0.75 s, ... to the end


def load_suite(path: str | Path) -> list[dict]:
    return load_yaml(path)


def truth_at(scenario: Mapping[str, Any], array_cfg: Mapping[str, Any], t: float) -> dict[str, float]:
    """Where the drone is at time t, seen from the centre of the box."""
    drone = scenario["drone"]
    center = np.array([0.0, 0.0, float(array_cfg["height_m"])])
    x, y, z = np.asarray(drone["position"], float) + np.asarray(drone["velocity"], float) * t - center
    ground = float(np.hypot(x, y))
    return {"az": float(np.degrees(np.arctan2(y, x))), "el": float(np.degrees(np.arctan2(z, ground))),
            "horizontal_m": ground, "distance_m": float(np.hypot(ground, z))}


def _accuracy(pairs: list[tuple]) -> float | None:
    """Share of right answers, or None if the pipeline gave no answer at all."""
    if not pairs or all(guess is None for guess, _ in pairs):
        return None
    return float(np.mean([guess == true for guess, true in pairs]))


def score_flight(
    s: Mapping[str, Any], array_cfg: Mapping[str, Any], pipeline_cfg: Mapping[str, Any],
    pipeline: Callable = run_pipeline,
) -> list[dict[str, Any]]:
    """Run one scenario. Returns the estimate, the truth and the error at every scored time."""
    check_pipeline(pipeline_cfg)
    audio, _ = simulate(array_cfg, s)
    audio = audio * 10 ** (float(s.get("loudness_db", 0.0)) / 20)
    times = [float(t) for t in np.arange(FIRST_S, float(s["duration_s"]) + 1e-9, EVERY_S)]
    estimates = pipeline(audio, array_cfg, pipeline_cfg, times)
    if [e["t"] for e in estimates] != times:
        raise ValueError(f"{s['name']}: the pipeline must answer at every scored time")
    moments = []
    for e in estimates:
        true = truth_at(s, array_cfg, e["t"])
        error = direction_error_deg(e["az"], e["el"], true["az"], true["el"])
        if not np.isfinite(error):
            raise ValueError(f"{s['name']}: the pipeline returned a direction that is not a number")
        moments.append({**e, "true_az": true["az"], "true_el": true["el"], "error_deg": error,
                        "horizontal_m": true["horizontal_m"], "distance_m": true["distance_m"]})
    return moments


def run_suite(
    suite: Sequence[Mapping[str, Any]], array_cfg: Mapping[str, Any], pipeline_cfg: Mapping[str, Any],
    pipeline: Callable = run_pipeline,
) -> dict[str, Any]:
    started = time.perf_counter()
    rows, all_errors, classes, trends = [], [], [], []
    for s in suite:
        moments = score_flight(s, array_cfg, pipeline_cfg, pipeline)
        errors = [m["error_deg"] for m in moments]
        all_errors += errors
        classes += [(m.get("range_class"), range_class(m["horizontal_m"])) for m in moments]
        true_trend = trend(moments[0]["distance_m"], moments[-1]["distance_m"])
        if true_trend:
            trends.append((moments[-1].get("trend"), true_trend))
        rows.append({
            "name": s["name"], "median_deg": float(np.median(errors)), "p90_deg": float(np.percentile(errors, 90)),
            "azimuth_deg": float(np.median([compute_azimuth_error_deg(m["az"], m["true_az"]) for m in moments])),
            "elevation_deg": float(np.median([abs(m["el"] - m["true_el"]) for m in moments])),
            "distance_m": moments[0]["distance_m"], "true_elevation_deg": moments[0]["true_el"],
            "speed_m_s": float(np.linalg.norm(s["drone"]["velocity"])),
            "snr_db": s["snr_db"], "ground_reflection": s["ground_reflection"],
        })
    return {"median_deg": float(np.median(all_errors)), "p90_deg": float(np.percentile(all_errors, 90)),
            "range_class_accuracy": _accuracy(classes), "trend_accuracy": _accuracy(trends),
            "runtime_s": time.perf_counter() - started, "scenarios": rows}


def format_report(r: Mapping[str, Any]) -> str:
    def share(x):
        return "not built yet" if x is None else f"{x:.0%}"

    lines = ["scenario    median    p90   az err  el err | distance  height angle  speed   SNR  reflection"]
    for s in r["scenarios"]:
        lines.append(f"{s['name']:<10}{s['median_deg']:>7.1f}{s['p90_deg']:>8.1f}{s['azimuth_deg']:>8.1f}"
                     f"{s['elevation_deg']:>8.1f} |{s['distance_m']:>7.0f} m{s['true_elevation_deg']:>10.0f} deg"
                     f"{s['speed_m_s']:>7.1f}{s['snr_db']:>7.0f}{s['ground_reflection']:>9.1f}")
    lines += ["", f"Direction error: median {r['median_deg']:.2f} deg, 90th percentile {r['p90_deg']:.2f} deg",
              f"Range class: {share(r['range_class_accuracy'])}   Trend: {share(r['trend_accuracy'])}",
              f"Runtime: {r['runtime_s']:.1f} s"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--box", type=int, default=20, choices=(10, 15, 20, 30))
    parser.add_argument("--heldout", type=Path)
    args = parser.parse_args()
    if args.heldout:
        from eval.heldout import load
        suite = load(args.heldout)
    else:
        suite = load_suite(DEV_SUITE)
    array_cfg = {**load_yaml(CONFIGS / "array_4mic.yaml"), "mics": square_layout(args.box)}
    print(format_report(run_suite(suite, array_cfg, load_yaml(CONFIGS / "pipeline_v0.yaml"))))


if __name__ == "__main__":
    main()
