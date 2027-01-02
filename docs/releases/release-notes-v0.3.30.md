# WattNav 0.3.30 (experimental prerelease)

- Issue #83: display the latest valid Easee and Equalizer/Lastvakt values and
  derived charging totals regardless of age. Missing, invalid, unavailable or
  conflicting sources remain unknown.
- Keep observation timestamps and machine-readable data-quality reasons in
  Diagnostics. When current connection evidence is unavailable, the dashboard
  may show an explicitly historical last-known connection; it is not proof of
  a current physical connection.
- No physical charger control or changes to Easee, Equalizer or Home Assistant
  protections are included.
- No live Home Assistant or physical-device validation is claimed.
