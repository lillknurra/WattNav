# WattNav 0.3.20 (experimental prerelease)

- Clarify guest/unknown vehicle planning: enter remaining energy in kWh or
  remaining time at the selected maximum power. No battery capacity or SOC is
  assumed.
- Keep guest-goal confirmation disabled while connection is unplugged or
  unknown. A connection change does not create or confirm a goal automatically.
- Charging plans remain WattNav-local simulations; this release does not
  control vehicles, chargers, inverters or batteries.
- Automated CI passed on the exact release candidate. No live Home Assistant or
  physical-device validation is claimed.
