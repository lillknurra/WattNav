# WattNav 0.3.27 (experimental prerelease)

- Issue #75: EV planning uses the latest valid reported charger and vehicle
  values regardless of age. Temporarily missing source states retain the last
  known readings during the integration runtime, with their original timestamps.
- Old charger power, session energy and SOC are labeled as last reported and
  are not presented as current physical evidence. An old price-sensor report
  is usable only for valid future quarter-hour intervals; missing intervals
  remain missing.
- Old Easee Status, Pilot and Online values do not block owner confirmation of
  a local plan; a current disconnect still blocks confirmation, and stale
  connection evidence remains unknown in the dashboard.
- Replace generic waiting labels with specific Easee states such as waiting to
  start charging or waiting for load balancing. Connection remains a separate
  indicator.
- Charging plans remain WattNav-local simulations; this release does not
  control vehicles, chargers, inverters or batteries.
- No live Home Assistant installation or physical-device validation is claimed.
