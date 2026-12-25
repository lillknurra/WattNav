# Energy Optimizer development plan

Approved development direction: an independent household-level, **read-only**
Energy Optimizer within WattNav. This document records durable design and the
planned milestones, not live issue, PR or release status. Use GitHub issues and
PRs for task scope/progress and [DEVELOPMENT.md](../DEVELOPMENT.md) for gates.

## Architecture and boundaries

The initial 0.1.x integration is vehicle-oriented: its coordinator, config flow,
entity metadata and diagnostics depend on Volkswagen. A household optimizer must
work without a vehicle account, VIN, data request or functioning vehicle login.
Do not put household scheduling into the existing vehicle coordinator.

Keep `custom_components/wattnav/` as the sole HA integration root. Preserve
existing vehicle entry and entity identities. Proposed module boundaries:

| Module | Responsibility |
| --- | --- |
| `providers/volkswagen/` | Existing vehicle provider, unchanged by EO-1 |
| `energy/model.py`, `validation.py` | Pure typed inputs, units, times, quality and price selection |
| `energy/tariffs.py`, `planner.py` (planned) | Marginal tariffs and deterministic offline battery schedule |
| `energy/evaluation.py` (planned) | Replay, comparable costs, coverage and uncertainty |
| `energy/ha_adapter.py`, `coordinator.py` (planned) | Configurable existing HA sources, one coordinator per household |
| `energy/entities.py` (planned) | Read-only household diagnostics and recommendations |

Use existing HA entities for inverter, battery, meter, price, solar and charger
inputs first; do not require new vendor cloud logins. A later household config
entry must be independent of vehicle authentication failures and use stable
household IDs. Existing entries without a new type remain vehicle entries.
Validate setup, unload, reload and listener cleanup; coordinate any shared
config-flow/platform changes with vehicle development first. Use no direct
device service calls or electrical control in Shadow Mode.

## Data contract (EO-1)

- Use UTC aware timestamps internally, explicit source/measurement/observation
  times and a decision time. Reject naive timestamps; measured and observed
  times differ. Distinguish missing, ambiguous, stale, invalid, estimated and
  unknown timestamps. Re-evaluate freshness at the decision time. Do not treat
  unknown as zero or a recently observed proxy as a real measurement.
- Normalize power to kW and SOC to percent; positive battery DC power means
  charge, negative means discharge. Grid AC net import is positive. PV and
  household/EV AC consumption are nonnegative; household load excludes EV.
  A source adapter must validate these semantics, not just map a unit label.
  Signed phase currents are diagnostic only.
- Model battery limits (nominal kWh, min/max SOC, AC charge/discharge kW and
  explicit efficiencies) without house-specific defaults. EV AC energy need
  and departure may be unknown; alias is a non-identifying local label.
- Price data: SEK/kWh, spot excluding VAT separate from optional marginal buy
  and sell prices. Select a single area/source and the latest available snapshot
  per local delivery day at the decision time. Never use later captures or fill
  a new revision's gaps from an older revision. A conflicting selected revision
  is invalid. Quarter-hour slots are half-open in UTC, including 92/100-slot DST
  days and multi-day horizons. Spot completeness is not tariff completeness.
  The offline API caps a requested horizon at 72 elapsed hours.
- Real-world endpoint timestamp layouts, stale proxy reports, W/kW mismatches,
  price revisions and missing data require explicit source adapters. Map and
  validate these during later steps; no vendor timestamp assumptions in the
  neutral domain model.

## Planning and evaluation (EO-2 onward)

Plan 24–48 hours in quarter-hour intervals, using only prices known at decision
time and marking missing future prices. First battery planner should be
deterministic and independently testable (e.g. discrete optimization or a
reference heuristic verified against small exact cases); do not introduce a
heavy solver dependency without justification.

