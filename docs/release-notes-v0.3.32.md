# WattNav 0.3.32 (experimental prerelease)

- Issue #86: document how to hard-reload Home Assistant's frontend after a
  WattNav update in English and Swedish. Instructions include Windows shortcuts,
  Chrome/Edge on Mac, and Safari's Develop → Empty Caches method.
- Clarify that a hard reload refreshes browser frontend files without changing
  Home Assistant configuration or WattNav data. A Home Assistant restart is
  still needed when updated integration backend code has not been loaded or
  Home Assistant reports a setup error.
- Refresh frontend cache-busting references and diagnostics version metadata.

Validation for this candidate is recorded in its pull request. No live Home
Assistant or physical-device validation is claimed.
