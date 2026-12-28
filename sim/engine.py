"""Outdoor acoustic simulator for drone localization.

A harmonic rotor signal travels from a drone flying in a straight line to a
microphone array. Modelled: exact travel time (so Doppler comes out by itself),
spherical spreading, one reflection from a flat ground surface, white noise.
Not modelled: wind, air absorption, frequency-dependent ground, turbulence.

Coordinate convention: world frame in metres, z up. The array is centred at
(0, 0, height_m); mic coordinates in the array config are relative to that centre.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

import numpy as np
import yaml


def load_yaml(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def mic_positions_world(array_cfg: Mapping[str, Any]) -> np.ndarray:
    """Return mic positions in the world frame, shape [N_mics, 3]."""
    mics = np.asarray(array_cfg["mics"], dtype=float)
    return mics + np.array([0.0, 0.0, float(array_cfg.get("height_m", 0.0))])


def generate_rotor_signal(t: np.ndarray, f0: float, num_harmonics: int) -> np.ndarray:
    """Sum of harmonics k*f0 with amplitude 1/k, scaled so one full period peaks at 1."""

    def harmonics(x: np.ndarray) -> np.ndarray:
        return sum(np.sin(2.0 * np.pi * k * f0 * x) / k for k in range(1, int(num_harmonics) + 1))

    one_period = np.arange(4096) / (4096 * f0)
    return harmonics(np.asarray(t, dtype=float)) / np.max(np.abs(harmonics(one_period)))


def emission_times(t: np.ndarray, start: np.ndarray, velocity: np.ndarray, mic: np.ndarray, c: float) -> np.ndarray:
    """When the sound heard at each time t left the source.

    The source is at start + velocity * te. Sound that left at te arrives at t when
    |start + velocity * te - mic| = c * (t - te). Squaring gives a quadratic in te;
    the smaller root is the one with te < t.
    """
    r0 = start - mic
    a = c**2 - velocity @ velocity
    b = c**2 * t + r0 @ velocity
    return (b - np.sqrt(b**2 - a * (c**2 * t**2 - r0 @ r0))) / a


def simulate(
    array_cfg: Mapping[str, Any],
    scenario_cfg: Mapping[str, Any],
    source: Callable[[np.ndarray], np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Simulate a drone flying at constant velocity over a flat ground surface.

    The drone is at `drone.position` at t = 0. `ground_reflection` is the reflected
    share of the pressure, from 0 (free field, the default) to 1 (hard surface).
    `source` replaces the rotor sound with any function of emission time.

    Returns:
        audio: array [N_samples, N_mics]
        t: time vector [N_samples] (seconds, receiver time)
    """
    fs = float(array_cfg["sample_rate"])
    c = float(array_cfg["speed_of_sound"])
    mics = mic_positions_world(array_cfg)

    drone = scenario_cfg["drone"]
    start = np.asarray(drone["position"], dtype=float)
    velocity = np.asarray(drone.get("velocity", [0.0, 0.0, 0.0]), dtype=float)
    reflection = float(scenario_cfg.get("ground_reflection", 0.0))
    duration = float(scenario_cfg["duration_s"])

    if np.linalg.norm(velocity) >= c:
        raise ValueError("the drone must fly slower than sound")
    if min(start[2], start[2] + velocity[2] * duration) <= 0.0:
        raise ValueError("the drone must stay above the ground surface")
    if not 0.0 <= reflection <= 1.0:
        raise ValueError(f"ground_reflection must be between 0 and 1, got {reflection}")

    if source is None:
        def source(te: np.ndarray) -> np.ndarray:
            return generate_rotor_signal(te, float(drone["fundamental_hz"]), int(drone["harmonics"]))

    t = np.arange(int(round(duration * fs))) / fs
    # The reflected sound seems to come from a mirror image of the drone below the surface.
    mirror = np.array([1.0, 1.0, -1.0])
    paths = [(1.0, start, velocity)]
    if reflection > 0.0:
        paths.append((reflection, start * mirror, velocity * mirror))

    audio = np.zeros((t.size, mics.shape[0]))
    for m, mic in enumerate(mics):
        for gain, p0, v in paths:
            te = emission_times(t, p0, v, mic, c)
            distance = c * (t - te)
            audio[:, m] += gain * source(te) / np.maximum(distance, 1e-3)

    # White Gaussian noise per channel, at the given SNR averaged over the whole clip.
    rng = np.random.default_rng(scenario_cfg.get("seed"))
    noise_std = np.sqrt(np.mean(audio**2, axis=0) / 10.0 ** (float(scenario_cfg["snr_db"]) / 10.0))
    return audio + rng.standard_normal(audio.shape) * noise_std[None, :], t


def simulate_static_free_field(
    array_cfg: Mapping[str, Any], scenario_cfg: Mapping[str, Any]
) -> tuple[np.ndarray, np.ndarray]:
    """The v0.1 case: the drone stands still and nothing is reflected."""
    drone = {**scenario_cfg["drone"], "velocity": [0.0, 0.0, 0.0]}
    return simulate(array_cfg, {**scenario_cfg, "drone": drone, "ground_reflection": 0.0})