Minimize marginal grid import cost minus export value, battery wear and a
terminal energy value. For AC charge/discharge rates, update stored energy
using `E_next = E + eta_charge * P_charge * dt - P_discharge * dt / eta_discharge`.
Enforce capacity, SOC and power limits; no simultaneous charge/discharge.
Model efficiency and wear without double-counting. Fixed fees that cannot be
affected by dispatch are not marginal prices. Introduce demand tariffs only
after their billing rules are verified.

Start with battery self-consumption; optimized export and multi-EV scheduling
are later scope. Each advisory interval carries recommendation, power,
predicted SOC, input timestamp/quality, reason and estimated cost. Missing
critical inputs block or degrade planning explicitly. Replan on new prices or
meaningful state changes with bounded frequency and computation time.

Offline replay and live Shadow Mode must compare the same initial conditions,
loads, known price inputs and terminal SOC/value. Keep perfect-hindsight
benchmarks separate from causal replay. Track import/export, cost, battery
throughput, quality coverage, unresolved EV needs and violations. Do not
extrapolate a single short period to a guaranteed annual saving.

## Development milestones

| Task | Proposed branch | Risk | Acceptance / non-goals |
| --- | --- | --- | --- |
| EO-1: data model | `feature/energy-data-model` | Normal | Pure immutable models, unit/quality/price validation, synthetic tests and this plan; no runtime attachment |
| EO-2: battery planner | `feature/energy-battery-planner` | Normal | Tariff, deterministic schedule and offline replay; exact small cases, energy/SOC/terminal constraints; no runtime control |
| EO-3: home inputs | `feature/energy-home-inputs` | Normal | Read-only configurable HA sources, independent household entry/lifecycle, unchanged vehicle identities; no external commands |
| EO-4: Shadow Mode | `feature/energy-shadow-mode` | Normal | Read-only HA recommendation, diagnostics, expiration/replanning, tests proving no commands, separately authorized runtime check |
| EO-5: EV advisory | `feature/energy-ev-advisory` | Normal | Optional kWh/departure targets, multi-charger constraints, unmet need visible; no load control |
| Future active control | Separate approved design | Critical | Independent protection, sole control ownership, readback, rollback, safety review and separately authorized physical tests |

EO-1 and EO-2 are independent of vehicle authentication. EO-3 touches shared
entry/platform files and should be coordinated after vehicle changes. EO-4
requires EO-2 and EO-3; EO-5 is optional for the first battery Shadow Mode.
Work on one bounded approved issue/branch and review PR at a time; refresh
main between tasks. Do not automatically start the next item.

## Verification and release

- Use Python 3.12 and the existing unit tests, compilation, JSON validation,
  diff/privacy review, hassfest and Marketplace/HACS CI. Keep mandatory checks.
  Scope-appropriate HA runtime/device validation is independent of CI.
- Use only synthetic, non-identifying fixtures in public Git. Real household
  telemetry, credentials, VINs, account IDs, raw exports, HARs, HA configuration
  and private analyses stay outside the repository. No personal defaults.
- Shadow Mode proposes only. Existing charger/battery protection remains
  authoritative. Future active control requires explicit design, safety review,
  fast and verified local telemetry, BMS/installation limits, fail-safe
  behavior, manual override and separately authorized physical validation.
- Proposed first public Shadow Mode milestone is experimental `0.2.0`, subject
  to coordination with vehicle releases and owner approval. Do not change
  release identity for ordinary development commits. Merge, release, install,
  deploy and real-device operation require separate owner approval.
- Track current work and evidence in issues/PRs. No parallel SCRATCHPAD or
  handoff status file is required.

## Open design questions for later approved tasks

Confirm HA entity semantics (AC/DC, EV inclusion, timestamps and freshness),
price horizon source, actual marginal tariffs and effectiveness of existing
EV protection before runtime use. Validate over varied days and real charging
sessions outside public Git. No live savings, physical safeguards or successful
vehicle authentication are established by EO-1 tests.
