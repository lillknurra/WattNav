# Energy Optimizer development plan

Approved development direction: an independent household-level Energy
Optimizer within WattNav. Recommendations remain read-only; the separately
approved 0.4.0 Easee feature is limited to opt-in start/stop calls through
owner-configured HA actions. The next product sequence is EV charging control,
then separate Dyness battery control, then appliance-specific household
control. This document records durable design and planned milestones, not live
issue, PR or release status. Use GitHub issues and PRs for task scope/progress
and [DEVELOPMENT.md](../../DEVELOPMENT.md) for gates.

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

## Product roadmap: EV, battery, then appliances

The implementation order is deliberately an EV-first vertical slice toward
useful physical charging control. Each capability still gets its own approved
Issue, validation and opt-in boundary; this roadmap is not authorization to
change Home Assistant configuration or operate physical equipment.

1. **EV charging control (next).** Build on the existing local planner and
   bounded, owner-configured Easee start/stop actions. The plan should consider
   configured electricity-price inputs, solar production, non-EV household
   consumption and Dyness battery state of charge (SOC) when those inputs are
   configured and their source semantics are validated. WattNav must not assume
   sensor IDs or meanings from screenshots; a separate task must establish
   mappings, units, timestamps and whether household load includes EV charging.
   Dyness SOC is an input to EV decisions only in this stage: WattNav does not
   command the battery. Keep the existing Easee and installation protections
   authoritative, preserve owner-selected HA actions, and report observed
   action outcomes separately from the requested state.
2. **Dyness battery control.** In a later, separately scoped iteration, add
   battery-specific scheduling/control using explicitly configured HA controls
   and validated SOC, power, limits, operating modes and readback. This is a
   distinct controllable resource, not an extension silently implied by using
   SOC in EV planning. Existing battery/inverter protections and user/HA
   ownership remain authoritative.
3. **Appliance-specific household control.** Add individual integrations only
   when each appliance's supported control and constraints are established.
   Pool pumps, pool heat pumps, Nibe/heating and similar loads need separate
   profiles for permitted schedules, comfort/process constraints, minimum
   run/off times, priorities and feedback. Do not model them as interchangeable
   generic switches or issue commands based only on price.

For all stages, begin with configured Home Assistant entities/actions rather
than adding vendor logins. Validate missing, stale, contradictory and failed
feedback explicitly; do not convert uncertainty to zero or claim an action
succeeded merely because a service call returned. Manual override, disable and
recovery behavior belong in each implementation's acceptance criteria. The
roadmap does not prescribe one global freshness cutoff: use each source's
meaning and age in the relevant decision, while retaining last-known display
behavior where already established.

## Vehicle and charging roadmap

Release targets are planning milestones, not commitments or authorization to
implement the following step.

| Target | Scope |
| --- | --- |
| 0.1.8 | VW continuous telemetry, selective mapping, observed vehicle capabilities and time/quality handling |
| 0.1.9 | Read-only Stellantis/Peugeot via explicitly selected existing HA entities; refine VW labels, charging-time availability and quality diagnostics |
| 0.2.0 | Read-only Easee inputs, multiple chargers, manual vehicle/charger association including unknown vehicles |
| 0.2.1 | Read-only Equalizer and editable HA source mappings; preserve entry identities and manual assignment |
| 0.3.0 | Advisory EV scheduling with departure times, charge targets, price inputs and simulated scheduling |
| 0.3.3 | Generic native dashboard and local EV planning controls; three strategies and safer assignment swaps; no physical control |
| 0.3.4 | Packaged HA Custom Dashboard Strategy, registry-driven dashboard mapping, compact native views and sidebar options; no physical control |
| 0.4.0 | Bounded opt-in Easee start/stop actions; household recommendations remain read-only |
| 0.4.1 | Keep the latest valid, source-scoped Easee connection status visible without an age cutoff; retain current-evidence gates for physical actions |
| Next EV iteration | Use configured prices, PV, household load and Dyness SOC as validated planning inputs to improve EV charging decisions; keep battery control out of scope |
| Later Dyness iteration | Separately approved battery-specific control with explicit HA controls, validated limits and readback |
| Later appliance iterations | Individually scoped control for each supported household appliance and its own constraints |

