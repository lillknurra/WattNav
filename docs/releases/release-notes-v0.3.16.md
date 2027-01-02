# WattNav 0.3.16 (experimental prerelease)

- A fresh Easee observation that confirms the vehicle is plugged in now takes
  precedence over an older retained plan connection state.
- The plan's previously confirmed connection remains a display-only fallback
  when the current charger evidence is unknown; explicit unplug evidence still
  wins immediately.
- This remains a read-only observation and local-planning update. No device
  commands or changes to existing charger/battery protections are included.
