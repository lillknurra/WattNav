# WattNav 0.3.29 (experimental prerelease)

- Issue #79: simplify vehicle assignment choices to configured vehicles and
  Guest/unknown. Legacy unassigned records are preserved rather than silently
  mapped to a vehicle.
- Allow guest ASAP goals without a guessed energy or duration. The local plan
  simulates earliest price-known quarters within the planning horizon without
  claiming an estimated total need or completion time. Economic and finish-by
  guest goals continue to require an explicit need estimate.
- Goal confirmation still requires verified connection; assignment alone does
  not claim that a vehicle is connected. No physical device control is added.
- No live Home Assistant or physical-device validation is claimed.
