"""Runs the pipeline over a recording: one estimate for each requested time, using only earlier audio."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from pipeline.doa import estimate_direction_deg

WINDOW_S = 0.5          # each estimate looks at the last half second


def run_pipeline(
    audio: np.ndarray, array_cfg: Mapping[str, Any], pipeline_cfg: Mapping[str, Any], times: Sequence[float]
) -> list[dict[str, Any]]:
    """Return one {"t", "az", "el"} per time. "trend" and "range_class" are optional and not built yet."""
    fs = float(array_cfg["sample_rate"])
    estimates = []
    for t in times:
        end = int(round(t * fs))
        window = audio[max(0, end - int(round(WINDOW_S * fs))): end]
        az, el = estimate_direction_deg(window, array_cfg, pipeline_cfg)
        estimates.append({"t": t, "az": az, "el": el})
    return estimates
