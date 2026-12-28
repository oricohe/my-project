"""MCP server: lets an agent run the ground (simulator, pipeline and scorer) on the development suite.

Rules (docs/spec.md, Boundary):
  1. one call is one run of the ground; no tool searches or optimises;
  2. a refused input comes back as text with the limits, not as a crash;
  3. only development flights can be reached.

Every call is written to runs/calls.jsonl, so the agent's story can be checked against what really ran.
Started by the agent through .mcp.json, or by hand: uv run drone_server.py
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from eval.limits import check_layout, square_layout
from eval.suite import CONFIGS, DEV_SUITE, load_suite, run_suite, score_flight
from sim.engine import load_yaml

BOX_CM = 20          # chosen by Ori (docs/spec.md)
LIMITS = {
    "freq_low_hz, freq_high_hz": "80 to 7900, low < high",
    "frame_length_ms": "20 to 500",
    "microphones_cm": "4 to 7 microphones; x, y and z whole numbers from -10 to 10; at least 4 cm apart",
}
LOG = Path(os.environ.get("CALL_LOG") or Path(__file__).parent / "runs" / "calls.jsonl")

mcp = MCPServer("drone-ground")


def _reply(tool: str, inputs: dict[str, Any], answer: dict[str, Any]) -> str:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "tool": tool,
                            "inputs": inputs, "answer": answer}) + "\n")
    return json.dumps(answer)


def _configs(freq_low_hz, freq_high_hz, frame_length_ms, microphones_cm) -> tuple[dict, dict]:
    mics = square_layout(BOX_CM) if microphones_cm is None else [[v / 100 for v in m] for m in microphones_cm]
    check_layout(mics, BOX_CM)
    array_cfg = {**load_yaml(CONFIGS / "array_4mic.yaml"), "mics": mics}
    pipeline_cfg = {**load_yaml(CONFIGS / "pipeline_v0.yaml"),
                    "freq_range_hz": [freq_low_hz, freq_high_hz], "frame_length_ms": frame_length_ms}
    return array_cfg, pipeline_cfg


def _rounded(row: dict[str, Any]) -> dict[str, Any]:
    return {k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()}


@mcp.tool()
def run_development_suite(
    freq_low_hz: float = 100, freq_high_hz: float = 1500, frame_length_ms: float = 100,
    microphones_cm: list[list[float]] | None = None,
) -> str:
    """Run the pipeline ONCE on all 12 development flights and score it. Lower is better.

    The score is median_deg: the median angle, in degrees, between the estimated direction and the
    drone's current direction. Each flight also reports its azimuth and elevation errors and its
    conditions (distance, speed, SNR, ground reflection), so you can see where the pipeline fails.

    Args:
        freq_low_hz: lower edge of the frequency band used, in Hz. 80 to 7900.
        freq_high_hz: upper edge, in Hz. Above freq_low_hz, up to 7900.
        frame_length_ms: length of each analysis frame, in ms. 20 to 500.
        microphones_cm: 4 to 7 positions [x, y, z] in cm from the centre of the box; z points up. Whole
            numbers from -10 to 10, at least 4 cm apart. Left out: a flat square with one in each corner.
    """
    inputs = {"freq_low_hz": freq_low_hz, "freq_high_hz": freq_high_hz,
              "frame_length_ms": frame_length_ms, "microphones_cm": microphones_cm}
    try:
        r = run_suite(load_suite(DEV_SUITE), *_configs(**inputs))
    except ValueError as err:
        return _reply("run_development_suite", inputs, {"error": str(err), "limits": LIMITS})
    return _reply("run_development_suite", inputs, {
        "median_deg": round(r["median_deg"], 2), "p90_deg": round(r["p90_deg"], 2),
        "flights": [_rounded(row) for row in r["scenarios"]], "limits": LIMITS})


@mcp.tool()
def inspect_flight(
    flight: str, freq_low_hz: float = 100, freq_high_hz: float = 1500, frame_length_ms: float = 100,
    microphones_cm: list[list[float]] | None = None,
) -> str:
    """Run the pipeline ONCE on one development flight and show every estimate next to the truth.

    Use it after run_development_suite, to see how a flight fails: a steady offset, a lag, or jumps.
    Angles are in degrees: az is azimuth, el is elevation, true_ is where the drone is at time t.

    Args:
        flight: a flight name from run_development_suite, for example "far-1".
        freq_low_hz, freq_high_hz, frame_length_ms, microphones_cm: as in run_development_suite.
    """
    settings = {"freq_low_hz": freq_low_hz, "freq_high_hz": freq_high_hz,
                "frame_length_ms": frame_length_ms, "microphones_cm": microphones_cm}
    inputs = {"flight": flight, **settings}
    flights = {s["name"]: s for s in load_suite(DEV_SUITE)}
    if flight not in flights:
        return _reply("inspect_flight", inputs, {"error": f"no development flight called {flight!r}",
                                                 "flights": list(flights)})
    try:
        moments = score_flight(flights[flight], *_configs(**settings))
    except ValueError as err:
        return _reply("inspect_flight", inputs, {"error": str(err), "limits": LIMITS})
    return _reply("inspect_flight", inputs, {"flight": flight, "moments": [_rounded(m) for m in moments]})


if __name__ == "__main__":
    mcp.run()          # wait for an agent and answer it over stdin and stdout
