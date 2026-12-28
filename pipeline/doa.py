"""Baseline DOA estimation: far-field SRP-PHAT implemented in NumPy.

Coordinates: mic positions are taken directly from the array config (world axes
x, y, z; z up). Azimuth is np.degrees(np.arctan2(y, x)) in [-180, 180), elevation
is measured up from the x-y plane. No axis swap or sign flip is applied anywhere.

Convention: a far-field source in unit direction u reaches mic m earlier by
(p_m . u) / c, so the relative delay of mic i w.r.t. mic j is
tau_ij = -(p_i - p_j) . u / c.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Mapping

import numpy as np


N_DELAYS = 2049         # delay table size: under 2 us per step for the largest box


def _frames(audio: np.ndarray, frame_len: int, hop: int) -> np.ndarray:
    """Frames with the given hop, shape [n_frames, frame_len, n_mics]."""
    if audio.shape[0] < frame_len:
        raise ValueError(f"audio shorter than one frame ({audio.shape[0]} < {frame_len})")
    starts = np.arange(0, audio.shape[0] - frame_len + 1, hop)
    return np.stack([audio[s : s + frame_len] for s in starts])


def _unit_vectors(az_deg: np.ndarray, el_deg: np.ndarray) -> np.ndarray:
    """Direction grid -> unit vectors, shape [n_az, n_el, 3]."""
    az = np.radians(az_deg)[:, None]
    el = np.radians(el_deg)[None, :]
    return np.stack(
        np.broadcast_arrays(np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)),
        axis=-1,
    )


def _srp_map(
    weighted_cs: np.ndarray, omegas: np.ndarray, pair_vecs: np.ndarray, c: float,
    az_deg: np.ndarray, el_deg: np.ndarray,
) -> np.ndarray:
    """Steered response power over a grid, shape [n_az, n_el].

    weighted_cs: [n_pairs, n_freqs] weighted cross-spectra X_i X_j^*
    pair_vecs:   [n_pairs, 3] p_i - p_j
    """
    u = _unit_vectors(az_deg, el_deg)                       # [A, E, 3]
    # x_i(t) = s(t - tau_i)  =>  G_ij = X_i X_j^* = |S|^2 e^{-j w tau_ij}.
    # Steering undoes the modelled delay: sum Re{ G_ij(w) e^{+j w tau_ij} }.
    # For each pair that sum depends on the delay alone, so work it out on a fine
    # delay table once and look up every direction in it.
    longest = np.max(np.linalg.norm(pair_vecs, axis=1)) / c
    table = np.linspace(-longest, longest, N_DELAYS)
    phase = np.exp(1j * np.outer(table, omegas))             # [delays, F]
    power = np.real(phase @ weighted_cs.T)                   # [delays, P]
    total = np.zeros(u.shape[:2])
    for p, vec in enumerate(pair_vecs):
        total += np.interp(-(u @ vec) / c, table, power[:, p])
    return total


def _grid(center: float, span: float, step: float) -> np.ndarray:
    return center + np.arange(-span, span + 0.5 * step, step)


def estimate_azimuth_deg(
    audio: np.ndarray, array_cfg: Mapping[str, Any], pipeline_cfg: Mapping[str, Any]
) -> float:
    """Estimate source azimuth in degrees, in [-180, 180), world frame."""
    return estimate_direction_deg(audio, array_cfg, pipeline_cfg)[0]


def estimate_direction_deg(
    audio: np.ndarray, array_cfg: Mapping[str, Any], pipeline_cfg: Mapping[str, Any]
) -> tuple[float, float]:
    """Estimate source azimuth in [-180, 180) and elevation in [0, 90], in degrees."""
    method = pipeline_cfg.get("doa_method", "srp_phat")
    if method != "srp_phat":
        raise ValueError(f"unsupported doa_method: {method!r}")

    fs = float(array_cfg["sample_rate"])
    c = float(array_cfg["speed_of_sound"])
    mics = np.asarray(array_cfg["mics"], dtype=float)  # world axes; offset is irrelevant for TDOA
    if audio.ndim != 2 or audio.shape[1] != mics.shape[0]:
        raise ValueError(f"audio must be [N_samples, {mics.shape[0]}], got {audio.shape}")

    frame_len = int(round(float(pipeline_cfg["frame_length_ms"]) * 1e-3 * fs))
    nfft = max(int(pipeline_cfg["nfft"]), frame_len)
    hop = max(1, int(round(frame_len * float(pipeline_cfg.get("hop_fraction", 0.5)))))

    frames = _frames(np.asarray(audio, dtype=float), frame_len, hop)
    frames = frames * np.hanning(frame_len)[None, :, None]
    spec = np.fft.rfft(frames, n=nfft, axis=1)              # [T, F, M]
    freqs = np.fft.rfftfreq(nfft, d=1.0 / fs)

    f_lo, f_hi = pipeline_cfg["freq_range_hz"]
    band = (freqs >= f_lo) & (freqs <= f_hi)
    if not band.any():
        raise ValueError(f"no frequency bin falls inside {f_lo} to {f_hi} Hz; widen the band")
    spec, omegas = spec[:, band, :], 2.0 * np.pi * freqs[band]

    weighting = pipeline_cfg.get("weighting", "ml")
    if weighting not in ("phat", "ml"):
        raise ValueError(f"unsupported weighting: {weighting!r}")
    max_msc = float(pipeline_cfg.get("max_coherence", 0.999))

    pairs = list(combinations(range(mics.shape[0]), 2))
    eps = 1e-30
    auto = np.mean(np.abs(spec) ** 2, axis=0)               # [F, M]
    weighted = []
    for i, j in pairs:
        g = np.mean(spec[:, :, i] * np.conj(spec[:, :, j]), axis=0)   # frame-averaged cross-spectrum
        w = g / (np.abs(g) + eps)                                     # PHAT: keep phase only
        if weighting == "ml":
            msc = np.minimum(np.abs(g) ** 2 / (auto[:, i] * auto[:, j] + eps), max_msc)
            w = w * msc / (1.0 - msc)                                 # Hannan-Thomson ML weight
        weighted.append(w)
    weighted_cs = np.asarray(weighted)
    pair_vecs = np.asarray([mics[i] - mics[j] for i, j in pairs])

    g_cfg = pipeline_cfg.get("grid", {})
    az_c = np.arange(-180.0, 180.0, float(g_cfg.get("coarse_az_step", 1.0)))
    el_c = np.arange(0.0, 90.0 + 1e-9, float(g_cfg.get("coarse_el_step", 5.0)))
    p = _srp_map(weighted_cs, omegas, pair_vecs, c, az_c, el_c)
    ia, ie = np.unravel_index(np.argmax(p), p.shape)

    az_f = _grid(az_c[ia], float(g_cfg.get("fine_az_span", 2.0)), float(g_cfg.get("fine_az_step", 0.1)))
    el_f = _grid(el_c[ie], float(g_cfg.get("fine_el_span", 5.0)), float(g_cfg.get("fine_el_step", 0.5)))
    el_f = el_f[(el_f >= 0.0) & (el_f <= 90.0)]
    p = _srp_map(weighted_cs, omegas, pair_vecs, c, az_f, el_f)
    ia, ie = np.unravel_index(np.argmax(p), p.shape)

    return float((az_f[ia] + 180.0) % 360.0 - 180.0), float(el_f[ie])