Vehicle providers normalize SOC, charge limit, charging status, optional
capacity and telemetry quality. Charge type, vehicle power/energy and estimated
time are supplemental. Never infer cable connection from a noncharging or
error status. Easee is the intended primary source for charger-side power and
connection after verified association; historical vehicle status is not a
real-time control input. Do not equate HV battery DC power with AC grid load.

Capacity must be configurable as usable kWh per known vehicle for planning;
unverified VW energy_contents values are not a capacity source. For unknown
vehicles support a manual energy budget or requested charging duration and
departure; full charge cannot be promised without vehicle SOC/capacity.
Ladder of user goals: required departure/target first, then flexible economic
charging and unmet-needs reporting within installation and charger limits.
A user target above the vehicle's configured charge limit must be flagged,
not automatically changed. Existing EO-1 typed model is the foundation;
additional provider-neutral vehicle and scheduling contracts are future work.

VW 0.1.8 maps only allowlisted continuous-data fields. Preserve exact per-field
timestamps if provided, distinguish single report-time estimates from multiple
unrelated capture times, and do not infer measurement time from ZIP delivery.
Power unit is kW for the specific battery_state_report.charge_power dictionary
path; compare with real charger observations before using in planning.
Charge energy is not a lifetime meter. Capability discovery is per vehicle;
temporarily absent signals are unavailable, never converted to zero. Do not
map climate/lock/location data or uncertain energy_contents units.

The 0.1.9 Stellantis adapter uses existing Stellantis Vehicles HA sources,
not private mobile API calls. Manual mapping is per upstream device; validate
provenance on each read. HA state update times are observations only, never
vehicle measurement timestamps. Optional inputs are discovered when decodable.
Direct access remains an open research item: official B2C requires application
registration and requested access; free continuous direct access is unverified.
Do not add control or wakeups.

