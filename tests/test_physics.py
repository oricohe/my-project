"""Analytic physics checks for the v0.1 simulator."""

import copy
from pathlib import Path

import numpy as np
from scipy.signal import correlate, correlation_lags

from sim.engine import load_yaml, mic_positions_world, simulate_static_free_field

CONFIGS = Path(__file__).resolve().parent.parent / "configs"


def _load():
    return load_yaml(CONFIGS / "array_4mic.yaml"), load_yaml(CONFIGS / "scenario_static.yaml")


def _tdoa_xcorr(x_ref: np.ndarray, x: np.ndarray, fs: float, max_lag: int) -> float:
    """Delay of x relative to x_ref [s] via cross-correlation + parabolic interpolation.

    The search is limited to physically possible lags so that the periodic rotor
    signal does not produce an alias peak one period away.
    """
    cc = correlate(x, x_ref, mode="full", method="fft")
    lags = correlation_lags(len(x), len(x_ref), mode="full")
    valid = np.abs(lags) <= max_lag
    cc, lags = cc[valid], lags[valid]
    # Unbiased normalisation: remove the (N - |lag|) overlap taper, which would
    # otherwise pull the peak towards zero lag by a fraction of a sample.
    cc = cc / (len(x) - np.abs(lags))
    i = int(np.argmax(cc))
    assert 0 < i < len(cc) - 1, "peak at search boundary"
    y0, y1, y2 = cc[i - 1], cc[i], cc[i + 1]
    delta = 0.5 * (y0 - y2) / (y0 - 2.0 * y1 + y2)
    return (lags[i] + delta) / fs


def test_sc1_determinism():
    array_cfg, scen_cfg = _load()
    a1, t1 = simulate_static_free_field(array_cfg, scen_cfg)
    a2, t2 = simulate_static_free_field(array_cfg, scen_cfg)
    np.testing.assert_array_equal(a1, a2)
    np.testing.assert_array_equal(t1, t2)


def test_sc2_static_tdoa_accuracy():
    array_cfg, scen_cfg = _load()
    scen_cfg = copy.deepcopy(scen_cfg)
    scen_cfg["snr_db"] = 100.0

    audio, _ = simulate_static_free_field(array_cfg, scen_cfg)
    fs = float(array_cfg["sample_rate"])
    c = float(array_cfg["speed_of_sound"])

    mics = mic_positions_world(array_cfg)
    src = np.asarray(scen_cfg["drone"]["position"], dtype=float)
    d0 = np.linalg.norm(mics[0] - src)
    d2 = np.linalg.norm(mics[2] - src)
    tdoa_true = (d2 - d0) / c

    max_lag = int(np.ceil(np.linalg.norm(mics[2] - mics[0]) / c * fs)) + 2
    tdoa_est = _tdoa_xcorr(audio[:, 0], audio[:, 2], fs, max_lag)

    err = abs(tdoa_est - tdoa_true)
    assert err < 1e-6, f"TDOA error {err:.3e} s (est {tdoa_est:.9e}, true {tdoa_true:.9e})"
