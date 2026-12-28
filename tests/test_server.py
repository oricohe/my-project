"""Boundary tests: call the MCP server the way an agent does. No AI involved."""

import json
from pathlib import Path

import pytest

import drone_server
from drone_server import mcp
from eval.limits import square_layout
from eval.suite import DEV_SUITE, load_suite, run_suite
from sim.engine import load_yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def log(tmp_path, monkeypatch):
    """Keep test calls out of the agent's record."""
    path = tmp_path / "calls.jsonl"
    monkeypatch.setattr(drone_server, "LOG", path)
    return path


async def call(name, args):
    result = await mcp.call_tool(name, args)
    return json.loads(result.content[0].text)


async def test_the_menu_has_exactly_two_tools():
    assert {t.name for t in await mcp.list_tools()} == {"run_development_suite", "inspect_flight"}


async def test_suite_answer_matches_the_ground():
    out = await call("run_development_suite", {})
    array_cfg = {**load_yaml(ROOT / "configs/array_4mic.yaml"), "mics": square_layout(20)}
    direct = run_suite(load_suite(DEV_SUITE), array_cfg, load_yaml(ROOT / "configs/pipeline_v0.yaml"))
    assert out["median_deg"] == pytest.approx(direct["median_deg"], abs=0.01)
    assert out["p90_deg"] == pytest.approx(direct["p90_deg"], abs=0.01)
    assert len(out["flights"]) == 12
    assert "limits" in out


async def test_settings_and_layout_reach_the_ground():
    start = await call("run_development_suite", {})
    band = await call("run_development_suite", {"freq_high_hz": 800})
    mics = [[-10, -10, 0], [10, -10, 0], [10, 10, 0], [-10, 10, 0], [0, 0, 0]]
    layout = await call("run_development_suite", {"microphones_cm": mics})
    assert len({start["median_deg"], band["median_deg"], layout["median_deg"]}) == 3


async def test_inspect_flight_shows_every_scored_time():
    out = await call("inspect_flight", {"flight": "near-1"})
    assert [m["t"] for m in out["moments"]] == [0.5 + 0.25 * i for i in range(15)]
    assert {"true_az", "true_el", "az", "el", "error_deg"} <= set(out["moments"][0])


@pytest.mark.parametrize("args", [
    {"freq_low_hz": 50}, {"freq_low_hz": 900, "freq_high_hz": 300}, {"frame_length_ms": 600},
    {"freq_low_hz": 100, "freq_high_hz": 101, "frame_length_ms": 20},       # no frequency bin inside
    {"microphones_cm": [[0, 0, 0]]}, {"microphones_cm": [[-15, 0, 0], [0, 0, 0], [5, 0, 0], [10, 0, 0]]},
])
async def test_sc7_refused_input_comes_back_as_text_without_a_score(args):
    out = await call("run_development_suite", args)
    assert "error" in out and "median_deg" not in out


@pytest.mark.parametrize("flight", ["heldout", "near-99", "../drone-heldout/heldout.yaml"])
async def test_sc8_only_development_flights_can_be_inspected(flight):
    out = await call("inspect_flight", {"flight": flight})
    assert "error" in out and "moments" not in out


async def test_sc8_no_tool_takes_a_path_or_mentions_the_heldout_suite():
    for tool in await mcp.list_tools():
        assert set(tool.input_schema["properties"]) <= {
            "flight", "freq_low_hz", "freq_high_hz", "frame_length_ms", "microphones_cm"}
    assert "eval.heldout" not in Path(drone_server.__file__).read_text()


async def test_every_call_is_recorded(log):
    await call("inspect_flight", {"flight": "near-1"})
    await call("run_development_suite", {"freq_low_hz": 50})
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    assert [line["tool"] for line in lines] == ["inspect_flight", "run_development_suite"]
    assert lines[1]["inputs"]["freq_low_hz"] == 50 and "error" in lines[1]["answer"]