0.2.0 adds separate Easee charger entries through existing HA entities
with semantic registry keys (easee_status, power, session_energy, pilot_mode,
online) and per-charger source device checks. Require status and power;
optional pilot corroborates connection, optional online gates telemetry.
At the 0.2.0 design stage, the proposal expired observations at 10 minutes;
that historical cutoff was later removed for displayed connection state in
0.4.1. Keep reported status,
actual AC power and session energy separate. Manual association is persisted
local intent, not detection; multiple guest cars are independent, known cars
are unique across chargers, missing/conflicting assignments are explicit.
No automatic identity, no charger controls, no Equalizer inputs or planning
in this release; the next advisory milestone requires confirmed session
association and source semantics before any schedule can rely on them.
For the 0.3.11 exception for already confirmed plans with a configured pilot,
see the [current planning guide](../guides/ev-advisory-sv.md#easee-anslutning-och-paus).
Since 0.3.12 the dashboard can display that connection assessment for the
matching assignment while actual power is unavailable. See the
[dashboard guide](../guides/dashboard-ev-planning-sv.md#innehåll-och-uppdatering).

0.2.1 adds an independent Equalizer entry: active import and export power
separate, per-phase current and phase-neutral voltage from explicit Easee
attributes, optional reported max continuous current, online status and
conservative HA observation expiry. The master charger may separately report
its Equalizer limit; this is not spare current. Do not infer phases from
max values or mix actual electrical protection with advisory data. No headroom
or scheduling calculation. HA mappings can be edited in options on the same
source device; preserve entry identities and assignment. Removed optional
fields are hidden without deleting registry identity. User-disabled entities
stay disabled. Actual HA setup and phase metadata require live verification.

0.3.0 implements the owner-approved EV-first ordering: the independent advisory
EV entry and pure planner are developed before the battery-only EO-2/3/4
sequence. It uses EO-1 price contracts and cached provider snapshots, not the
future battery runtime. Mandatory energy is maximized first, then flexible
energy, then cost among these feasible allocations. Individual infeasible
goals are reported, not promised or silently reprioritized. A configurable
aggregate AC budget is a scenario assumption (not an Equalizer-derived
electrical limit); per-vehicle limits are manually configured. Only full
unelapsed, explicitly priced quarter-hour intervals can be used. The result
uses one price basis. Target above reported vehicle charge limit is flagged;
unknown actual SOC requires confirmed manual estimate. Guest energy or time
is a manual remaining need, not verified SOC. Goals require observed connection
and explicit manual confirmation, expire after 45 minutes and are invalidated
on observed disconnection/assignment change or HA restart. Replan in detached
CPU-only executor, no vehicle API calls. Manual energy estimates do not
automatically subtract actual delivered energy. The local plan attributes
contain the simulated schedule; shareable diagnostics omit numeric telemetry,
timestamps, identifiers and private labels.
0.3.1 adds official Nord Pool discovery and read-only action retrieval, independent
per-date cache/retry, validated SEK/MWh conversion and retention of both generic
sensor formats. Add native local date/time input (reject ambiguous DST), saved
priority/local clock suggestions, price coverage without goals, and per-vehicle
summary. A measured fresh SOC can extend an owner-confirmed same observed
connection up to 48 h, but manual estimates still expire after 45 min and
expired/invalidated confirmations never revive automatically. Existing price
settings may be changed in options; no forced migration or helper dependencies.
0.3.1 owner field test confirmed partial nonzero price coverage, but uncovered
the missing planner_menu options handler and untranslated frontend labels.
0.3.2 fixes handler dispatch, provides readable selector fallback labels and
expands anonymous diagnostics to accepted market-price intervals, observation
times, spot statistics and relative per-goal simulation results. Distinguish
coverage from price correctness; use the downloaded report to compare against
the official Nord Pool action and verify cost, budget and deadlines. Actual HA
rendering and live price/goal verification remain pending. The report excludes
local names, identifiers, actual SOC and meter telemetry; review simulated
energy/departure information before sharing.
At the 0.3.2 milestone, battery planner EO-2 and household Shadow Mode were
recorded as separate future tasks. No control or real electrical safety limits
were established by that release.

0.3.3 added local-only dashboard controls over the existing EV planning model:
one atomic assignment store and generation invalidation, explicitly confirmed
goal actions, vehicle-keyed saved profiles, charger-keyed simulation caps, and
economic / finish-by / ASAP strategies. The optimizer preserves mandatory
energy first, then maximizes ASAP delivery, then economic energy, and chooses
earliest ASAP intervals before minimizing the price objective. These are
simulation assumptions, not electrical limits. In 0.3.4, a packaged HA Custom
Dashboard Strategy uses authenticated registry lookup and the same Python
renderer as the compatibility CLI. HA's strategy dialog owns dashboard name,
URL, icon and sidebar settings. Existing v0.3.3 dashboards remain untouched;
user takeover produces a normal HA dashboard that is no longer strategy-updated.
No HACS cards or physical controls are added. Actual HA runtime and visual
rendering remain separate verification classes.
The older EO-2 dependency sequence below was superseded by the EV-first
roadmap above; it is retained here only as historical design context.

VW timestamp investigation: the supplied continuous data dictionary defines
unique UUIDs but not report groups linking each signal to a capture-time UUID.
The flat data export has multiple generic capture-time keys and separate
range/profile timestamps without row-level association. Keep unknown measurement
time unless a real field timestamp or a single report-time estimate exists;
do not infer from adjacency or latest timestamp. Suppress remaining charge time
when active charging is not available. Preserve source observation/report
distinctions in later planning decisions.

## Development milestones

| Task | Proposed branch | Risk | Acceptance / non-goals |
| --- | --- | --- | --- |
| EV-1: configured energy inputs | `feature/ev-energy-inputs` | Normal | Auto-create one persistent planner device; group source addition into vehicle, charger/Lastvakt, PV, battery and household-load dropdowns; map PV, non-EV household load and battery SOC/power with explicit units and separate source/HA times; keep values read-only and do not yet change EV allocation or issue commands |
| EV-2: energy-aware EV control | `feature/ev-energy-aware-control` | High | Use validated inputs in EV plan decisions and the existing owner-selected Easee HA start/stop path; expose requested vs observed result, handle action failure/disable/manual override; do not modify protections or other automations |
| Dyness-1: battery-specific control | `feature/dyness-control` | High | Separately scoped charge/discharge behavior through configured HA controls with validated limits, state feedback and disable/recovery; no implied coupling to EV implementation |
| Appliance-1+: per-appliance control | Separate `feature/<appliance>-control` branches | High | One appliance per bounded task, with supported controls, process/comfort constraints, timing limits, feedback and explicit user goals; no generic switch scheduler |

EO-1 data contracts and EV advisory are foundations, not a requirement to build
a battery-only optimizer before EV control. EV-1 and EV-2 are the next planned
sequence. Dyness-1 and appliance work follow only after the EV stage is reviewed
and accepted. Work on one bounded approved issue/branch at a time, refresh main
between tasks, and do not automatically start the next item.

EV-1 is source mapping only. The first WattNav configuration creates the
singleton **WattNav EV planning** config entry; subsequent Add device flows are
grouped by vehicles, chargers/Lastvakt, solar production, battery, and household
load. Planner options hold only price-source and simulated-budget settings;
charging goals stay on the dashboard, and the automatic Easee-control option is
shown only after an Easee charger entry exists. PV and household power are
non-negative AC kW; household load must exclude EV charging. Battery SOC is a
percent and optional battery power is kW. An explicitly mapped source timestamp
is retained separately from HA state observation time; absent, malformed,
ambiguous, or incompatible data is unavailable, never zero or presumed fresh.
The mapped resources are visible as read-only WattNav entities but are not yet
inputs to EV allocation. EV-2 is the separately scoped step that will use
validated prices, PV, household load, and Dyness SOC in EV decisions.

## Verification and release

- Use Python 3.14 and the existing unit tests, compilation, JSON validation,
  diff/privacy review, hassfest and Marketplace/HACS CI. Keep mandatory checks.
  Scope-appropriate HA runtime/device validation is independent of CI.
- Use only synthetic, non-identifying fixtures in public Git. Real household
  telemetry, credentials, VINs, account IDs, raw exports, HARs, HA configuration
  and private analyses stay outside the repository. No personal defaults.
- The bounded Easee controller is opt-in and delegates to selected HA actions;
  it adds no protections, current limits, vendor API, or control of other
  equipment/automations. Each roadmap stage must specify its own validated
  inputs, failure behavior, manual override and action feedback. Keep existing
  charger, inverter and installation protection authoritative; do not make
  changes to them as a side effect of WattNav control.
- The bounded Easee start/stop action release is experimental `0.4.0`;
  energy-aware EV control is the next planned product stage, followed by
  separate Dyness and appliance-specific work. Do not change release
  identity for ordinary development commits. Merge, release, install, deploy
  and real-device operation require separate owner approval.
- Track current work and evidence in issues/PRs. No parallel SCRATCHPAD or
  handoff status file is required.

## Open design questions for later approved tasks

Confirm HA entity semantics (AC/DC, EV inclusion, timestamps and freshness),
price horizon source, actual marginal tariffs and effectiveness of existing
EV protection before runtime use. Validate over varied days and real charging
sessions outside public Git. No live savings, physical safeguards or successful
vehicle authentication are established by EO-1 tests.
