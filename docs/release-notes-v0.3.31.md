# WattNav 0.3.31 (experimental prerelease)

- Issue #85: add a per-charger connection diagnosis to the WattNav Diagnostics
  view. It explains the current assessment, source reasons, HA observation
  times and the latest transition observed during the current Home Assistant
  runtime. Missing, unavailable, mismatched and stale evidence remains
  uncertain; a reporting gap is not presented as a physical disconnection.
- The latest transition is held only in integration memory and is lost on
  restart/reload. No permanent raw telemetry history, charger commands or
  changes to existing protections are included.

Validation for this candidate is recorded in its pull request. No live Home
Assistant or physical-device validation is claimed.
