# WattNav 0.3.25 (experimental prerelease)

- Issue #72: keep the finish-by time picker inline in its charger card. The hour
  cycles across midnight and can be changed by keyboard or buttons; minute
  choices are limited to 00, 15, 30 and 45. Existing off-grid times are rounded
  to the nearest quarter only in the open picker and are not submitted until
  the user applies them.
- Charging plans remain WattNav-local simulations. This release does not
  control vehicles, chargers, inverters or batteries.
- No live Home Assistant or physical-device validation is claimed.
