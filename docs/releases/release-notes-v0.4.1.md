# WattNav 0.4.1 (experimental prerelease)

## Easee connection status retention (#92)

- The charger card keeps showing the latest valid, source-scoped connection
  classification without expiring it after ten minutes. A newer valid status
  replaces the previous one; old status is no longer rendered as **Unknown**
  solely because no state change/report occurred for a while.
- Diagnostics retains the original Home Assistant observation timestamps and
  current source reasons so age, missing/unavailable state and source mismatch
  remain inspectable outside the default dashboard.
- A retained display status is not current feedback and cannot satisfy the
  current-evidence gates for Easee start/stop actions. Missing, invalid or
  mismatched sources without safely associated valid history remain unknown.

## Validation and limitations

Regression coverage uses synthetic Home Assistant states and mocked service
calls. This prerelease does not claim validation against a live Home Assistant
installation or physical Easee charger.
