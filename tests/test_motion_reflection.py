"""Moving drone and ground reflection, checked against answers worked out by hand (docs/spec.md)."""

import numpy as np
import pytest

from sim.engine import simulate

FS = 16000
ONE_MIC = {"sample_rate": FS, "speed_of_sound": 343.0, "height_m": 1.5, "mics": [[0.0, 0.0, 0.0]]}


def _scenario(position, velocity=(0.0, 0.0, 0.0), reflection=0.0, duration_s=1.0, snr_db=100.0):
    return {
        "seed": 1, "duration_s": duration_s, "snr_db": snr_db, "ground_reflection": reflection,
        "drone": {"position": list(position), "velocity": list(velocity),
                  "fundamental_hz": 150.0, "harmonics": 1},
    }


def _tone_hz(x):
    """Frequency of a single tone: the peak of a finely zero-padded spectrum."""
    n = 2**20
    return np.argmax(np.abs(np.fft.rfft(x * np.hanning(len(x)), n))) * FS / n


def _click(t):
    """A 0.1 ms wide pulse at t = 0, so each path arrives as a separate peak."""
    return np.exp(-0.5 * (t / 1e-4) ** 2)


@pytest.mark.parametrize("vx,expected_hz", [(-20.0, 159.29), (20.0, 141.74)])
def test_sc3_doppler(vx, expected_hz):
    # 150 * 343 / (343 -+ 20), drone level with the microphone, flying straight along x
    audio, _ = simulate(ONE_MIC, _scenario([100.0, 0.0, 1.5], [vx, 0.0, 0.0]))
    assert _tone_hz(audio[:, 0]) == pytest.approx(expected_hz, abs=0.5)


def test_sc4_reflection_delay_and_level():
    audio, t = simulate(ONE_MIC, _scenario([50.0, 0.0, 20.0], reflection=1.0, duration_s=0.3), source=_click)
    x = audio[:, 0]
    first = int(np.argmax(x))
    after = x.copy()
    after[: first + 16] = 0.0                      # skip 1 ms: past the first pulse
    second = int(np.argmax(after))
    assert t[first] == pytest.approx(53.31 / 343.0, abs=1 / FS)
    assert t[second] - t[first] == pytest.approx(3.25e-3, abs=1 / FS)
    # Sampling catches each pulse near its peak, so compare areas: 53.31 / 54.43 = 0.979
    area = [x[i - 8: i + 9].sum() for i in (first, second)]
    assert area[1] / area[0] == pytest.approx(0.979, abs=0.005)


def test_sc4_no_reflection_when_off():
    audio, t = simulate(ONE_MIC, _scenario([50.0, 0.0, 20.0], duration_s=0.3), source=_click)
    late = t > 54.0 / 343.0
    assert np.max(np.abs(audio[late, 0])) < 0.01 * np.max(np.abs(audio[:, 0]))


def test_moving_simulation_is_deterministic():
    s = _scenario([50.0, 10.0, 20.0], [-10.0, 0.0, 0.0], reflection=0.7, snr_db=0.0)
    np.testing.assert_array_equal(simulate(ONE_MIC, s)[0], simulate(ONE_MIC, s)[0])


@pytest.mark.parametrize("change", [
    {"position": [50.0, 0.0, -1.0]},                          # below the ground surface
    {"position": [50.0, 0.0, 2.0], "velocity": [0, 0, -5.0]},  # hits the ground surface during the clip
    {"position": [50.0, 0.0, 20.0], "velocity": [400.0, 0, 0]},  # faster than sound
    {"position": [50.0, 0.0, 20.0], "reflection": 1.5},
])
def test_impossible_scenarios_are_refused(change):
    with pytest.raises(ValueError):
        simulate(ONE_MIC, _scenario(**change))
