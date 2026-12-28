"""End-to-end vertical slice and metric tests."""

import copy

import numpy as np
import pytest

from eval.metrics import compute_azimuth_error_deg
from pipeline.doa import estimate_azimuth_deg
from run_slice import CONFIGS, run
from sim.engine import load_yaml, simulate_static_free_field


def test_end_to_end_static_azimuth_error():
    r = run()
    err = compute_azimuth_error_deg(r["est_az"], r["true_az"])
    assert err < 2.0, f"azimuth error {err:.2f} deg (est {r['est_az']:.2f}, true {r['true_az']:.2f})"


@pytest.mark.parametrize("az_deg", [-150.0, -90.0, -30.0, 0.0, 60.0, 120.0, 179.0])

def test_sc5_azimuth_all_quadrants(az_deg):
    """Guards against axis swaps / sign flips: sweep the source around the array."""
    array_cfg = load_yaml(CONFIGS / "array_4mic.yaml")
    scen = copy.deepcopy(load_yaml(CONFIGS / "scenario_static.yaml"))
    pipe = load_yaml(CONFIGS / "pipeline_v0.yaml")
    a = np.radians(az_deg)
    scen["drone"]["position"] = [50.0 * np.cos(a), 50.0 * np.sin(a), 20.0]
    audio, _ = simulate_static_free_field(array_cfg, scen)
    est = estimate_azimuth_deg(audio, array_cfg, pipe)
    assert compute_azimuth_error_deg(est, az_deg) < 2.0, f"est {est:.2f} vs true {az_deg}"


@pytest.mark.parametrize("est,true,expected", [
    (10.0, 20.0, 10.0), (179.0, -179.0, 2.0), (-170.0, 170.0, 20.0), (0.0, 180.0, 180.0),
])

def test_azimuth_error_wraps(est, true, expected):
    assert compute_azimuth_error_deg(est, true) == pytest.approx(expected)
