# Acoustic Drone Localization Agent

Estimates the direction of a drone from the sound picked up by a small microphone array.
See `project-proposal.md` for the full project plan.

**Status:** the simulator covers a moving drone, ground reflection and noise, and a 12-flight development suite scores the direction estimate.
The pipeline itself is still v0.1. The MCP server and the agent come next. `docs/spec.md` is the source of truth.

## Quick start

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt

.venv/bin/python run_slice.py        # end-to-end run
.venv/bin/python -m pytest -v
.venv/bin/python -m eval.suite          # score the pipeline on the development suite
```

Example output:

```
Runtime:               370.6 ms
True azimuth:          30.00 deg
Estimated azimuth:     30.00 deg
Azimuth error:          0.00 deg
```

## How it works

```
configs/*.yaml ──► sim/engine.py ──► pipeline/doa.py ──► eval/metrics.py
                   (4-ch audio)      (azimuth estimate)   (error vs truth)
```

1. **Simulate** (`sim/engine.py`). The drone sound is a rotor tone: a 150 Hz fundamental plus harmonics, with the k-th harmonic at amplitude 1/k.
   Each mic receives that tone delayed by `distance / speed_of_sound`.
   The delay doesn't have to be a whole number of samples; it is applied with cubic interpolation.
   The level drops as `1 / distance`, and white noise is added at the configured SNR.
   A fixed random seed makes every run identical.
2. **Estimate direction** (`pipeline/doa.py`). The method is SRP-PHAT, written in NumPy:
   - The audio is split into 100 ms frames with 50% overlap.
   - Each mic pair's cross-spectrum is averaged over the frames.
   - A grid of directions (azimuth × elevation) is scanned, and the direction where the pairs agree best is the answer.
   - The search runs twice: coarse first, then fine around the best coarse point.
3. **Evaluate** (`eval/metrics.py`). The error is the azimuth difference with wrap-around handled, so 179° vs −179° counts as a 2° error.

## Coordinates

- World frame in metres, with z pointing up.
- The array centre is at `(0, 0, height_m)`. Mic positions in the array config are relative to that centre.
- Azimuth is `atan2(y, x)` in degrees, in [-180, 180). Elevation is measured up from the horizontal plane.
- The DOA code uses the mic coordinates exactly as written in the config, with no axis swaps.

## Project layout

| Path | Purpose |
|------|---------|
| `configs/array_4mic.yaml` | 4-mic square array, 0.2 m wide, 16 kHz, 1.5 m high |
| `configs/scenario_static.yaml` | Drone at 30° azimuth, about 50 m away, 20 m altitude, 30 dB SNR |
| `configs/pipeline_v0.yaml` | DOA settings: frame length, frequency band, weighting, search grid |
| `sim/engine.py` | `generate_rotor_signal`, `simulate_static_free_field` |
| `pipeline/doa.py` | `estimate_azimuth_deg` |
| `eval/metrics.py` | `compute_azimuth_error_deg`, `true_azimuth_deg`, `format_summary` |
| `run_slice.py` | Runs the whole chain and prints the results |
| `tests/test_physics.py` | Same seed gives identical output; time difference between mics matches theory to within 1 µs |
| `tests/test_slice.py` | End-to-end error < 2°; checks 7 directions around the array; error wrap-around |

## Design notes

- **Bin weighting.** Plain SRP-PHAT counts every frequency bin equally, including the noise-only bins between the rotor harmonics.
  A 0.2 m array has a very wide beam below 750 Hz, so those noise bins pulled the estimate off by 3–7° at 30 dB SNR.
  Each bin is therefore weighted by γ²/(1−γ²), where γ² is how consistent that bin is between mics across frames (Hannan–Thomson ML weighting). This favours the harmonics.
  Over 64 trials (8 seeds × 8 directions), the worst error is 0.1°, which is the step of the fine search grid.
  Setting `weighting: "phat"` switches back to plain SRP-PHAT.
- **Elevation is searched too.** The drone is about 20° above the array. A search over azimuth alone would be thrown off by that.
- **Built for what comes next.** The simulator computes the delay per mic, so a delay that changes over time (moving drone, Doppler) or a second path (ground reflection) can be added later.
- **FFT size.** A 100 ms frame is 1600 samples at 16 kHz, more than `nfft: 1024`. The FFT size is raised to the frame length rather than cutting frames short.

## Next steps

- Tracking the direction over time
- MCP server / agent interface
