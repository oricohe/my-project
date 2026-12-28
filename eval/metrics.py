"""Evaluation metrics for DOA estimates."""

from __future__ import annotations

import numpy as np


def wrap_deg(angle: float) -> float:
    """Wrap an angle to [-180, 180)."""
    return float((angle + 180.0) % 360.0 - 180.0)


def true_azimuth_deg(source_pos, array_center=(0.0, 0.0, 0.0)) -> float:
    """Ground-truth azimuth of a source seen from the array centre, world frame."""
    d = np.asarray(source_pos, dtype=float) - np.asarray(array_center, dtype=float)
    return float(np.degrees(np.arctan2(d[1], d[0])))


def compute_azimuth_error_deg(est_az: float, true_az: float) -> float:
    """Absolute azimuth error in degrees, wrap-aware, in [0, 180]."""
    return abs(wrap_deg(est_az - true_az))


def format_summary(true_az: float, est_az: float, runtime_ms: float) -> str:
    err = compute_azimuth_error_deg(est_az, true_az)
    return "\n".join([
        f"Runtime:            {runtime_ms:8.1f} ms",
        f"True azimuth:       {true_az:8.2f} deg",
        f"Estimated azimuth:  {est_az:8.2f} deg",
        f"Azimuth error:      {err:8.2f} deg",
    ])


def direction_error_deg(az1: float, el1: float, az2: float, el2: float) -> float:
    """Angle in degrees between two directions, each an azimuth and an elevation."""
    def unit(az, el):
        az, el = np.radians(az), np.radians(el)
        return np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])

    a, b = unit(az1, el1), unit(az2, el2)
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), a @ b)))


def range_class(horizontal_m: float) -> str:
    """near, medium or far, by horizontal distance (limits from docs/spec.md)."""
    return "near" if horizontal_m < 50 else "medium" if horizontal_m < 150 else "far"


def trend(start_m: float, end_m: float) -> str | None:
    """approaching or receding; None when the distance changes by less than 5 m."""
    if abs(end_m - start_m) < 5.0:
        return None
    return "approaching" if end_m < start_m else "receding"
