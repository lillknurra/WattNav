# WattNav 0.3.28 (experimental prerelease)

- Issue #77: simplify the default dashboard by showing available charger,
  vehicle and Lastvakt values directly, without freshness, observation-time or
  source-quality annotations. Unknown and unavailable readings remain unknown.
- Keep observation timestamps, data quality and source-state details available
  in the WattNav Diagnostics view. Planning and connection semantics are
  unchanged.
- Charging plans remain WattNav-local simulations; no physical device control
  is included. No live Home Assistant or physical-device validation is claimed.
