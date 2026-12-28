"""Scenario suites, scoring, allowed inputs and the held-out seal (docs/spec.md)."""

import copy
from pathlib import Path

import numpy as np
import pytest

from eval import heldout
from eval.limits import check_layout, check_pipeline, square_layout
from eval.metrics import direction_error_deg, range_class, trend
from eval.scenarios import DEV_SEED, make_suite
from eval.suite import DEV_SUITE, load_suite, run_suite, truth_at
from pipeline.run import run_pipeline
from sim.engine import load_yaml, simulate

ROOT = Path(__file__).resolve().parent.parent
ARRAY = load_yaml(ROOT / "configs/array_4mic.yaml")
PIPE = load_yaml(ROOT / "configs/pipeline_v0.yaml")


# --- SC6: scoring -----------------------------------------------------------

@pytest.mark.parametrize("a,b,expected", [
    ((0, 0), (90, 0), 90.0), ((10, 0), (10, 30), 30.0), ((179, 0), (-179, 0), 2.0),
    ((0, 80), (180, 80), 20.0),          # near the zenith a large azimuth gap is a small angle
])
def test_sc6_direction_error(a, b, expected):
    assert direction_error_deg(*a, *b) == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize("metres,expected", [(49.9, "near"), (50, "medium"), (149.9, "medium"), (150, "far")])
def test_sc6_range_class(metres, expected):
    assert range_class(metres) == expected


@pytest.mark.parametrize("start,end,expected", [
    (100, 80, "approaching"), (80, 100, "receding"), (100, 95.1, None), (100, 95, "approaching"),
])
def test_sc6_trend(start, end, expected):
    assert trend(start, end) == expected


def _fake(lag_s):
    """A pipeline that knows where the drone was lag_s ago. `current` is set by the test."""
    def pipeline(audio, array_cfg, pipeline_cfg, times):
        return [{"t": t, **{k: truth_at(_fake.current, ARRAY, t - lag_s)[k] for k in ("az", "el")}} for t in times]
    return pipeline


def _one_moving_scenario():
    s = copy.deepcopy(next(s for s in load_suite(DEV_SUITE) if np.linalg.norm(s["drone"]["velocity"][:2]) > 9))
    _fake.current = s
    return s


def test_scoring_time_is_now():
    s = _one_moving_scenario()
    assert run_suite([s], ARRAY, PIPE, _fake(0.0))["median_deg"] == pytest.approx(0.0, abs=1e-6)
    assert run_suite([s], ARRAY, PIPE, _fake(0.5))["median_deg"] > 0.1


def test_skipping_hard_moments_is_refused():
    s = _one_moving_scenario()
    with pytest.raises(ValueError, match="every scored time"):
        run_suite([s], ARRAY, PIPE, lambda *a: _fake(0.0)(*a)[:-1])


# --- suites -----------------------------------------------------------------

def test_development_suite_matches_its_generator():
    assert load_suite(DEV_SUITE) == make_suite(DEV_SEED)


def test_suite_is_balanced():
    suite = make_suite(123)
    starts = [range_class(float(np.hypot(*s["drone"]["position"][:2]))) for s in suite]
    assert [starts.count(c) for c in ("near", "medium", "far")] == [4, 4, 4]
    assert len({s["name"] for s in suite}) == 12


# --- constraint: causal -----------------------------------------------------

def test_pipeline_is_causal():
    """Cutting off the future must not change earlier estimates."""
    s = _one_moving_scenario()
    audio, _ = simulate(ARRAY, s)
    times = [0.5, 0.75, 1.0]
    cut = audio[: int(1.0 * ARRAY["sample_rate"])]
    assert run_pipeline(audio, ARRAY, PIPE, times) == run_pipeline(cut, ARRAY, PIPE, times)


# --- SC7: refusal -----------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"freq_range_hz": [50, 1000]}, {"freq_range_hz": [100, 7950]}, {"freq_range_hz": [900, 300]},
    {"frame_length_ms": 10}, {"frame_length_ms": 501}, {"doa_method": "magic"}, {"no_such_setting": 1},
])
def test_sc7_pipeline_outside_limits_is_refused(change):
    with pytest.raises(ValueError):
        check_pipeline({**PIPE, **change})
    with pytest.raises(ValueError):
        run_suite([_one_moving_scenario()], ARRAY, {**PIPE, **change})


@pytest.mark.parametrize("box_cm", [10, 15, 20, 30])
def test_sc7_starting_layouts_are_allowed(box_cm):
    check_layout(square_layout(box_cm), box_cm)


@pytest.mark.parametrize("mics,box_cm", [
    (square_layout(10)[:3], 10),                                  # too few
    (square_layout(20), 10),                                      # outside the box
    (square_layout(20) + [[-0.10, -0.08, 0.0]], 20),              # 2 cm from its neighbour
    (square_layout(20) + [[0.005, 0.0, 0.0]], 20),                # off the 1 cm grid
    (square_layout(20) + [[x, 0.0, 0.0] for x in (-0.1, -0.05, 0.0, 0.05)], 20),   # eight
    (square_layout(20), 25),                                      # not one of the four sizes
])
def test_sc7_layout_outside_limits_is_refused(mics, box_cm):
    with pytest.raises(ValueError):
        check_layout(mics, box_cm)


# --- SC8: the held-out suite stays sealed ------------------------------------

def test_sc8_heldout_cannot_be_written_inside_the_project(tmp_path):
    with pytest.raises(ValueError, match="outside the project"):
        heldout.create(ROOT / "configs", tmp_path / "seal")


def test_sc8_heldout_is_sealed_once_and_changes_are_caught(tmp_path):
    seal = tmp_path / "seal"
    path = heldout.create(tmp_path / "secret", seal)
    assert len(heldout.load(path, seal)) == 12
    with pytest.raises(ValueError, match="already"):
        heldout.create(tmp_path / "again", seal)
    path.write_text(path.read_text().replace("snr_db: -10.0", "snr_db: 30.0"))
    with pytest.raises(ValueError, match="changed"):
        heldout.load(path, seal)
