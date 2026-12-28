# Acoustic drone localization agent: spec

This file is the source of truth. Tests check the code against this spec. If they disagree, the code is wrong, or the spec needs a change that Ori approves first.

## Goal

An agent improves a signal-processing pipeline that listens to one small microphone array and reports, for one drone:

1. **direction**: azimuth and elevation, in degrees (the precise output);
2. **trend**: approaching or receding;
3. **range class**: near, medium or far (a rough output, not metres).

The question the project answers: does an agent that reads failure reports build a better pipeline than a search program with the same number of simulator runs?

## Non-goals

- Range in metres, or speed in m/s. The proposal had both; they were reduced to a range class and a trend because one compact array has only indirect range cues.
- A second station, or microphones outside the box described below.
- Real-time operation. The pipeline must be causal, but it does not have to run live.
- Proof on field recordings. Results hold for the simulator, and the report must say so.

## Anti-goals

The project must never:

- let the agent see held-out scenarios, their scores, or their ground truth before final scoring;
- report a number that did not come from a run of the ground;
- let the agent change the simulator, the scorer, the scenarios or a committed test to improve its score.

## Boundary

| The model reasons about | The ground computes |
| --- | --- |
| Why a scenario failed | Simulated microphone audio |
| Which pipeline or layout change to try next | Direction, trend and range class from that audio |
| When to stop | Errors against ground truth, per scenario |

One tool call is one run of the ground. No tool searches or optimises: the search is the agent's job.

**Ori approves** before: a new Python processing block enters the pipeline; anything in `sim/`, `eval/`, `tests/` or this file changes; the held-out suite is opened.

### Inputs the agent may change

| Input | Allowed |
| --- | --- |
| Direction method | GCC-PHAT, SRP-PHAT, MUSIC |
| Frequency band | inside 80 to 7900 Hz, low < high |
| Frame length | 20 to 500 ms |
| Harmonics tracked | 1 to 10 |
| Tracker | none, Kalman, particle filter |
| Tracker process-noise scale | 0.001 to 10 |
| Number of microphones | 4, 5, 6 or 7 |
| Microphone positions | anywhere in the box, on a 1 cm grid, at least 4 cm apart |

Anything outside this table is refused with a `ValueError`.

### Microphone layout

All microphones sit in one cube, the box, centred 1.5 m above the ground surface. Its side is an experiment setting: **10, 15, 20 or 30 cm**, starting with 10. In array coordinates, x, y and z each run from minus half to plus half the side, limits included. Positions are on the 1 cm grid measured from a corner of the box.

- **Ori sets the box size, not the agent.** A larger box is expected to give better direction, so an agent free to choose would simply take the largest.
- First, the fixed v0.1 pipeline runs the development suite on all four sizes. This needs no language model and shows what size alone gives.
- The full comparison (SC9 and SC10) uses the **20 cm** box. Ori chose it on 2026-12-28 from the four-size run, before any agent run. Other sizes get an agent run only if time allows.
- The agent may move every microphone and choose how many there are.
- One layout serves the whole suite. It cannot change between scenarios.
- **Every microphone must earn its place.** From the layouts tried, the final one is the smallest count whose median direction error on the development suite is within 10% of the best.
- B1 and B2 may change the layout under the same limits and the same count rule.
- The starting layout is a 4-microphone square with one microphone at each vertical edge of the box, as close to mid-height as the grid allows.
- SC2 and SC5 are checked on the 20 cm square in `configs/array_4mic.yaml`.

This changes the proposal, which kept the geometry fixed. The report must say so.

### Range classes and trend

| Class | Horizontal distance from the array |
| --- | --- |
| near | less than 50 m |
| medium | from 50 m up to, not including, 150 m |
| far | 150 m or more |

Trend is the sign of the change in distance over the scored window. Scenarios where the distance changes by less than 5 m are not scored for trend.

### Scoring time

An estimate made at time t is compared with where the drone is **at time t**, not with where it was when the sound left it. The delay from sound travel and from the analysis window therefore counts as error.

### Suites

Both suites have 12 flights of 4 seconds from the same recipe, `eval/scenarios.py`: 4 start near, 4 medium and 4 far, with a balanced mix of noise, speed and ground reflection. Drones differ in loudness and pitch.

