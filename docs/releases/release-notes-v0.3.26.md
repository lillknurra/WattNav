# WattNav 0.3.26 (experimental prerelease)

- Issue #65: keep explanatory metric context in hover/focus tooltips instead of
  persistently showing it. Tooltips remain keyboard accessible and are clamped
  to the viewport to avoid horizontal overflow.
- Issue #71: restore visible overview labels and compact labeled Lastvakt phase
  bars. Preserve the fixed 25 A visual scale and existing unknown/stale data
  semantics.
- Charging plans remain WattNav-local simulations. This release does not
  control vehicles, chargers, inverters or batteries.
- No live Home Assistant or physical-device validation is claimed.
