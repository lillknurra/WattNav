# WattNav 0.3.15 (experimental prerelease)

- An aged Easee status is shown as **Senast rapporterat: …** while WattNav still
  assesses the assigned vehicle connection as connected. If no valid prior
  status is available, the card shows **Status okänd**.
- Explicit charger faults, offline and confirmed source loss remain errors. A
  new valid status observation updates its own card automatically; unplugging
  remains immediate.
- Actual charging power may still be **Okänd** after its freshness limit.
  Planning and assignment freshness rules are unchanged.
- This is a local simulation/read-only integration update. No Home Assistant
  configuration, device control, migration or release action is included.
