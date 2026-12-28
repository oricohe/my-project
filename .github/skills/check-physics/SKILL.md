---
name: check-physics
description: Checks a simulator change against an answer worked out by hand. Use whenever sim/ changes or a new acoustic effect is added (delay, Doppler, level, ground reflection).
---

# Check physics

1. Name the criterion in `docs/spec.md` that covers the effect. If there is none, stop and ask Ori to add one.
2. Work out the expected number from geometry and the speed of sound in the array config. Do not import anything from `sim/` for this: a test that reuses the simulator's formula cannot catch its mistakes.
3. Write the test with that number and the spec's tolerance. Put the criterion ID in its name.
4. Run it before changing `sim/`. It must fail for the expected reason. If it already passes, say so.
5. Change `sim/`, then run the whole suite.
6. Break the effect on purpose (for example, flip a sign), confirm that the test fails, then undo the break.
7. Report the expected number, the measured number, the tolerance, and what the deliberate break did.
