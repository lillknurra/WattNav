# WattNav 0.4.2 (experimental prerelease)

## Energy resource inputs and setup (#96)

- Add read-only solar-production, battery state-of-charge and household-load
  resource inputs. Each mapping records the signal's unit and observation
  timestamp; valid sensor entities may come from different Home Assistant
  devices or have no device assignment, while source type and data contracts
  remain validated.
- Create the WattNav EV-planning singleton automatically during initial setup.
  Its options cover the price source and simulated power budget; charging
  planning and goal confirmation remain dashboard workflows.
- Organize **Add device** source choices into vehicle, charger/Lastvakt, solar,
  battery and household-load categories.
- The new resource inputs are read-only and do not alter allocation or issue
  physical commands. Existing owner-configured, opt-in Easee control behavior
  is unchanged.

## Validation and limitations

Automated checks use synthetic Home Assistant fixtures. No live Home Assistant
installation or physical-device validation is claimed.