- The **development suite** is `configs/suites/dev.yaml`.
- The **held-out suite** is drawn at random on Ori's computer and kept outside the project. Only its SHA-256 is committed, so a later change is caught.
- A pipeline must answer every 0.25 s from 0.5 s to the end. Leaving out a hard moment is refused.
- The suite score is the median direction error over all those answers: the angle between the true and the estimated direction.

## Constraints

- One rigid array of 4 to 7 microphones inside the box above, sampled at 16 kHz.
- Passive and causal: an estimate at time t uses only audio up to t.
- Fixed seeds: the same input gives the same output.
- The development suite runs in 60 s or less on Ori's laptop, without a GPU.
- Agent, B1 and B2 each get the same budget: 40 development-suite runs.
- CI runs unit tests only: no secrets and no live agent.

## Success criteria

A test that checks a criterion has its ID in its name, for example `test_sc3_...`.

### Ground (unit tests, in CI)

- **SC1, determinism.** Two runs with the same config and seed give identical audio.
- **SC2, static delay.** The time difference between two microphones matches geometry to within 1 µs at 100 dB SNR.
- **SC3, Doppler.** With c = 343 m/s, a 150 Hz tone moving straight at the array at 20 m/s is received at **159.29 Hz**, and moving straight away at **141.74 Hz**, each within 0.5 Hz.
- **SC4, ground reflection.** Source 20 m high, microphone 1.5 m high, 50 m apart horizontally: direct path **53.31 m**, reflected path **54.43 m**, reflection later by **3.25 ms**, within one sample (0.0625 ms).
- **SC5, direction.** Static drone, free field, 30 dB SNR: azimuth error below 2° in every quadrant.
- **SC6, scoring.** Azimuth error wraps (179° against -179° is 2°). 49.9 m is near, 50 m is medium, 150 m is far.
- **SC7, refusal.** A config outside the allowed table raises `ValueError` and produces no score.
- **SC8, held-out is sealed.** No tool given to the agent returns held-out scenarios, scores or ground truth.

### Agent (local eval, not in CI)

- **SC9, better than search.** On the held-out suite, the agent's median direction error is lower than both baselines in at least 3 of 5 independent runs:
  - **B1**: fixed SRP-PHAT and Kalman pipeline, parameters and microphone layout tuned by search;
  - **B2**: random search over the same building blocks and layouts.
- **SC10, feedback matters.** The agent with real failure reports beats two controls on the same measure:
  - **one-shot**: the model proposes one config with no feedback;
  - **negative control**: the agent gets failure reports shuffled between scenarios.
- **Also reported, with no pass mark:** box size, number of microphones, 90th-percentile direction error, trend accuracy, range-class accuracy, and simulator runs used.

If SC9 or SC10 fails, the report says so. That is a valid result.

## Known risks

- **Too easy.** With a static drone the v0.1 pipeline is nearly perfect down to 0 dB SNR, and tuning the frequency band alone fixes much of the error at -10 dB. The suites therefore need motion, ground reflection and low SNR.
- **Positions suit a search program.** Seven microphones have 21 coordinates, and numeric search may place them better than a language model. The report must separate gains from layout and gains from pipeline changes.
- **Trend is not visible in pitch alone.** The rotor's true pitch is unknown, so a shifted pitch does not say which way the drone moves. Change in level over time is the first cue to try.
- **Range class may not beat chance.** Level depends on how loud the drone is. If range-class accuracy is no better than always guessing the most common class, the report states that an array this small cannot give range.

## Is the ground good enough? (the six course criteria)

| Criterion | Status | Evidence |
| --- | --- | --- |
| Importable, callable, no GUI | yes | `run_slice.run()` |
| Open source or free | yes | own code on NumPy and SciPy |
| Deterministic | yes | `test_sc1_determinism` |
| Bounded and fast | yes | the development suite takes seconds; the report prints its runtime |
| Testable against a known answer | yes | `tests/test_physics.py` |
| Non-trivial | yes | v0.1 has a median direction error of about 4 degrees on the development suite with the 20 cm square |
