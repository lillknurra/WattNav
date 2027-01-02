# WattNav 0.3.21 (experimental prerelease)

- Keep guest charge-goal controls visible when known-vehicle-only target state
  is missing. Show an explanation and keep confirmation disabled when required
  guest controls are missing or out of sync, including the deadline control
  for finish-by goals. Known-vehicle readiness behavior is unchanged.
- Guest charge goals still use manually entered remaining energy or time and
  maximum power; they do not assume battery capacity or SOC.
- Charging plans remain WattNav-local simulations; this release does not
  control vehicles, chargers, inverters or batteries.
- No live Home Assistant or physical-device validation is claimed.
