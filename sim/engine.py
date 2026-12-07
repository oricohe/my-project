"""Minimal acoustic simulator for drone localization (v0.1).

Free-field propagation of a harmonic rotor signal to a microphone array, with
fractional delays, spherical spreading and calibrated white noise.

Coordinate convention: world frame in metres, z up. The array is centred at
(0, 0, height_m); mic coordinates in the array config are relative to that centre.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import numpy as np
import yaml
from scipy.interpolate import interp1d


def load_yaml(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def mic_positions_world(array_cfg: Mapping[str, Any]) -> np.ndarray:
    """Return mic positions in the world frame, shape [N_mics, 3]."""
    mics = np.asarray(array_cfg["mics"], dtype=float)
    return mics + np.array([0.0, 0.0, float(array_cfg.get("height_m", 0.0))])


def generate_rotor_signal(t: np.ndarray, f0: float, num_harmonics: int) -> np.ndarray:
    """Sum of harmonics k*f0 with amplitude 1/k, normalised to unit peak amplitude."""
    t = np.asarray(t, dtype=float)
    sig = np.zeros_like(t)
    for k in range(1, int(num_harmonics) + 1):
        sig += (1.0 / k) * np.sin(2.0 * np.pi * k * f0 * t)
    peak = np.max(np.abs(sig)) if sig.size else 0.0
    return sig / peak if peak > 0 else sig


def simulate_static_free_field(
    array_cfg: Mapping[str, Any], scenario_cfg: Mapping[str, Any]
) -> tuple[np.ndarray, np.ndarray]:
    """Simulate a static point source in free field.

    Returns:
        audio: array [N_samples, N_mics]
        t: time vector [N_samples] (seconds, receiver time)
    """
    fs = float(array_cfg["sample_rate"])
    c = float(array_cfg["speed_of_sound"])
    mics = mic_positions_world(array_cfg)

    drone = scenario_cfg["drone"]
    src = np.asarray(drone["position"], dtype=float)
    f0 = float(drone["fundamental_hz"])
    n_harm = int(drone["harmonics"])

    n_samples = int(round(float(scenario_cfg["duration_s"]) * fs))
    t = np.arange(n_samples) / fs

    # Propagation delays and spreading per mic.
    dists = np.linalg.norm(mics - src[None, :], axis=1)
    taus = dists / c
    gains = 1.0 / np.maximum(dists, 1e-3)

    # Backward-padded source signal: the source must exist at emission time t - tau,
    # which is negative for early receiver samples. Extra margin keeps the cubic
    # interpolator away from its boundaries.
    margin = 8
    pad = int(np.ceil(taus.max() * fs)) + margin
    t_src = np.arange(-pad, n_samples + margin) / fs
    s_src = generate_rotor_signal(t_src, f0, n_harm)
    interp = interp1d(t_src, s_src, kind="cubic", fill_value="extrapolate", assume_sorted=True)

    # Emission times; time-varying tau(t) here later generalises to Doppler / two-ray.
    audio = np.empty((n_samples, mics.shape[0]))
    for m in range(mics.shape[0]):
        audio[:, m] = gains[m] * interp(t - taus[m])

    # Calibrated white Gaussian noise, per channel.
    rng = np.random.default_rng(scenario_cfg.get("seed"))
    snr_db = float(scenario_cfg["snr_db"])
    sig_power = np.mean(audio**2, axis=0)
    noise_std = np.sqrt(sig_power / (10.0 ** (snr_db / 10.0)))
    audio = audio + rng.standard_normal(audio.shape) * noise_std[None, :]

    return audio, t
