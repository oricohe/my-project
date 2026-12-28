# Glossary

One word for one thing. Use these words in code, tests, docs and reports.

**ground**
The deterministic program whose numbers we trust: simulator, pipeline run and scorer together. It does not mean the earth.
_Avoid_: using "ground" for the surface under the drone (say **ground surface**)

**ground reflection**
Sound that reaches a microphone after bouncing off the ground surface.
_Avoid_: echo, multipath

**ground truth**
The drone's real position and motion, known because we set them in the scenario.
_Avoid_: label, answer

**direction**
Azimuth and elevation together, seen from the array centre, in degrees.
_Avoid_: location, position (those include distance)

**azimuth**
Horizontal angle `atan2(y, x)`, in [-180, 180) degrees.
_Avoid_: heading, bearing (heading is where the drone is flying)

**range class**
near, medium or far, by horizontal distance (limits in `docs/spec.md`).
_Avoid_: range (alone), distance estimate

**trend**
Whether the drone is approaching or receding.
_Avoid_: velocity, speed

**layout**
How many microphones there are and where each one sits inside the box.
_Avoid_: geometry, configuration

**pipeline**
The processing blocks and their parameters that turn audio into estimates. The agent changes this and the layout.
_Avoid_: model, algorithm

**scenario**
One simulated flight: path, rotor sound, noise and seed.
_Avoid_: test, sample

**development suite**
Scenarios the agent may run and inspect.
_Avoid_: training set

**held-out suite**
Scenarios used once, for final scoring. The agent never sees them.
_Avoid_: test suite (that means the pytest tests)
