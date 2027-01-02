# WattNav 0.4.0 (experimental prerelease)

## Optional Easee plan-following actions (#82)

- WattNav can follow its simulated quarter-hour plan by calling the owner's
  existing Home Assistant start/stop actions for a selected Easee charger.
- The global automatic-control option is **off by default**. Each charger must
  have one start and one stop action configured. Each must be a single direct
  service call targeting one registered entity on that same charger device.
  Scripts, automations, scenes, templates, multi-target actions and non-empty
  service data are rejected.
- A command is sent only with current status, power and required connection
  evidence. Missing, stale, unavailable or mismatched feedback blocks commands.
  Command submission and later observed charging/stopped state are presented
  separately. Failures are visible and commands are not retried automatically.
- A generic warning notes that Easee schedules or other Home Assistant
  automations may counteract the plan; WattNav cannot discover every rule and
  does not alter those schedules, automations, protections or Equalizer.
- Turning control off prevents additional WattNav calls; it does not send an
  implicit stop action. If a charger is already charging, use the existing HA
  or Easee controls to stop it.

## Validation and limitations

Python regression tests and frontend browser checks use synthetic states and
mocked Home Assistant service calls only. No live Home Assistant installation,
Easee service semantics or physical charger behavior is verified by this
prerelease. Keep the feature disabled until the owner has reviewed the exact
start/stop actions. For staged use, enable one charger at a time and inspect
its **Automatic charging control** diagnostic sensor for both request and
observed state. For rollback, disable **Automatic Easee control** first, use
the previous approved WattNav version, then verify the charger's state through
its existing controls.
