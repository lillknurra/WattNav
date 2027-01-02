# WattNav 0.3.14 (experimental prerelease)

## What's changed

- The dashboard and the existing **Bil ansluten till laddbox** binary sensor
  now present the same backend connection assessment.
- Plan updates, assignment changes, and planner unload/reload recalculate and
  republish the sensor without requiring a new Easee observation.
- Raw Easee observations remain the planner's inputs, and actual charging power
  remains a separate observation. Insufficient connection evidence remains
  unknown and does not change the separate power-quality assessment.
- No physical vehicle, charger, inverter, or battery control is added.

## Validation

Local validation passed with 294 unit tests and 49 frontend tests on Python
3.14.6, plus Python compilation, JSON validation, and `git diff --check`.
Python 3.12 and the CI, hassfest, and Marketplace checks must pass for the
release commit. Installation and behavior in Home Assistant or on real devices
have not been verified.
