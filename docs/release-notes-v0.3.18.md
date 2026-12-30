# WattNav 0.3.18 (experimental prerelease)

- Always show a read-only “Gästbil / okänd” vehicle profile. Editable vehicle
  profiles are created only for vehicles with a confirmed known assignment.
- Explain that phase bars show relative levels when no current limit is
  reported; when a limit is reported, bars are scaled to that limit.
- Remove redundant assignment and connection reconfirmation notes from charger
  cards while preserving the pending note for a known-vehicle reassignment.
- WattNav planning remains a local simulation. This release does not control
  vehicles, chargers, inverters or batteries and does not update a Home
  Assistant installation.
