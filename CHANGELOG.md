# Changelog

## 0.4.2 - 2027-01-02 (experimental prerelease)

- Issue #96: add read-only WattNav resource inputs for solar production,
  battery state of charge and household load, with explicit units and
  observation timestamps. Resource sensors may be mapped across HA devices or
  without a device assignment, subject to source type and signal-contract
  validation.
- Create the EV-planning singleton during setup with price-source and
  power-budget options, and group Add device source categories for vehicles,
  chargers/Lastvakt, solar, batteries and household loads.
- Planning and goal flows remain in the dashboard. This release adds no new
  physical device control; existing explicitly opted-in Easee actions are
  unchanged.

## 0.4.1 - 2027-01-02 (experimental prerelease)

- Issue #92: keep the latest valid, source-scoped Easee connection status on
  charger cards without expiring it after ten minutes. A newer valid status
  replaces it, while missing, invalid or mismatched sources without a safely
  retained observation remain unknown.
- Preserve original observation timestamps and source reasons in Diagnostics.
  Retained display status is not current feedback and cannot satisfy Easee
  physical-action gates; existing action checks still require current evidence.
- Add synthetic regressions for very old/cold-start observations, explicit
  disconnect/reconnect, source loss and control-evidence separation. No live
  Home Assistant or physical charger validation is claimed.

## 0.4.0 - 2027-01-02 (experimental prerelease)

- Issue #82: add optional plan-following start/stop calls for Easee through
  explicit Home Assistant actions selected per charger. Automatic control is
  disabled by default; actions must be single direct service calls targeting
  one entity on that charger device. Scripts, templates, scenes, automations,
  multi-targets and service data are rejected.
- Require current status, power and configured connection evidence before a
  service call. Missing/unavailable/mismatched/stale evidence fails closed.
  Show command request separately from observed charging/stopped state, report
  service and feedback failures, and never retry automatically.
- Show a generic schedule/automation conflict warning during goal confirmation;
  do not inspect or change Easee protections, schedules or other HA automation.
  Disabling control prevents further calls but does not silently stop a charger.
- Automated checks use synthetic states and mocked HA service calls only. No
  physical charger or live Home Assistant validation is claimed.

## 0.3.32 - 2027-01-02 (experimental prerelease)

- Issue #86: add prominent English and Swedish guidance for hard-reloading
  Home Assistant's frontend after an update, including Windows and Mac
  shortcuts, Safari cache steps, and when a Home Assistant restart is needed.
- Refresh packaged dashboard cache-busting versions and diagnostics metadata.
- No live Home Assistant installation or physical-device validation is claimed.

## 0.3.31 - 2027-01-01 (experimental prerelease)

- Issue #85: add runtime-only Easee connection diagnostics with the current
  source reasons, HA observation times and latest state/connection transition.
  Missing, unavailable, mismatched and stale evidence remains uncertain; no
  permanent telemetry history or physical charger control is added.

## 0.3.30 - 2027-01-01 (experimental prerelease)

- Issue #83: show latest valid Easee and Equalizer/Lastvakt measurements and
  derived charging totals regardless of age, while retaining timestamps and
  source-quality reasons in Diagnostics. Historical connection labels do not
  claim a current physical connection; missing, invalid and conflicting data
  remain unknown. No physical charger control is added.

## 0.3.29 - 2027-01-01 (experimental prerelease)

- Issue #79: offer configured vehicles and Guest/unknown, but not an
  unassigned choice. Existing unassigned assignments remain unchanged until
  the owner selects a vehicle.
- Allow a guest ASAP goal without a guessed energy or duration. Its open-ended
  local simulation uses earliest price-known quarters within the planning
  horizon and reports no invented total need or completion time. Economic and
  finish-by guest goals still require an explicit need estimate.
- Keep goal confirmation gated by verified connection; assignment alone does
  not imply a connected vehicle. Plans remain local simulations with no
  physical charger control.

## 0.3.28 - 2027-01-01 (experimental prerelease)

- Issue #77: show usable charger, vehicle and Lastvakt values without stale,
  observation-time or source-quality annotations on the default dashboard.
  Unknown and unavailable readings remain unknown; observation timestamps and
  quality details remain available in Diagnostics. No source, planning or
  connection semantics change.
- Keep charging plans as WattNav-local simulations; no physical device control
  is included. No live Home Assistant or physical-device validation is claimed.

## 0.3.27 - 2027-01-01 (experimental prerelease)

- Issue #75: use the latest valid charger and vehicle observations in local EV
  simulations regardless of age, and preserve readings through transient source
  loss during the integration runtime. Retain source timestamps and label old
  values as last reported; they do not prove current physical connection or
  charging. Old price-sensor reports remain usable only for valid future
  quarter-hour intervals.
- Old Status, Pilot and Online readings no longer block a local goal or
  simulation; current disconnect evidence still blocks confirmation.
- Replace generic waiting labels with specific Easee status explanations and
  keep connection state separate from charger status.
- Keep charging plans as WattNav-local simulations; no physical device control
  is included. No live Home Assistant or physical-device validation is claimed.

## 0.3.26 - 2027-01-01 (experimental prerelease)

- Restore visible overview metric labels and compact Lastvakt phase bars while
  keeping explanatory context in hover/focus tooltips. Preserve the fixed 25 A
  visual scale and existing sensor quality semantics (#65, #71).
- Keep charging plans as WattNav-local simulations; no physical device control
  is included.

## 0.3.25 - 2026-12-31 (experimental prerelease)

- Keep the finish-by time picker inline in its charger card. The hour cycles
  across midnight and supports keyboard and button interaction; minute choices
  are limited to 00, 15, 30 and 45 (#72). Existing off-grid values are rounded
  only in the picker and are not sent until explicitly applied.
- Keep charging plans as WattNav-local simulations; no physical device control
  is included.

## 0.3.24 - 2026-12-31 (experimental prerelease)

- Replace the visible finish-by time input with an accessible date-free dialog
  using separate hour and minute selectors (#68). The requested local time
  remains within the next 24 hours and charging plans remain simulations.
- Keep charging plans as WattNav-local simulations; no physical device
  control is included.

## 0.3.23 - 2026-12-31 (experimental prerelease)

- Replace the finish-by date/time entry with a date-free time picker. Plans
  accept a local time within the next 24 hours and remain WattNav-local
  simulations.
- Keep charging plans as WattNav-local simulations; no physical device
  control is included.

## 0.3.22 - 2026-12-31 (experimental prerelease)

- Show source observation times for Lastvakt phase-current and power values
  when the mapped sensor provides them, and explain that independently updated
  readings are not a guaranteed synchronized snapshot.
- Keep the phase-bar scale fixed at 25 A; this is a visual scale and does not
  indicate available charging capacity or control electrical equipment.
- Keep charging plans as WattNav-local simulations; no physical device control
  is included.

## 0.3.21 - 2026-12-31 (experimental prerelease)

- Keep guest charge-goal controls available when known-vehicle-only target
  state is absent, and explain when required guest controls are missing or
  out of sync. Finish-by goals require their deadline control; known-vehicle
  readiness behavior is unchanged.
- Keep charging plans local simulations; no physical device control is
  included.

## 0.3.20 - 2026-12-30 (experimental prerelease)

- Clarify guest charging goals: enter remaining energy or time rather than
  assuming battery capacity or SOC, and require a verified connection before
  manual confirmation. A later connection does not confirm the goal.
- Keep all charging plans local simulations; no physical device control is
  included.

## 0.3.19 - 2026-12-30 (experimental prerelease)

- Keep Lastvakt phase bars on a fixed 25 A scale so the visual scale does not
  jump when phase readings change; retain the measured amperage values.
- Keep dashboard planning local and simulated; no physical device control is
  included.

## 0.3.18 - 2026-12-30 (experimental prerelease)

- Always show a read-only guest/unknown vehicle profile and create editable
  profiles only for vehicles with a confirmed known assignment.
- Clarify that phase bars are relative when no current limit is reported, and
  remove redundant assignment and connection reconfirmation notes from charger
  cards while retaining the pending reassignment note.
- Keep dashboard planning local and simulated; no physical device control or
  Home Assistant installation update is included.

## 0.3.17 - 2026-12-30 (experimental prerelease candidate)

- Simplify the dashboard overview and place Lastvakt observations in the same
  full-width information card. Move explanatory copy to focusable/hover help,
  reduce redundant metric labels and enlarge the simulated timeline.
- Group vehicle profiles by current known vehicle assignment, stack profile
  fields vertically, and remove assignment and charger simulation-cap controls
  from the profile view. Keep assignment on the main view and retain the local,
  simulation-only behavior of all planning controls.

## 0.3.16 - 2026-12-30 (experimental prerelease)

- Prefer current Easee connection evidence over a retained plan connection when
  displaying whether a vehicle is plugged in. This lets a newly connected car
  appear without waiting for a later plan confirmation, while preserving the
  plan fallback only when live connection evidence is unknown.
- Keep observations read-only; charging plans and physical charger control are
  unchanged.

## 0.3.15 - 2026-12-30 (experimental prerelease)

- Keep an aged Easee status distinct from a current status, while retaining its
  last valid value for display when the shared connection assessment remains
  connected and the configured Online source is current. Show missing status as
  unknown; keep explicit faults, offline and source loss as errors.
  Do not present stale values as current while connection is unknown. A missing
  or invalid selected status source, including a missing HA state, is source
  loss; an existing source that reports `unknown` is not.
- Keep actual charging power freshness and all planning/assignment decisions
  unchanged. Refresh the card on each new status report without reconfirmation.

## 0.3.14 - 2026-12-30 (experimental prerelease)

- Share one conservative backend connection assessment between the dashboard
  and the existing charger-connected binary sensor. Republish it after plan or
  assignment changes and detach/rebind the planner listener on unload/reload.
- Keep raw Easee observations as planning inputs and actual charging power as
  a separate observation. Add regression coverage for lifecycle and uncertain
  connection evidence; no physical control is introduced.

## 0.3.13 - 2026-12-30 (experimental prerelease)

- Exclude the full simulated charging timeline from Home Assistant Recorder
  so a 48-hour plan's 192 quarters do not crowd out its recorded summary.
- Keep the full timeline in the live plan entity for the dashboard's chart
  and quarter table. Plan status, goals and summaries remain available to Recorder.

## 0.3.12 - 2026-12-29 (experimental prerelease)

- Show a matching plan's valid Easee connection as connected even when
  actual charging power is unknown or no charging quarters are allocated.
- Keep the previous plan's connection assessment out of the card while a
  vehicle reassignment is pending. A reported unplug takes effect immediately.
- Update the dashboard resource version so browsers load the corrected cards.

## 0.3.11 - 2026-12-29 (experimental prerelease)

- Keep an already confirmed simulated plan active while a configured Easee
  pilot and compatible charger status remain unchanged. Actual power retains
  its freshness rules.
- Pause planning when its connection evidence is missing or conflicting, with
  or without a configured Online source. Republishing old values does not
  resume the plan. An observed unplug still requires a new confirmation.
- Preserve the existing connection and freshness rules for chargers without
  a configured pilot.

## 0.3.10 - 2026-12-29 (experimental prerelease)

- Pause the simulated charge plan when Easee connection observations become
  stale. Resume the same confirmed goal when current observations again
  confirm the connection.
- Require a new confirmation after an observed unplug, even if the charger
  reconnects before the next plan calculation.
- Show the pause reason in the WattNav dashboard.

## 0.3.9 - 2026-12-29 (experimental prerelease)

- Use the latest valid reported state of charge for Volkswagen and Peugeot
  in simulated charge plans, including readings without a measurement time.
- Recalculate the same valid goal when a new reading arrives. Preserve
  manual SOC as a time-limited fallback and show the current plan's SOC basis.
- Resume a telemetry-backed goal after a temporary SOC gap if its
  confirmation, assignment and charger connection are still valid.

## 0.3.8 - 2026-12-29 (experimental prerelease)

- Generate planner and diagnostics cards with a width that fills the entire
  Home Assistant section, including on desktop when a section spans three
  view columns.
- Keep existing saved dashboards intact. To use the generated layout, create
  a separate dashboard or set the two existing cards to full width.

## 0.3.7 - 2026-12-29 (experimental prerelease)

- Keep vehicle data visible after a dashboard reload when the charging strategy
  does not use a deadline. Finish-by charging still requires a deadline entity
  with matching assignment metadata.
- Update the dashboard resource version so the browser requests the corrected
  cards after the update.

## 0.3.6 - 2026-12-28 (experimental prerelease candidate)

- Add immediate vehicle-assignment transition feedback and suppress assigned
  vehicle data until entity assignment identity and generation match the
  authoritative selector. Keep box observations visible and preserve
  assignment-generation checks for controls and profiles.
- Replace fine-grained dashboard target editing with an accessible 60/70/80/90/
  100% selector. Existing nonstandard targets remain visible and unchanged until
  the owner deliberately selects another value; keyboard navigation snaps to
  valid choices and confirmation stays explicit.
- Return stable, non-sensitive local validation reasons for rejected goal
  confirmations and translate supported reasons in Swedish and English. Unknown
  service failures retain a generic message; authorization checks are unchanged.
- Allocate the planner and diagnostics across the generated Sections view and
  deduplicate Lastvakt diagnostics with the Lastvakt group taking precedence.
- Group diagnostics by planning/prices, Lastvakt, charging boxes and assigned
  vehicles; localize common technical states and keep detailed raw information
  available without duplicating quarter-plan data.
- Scale phase-current bars only against a valid reported current limit and label
  it as a reference, never as available charging capacity.
- Preserve compass icon geometry and assets. All charging plans remain local
  simulation; no physical charger or vehicle commands were added.
- Expand assignment-race, transition, target-compatibility and frontend
  regression coverage. Keep the 20-screenshot CI artifact contract and use a
  separate v0.3.6 visual baseline directory.
- Retire timed-out frontend request records by request identity so later
  explicit actions can proceed and late replies cannot replace newer feedback.
  Profile edits remain hidden through local or external assignment transitions.
- Synchronize target dropdown, marker and accessible value immediately from the
  local draft. Display SOC quality only from the same assignment-verified SOC
  entity state, and preserve stable validation reasons through service dispatch.
- Real Home Assistant installation, field telemetry and physical device checks
  are not part of this candidate and remain unverified.

## 0.3.5 - 2026-12-28 (experimental prerelease candidate)

- Replace the dashboard's independent standard-card fragments with packaged,
  responsive WattNav overview, charger, planning, vehicle-profile, load-monitor
  and diagnostics cards. Keep the existing Community Dashboard Strategy,
  authenticated registry mapping, CLI generator and local-only entities.
- Show actual charger status separately from the simulated plan, including
  manual assignment disclosure, reported SOC quality, target marker, available
  session energy, and confirmed-goal edit/removal controls. No physical commands.
- Add a local-time quarter-price/vehicle-plan graph with negative prices and
  missing-price gaps; keep exact quarter start/end values in a secondary table.
- Add the documented `wattnav:compass` custom icon set with `mdi:compass`
  fallback and add only the specified center dot to the packaged brand icon.
- Correct network-import presentation to read the same direct Equalizer context
  already used by the planner; preserve unknown/stale data as unavailable.
- Keep card DOM stable for unrelated HA state updates, preserve in-progress
  edits and details, bind car-specific drafts to assignment identity/generation,
  and show per-goal complete/partial/unavailable outcomes without calling a
  partial plan's last slot a full-goal finish.
- Correct the compass path winding so its bolt is negative space; preserve the
  reviewed brand PNG. Improve graph axes/local-time labels and add deterministic
  browser screenshot comparison for the three-charger synthetic fixture.
- Bind dashboard draft, confirmation, removal and profile writes to the
  assignment ID/generation at action start, checked again when the WattNav-only
  backend service handles the request. Reject delayed writes after reassignment
  and preserve Home Assistant per-entity control permission checks.
- Prevent delayed successful goal confirmation/removal cleanup from clearing a
  newer vehicle draft or newer session input.
- Distinguish reliable measured SOC from manual estimates and stale readings;
  compare confirmed deadlines as instants only for deadline-based strategies.
- Re-measure the planning graph after layout changes and keep its vehicle lanes,
  labels and price axis compact across viewport sizes; close compass marker/body
  seams without changing the approved brand PNG.
- Version the packaged frontend resource as 0.3.5 and document upgrade,
  dashboard creation, goal editing/removal, and rollback behavior.
- Browser, isolated Home Assistant and field verification are reported
  separately; this candidate makes no installation or release claim.

## 0.3.4 - 2026-12-27 (experimental prerelease)

- Package a Home Assistant Custom Dashboard Strategy and shared dependency-free
  Python generator; retain the existing CLI as a compatibility wrapper.
- Register one packaged frontend resource across WattNav config entries and
  remove the registration only after the final entry unloads. Use HA's
  per-user `POLICY_READ` check and stable entity-registry unique IDs for dynamic
  charger, planner and Equalizer mapping; keep partially mapped chargers and
  omit only inaccessible or unavailable controls.
- Generate compact responsive native-card views for energy, charger assignment,
  SOC quality, simulated summary, quarter prices, profiles and diagnostics.
  Show compact tile overview and up to three charger sections per row; separate
  source checks from measured/HA-observed timestamps in diagnostics. Preserve
  the existing local-only controls and never imply hardware control.
- Create dashboards through HA's documented Community dashboard strategy flow.
  Keep the v0.3.3/manual dashboards untouched; HA-owned dashboards remain after
  WattNav unload or uninstall and can be manually taken over in HA.
- Require HA 2026.11.0+ for the documented strategy and section dashboard APIs.
  Offline synthetic/mocked regressions do not establish HA runtime or visual
  verification; isolated Home Assistant rendering remains a separate check.

## 0.3.3 - 2026-12-27 (experimental)

- Add local dashboard controls for assignment, vehicle profiles, guest needs,
  goal strategy, confirmation/removal, charger simulation caps, budget and
  24/48-hour horizon. Controls change WattNav's internal simulation only.
- Move known-car charger assignments through one atomic local store, including
  simultaneous swaps and generation-based invalidation of old goals/drafts.
  Existing v0.3.2 assignments are read as migration fallback.
- Add deterministic ASAP strategy after mandatory energy and before economic
  goals, preserving existing required/economic flow behavior; add exact oracle
  and mixed-strategy regression cases.
- Add current assigned-vehicle SOC quality/time attributes, complete-data
  aggregate actual EV power and a time-aligned quarter-price/energy matrix.
- Add bilingual native HA controls and a generic local Lovelace renderer using
  only built-in cards. UI/entity matching and live runtime remain pending WN-03.
- Fix registered-vehicle assignment dropdown labels, including duplicate or
  reserved names, and refresh both selector entities after an atomic swap.
- Persist validated known-vehicle preferences on successful goal confirmation;
  keep session confirmation, manual SOC and guest needs out of vehicle profiles.
- Put the compact overview and charger cards before the plan summary; move the
  detailed quarter table to its own dashboard view and map plan aliases by charger.
- Ignore confirmed goals from earlier assignment generations when rebuilding a
  draft, while retaining generation-less legacy goals for compatibility.
- Add a stable local `charger_id` to plan summaries while retaining the display
  name; keep local config-entry IDs out of the shareable redacted diagnostic.
- Do not add hardware control, external dashboard dependencies, migration of
  private HA files, release tag or release publication.

## 0.3.2 - 2026-12-27 (experimental)

- Fix the missing EV advisory options menu handler exposed in real HA 2026.12.3.
  Preserve existing configuration, goals, profiles, assignments and entity IDs.
- Retain English/Swedish translations and add readable selector fallback labels
  and field explanations; validate exact flow-step dispatch and translation
  coverage offline. Actual frontend rendering still requires owner verification.
- Report accepted quarter prices, coverage, signed spot statistics and actual
  contributing revision observation times even before goals are configured.
  Export bounded anonymous per-goal energy, cost, deficit and relative slot
  allocations; no vehicle/charger names, source identifiers, actual SOC,
  confirmation timestamps or Equalizer measurements. Review before sharing.
- No changes to the optimization objectives or hardware control. Field-test
  actual prices and goal configuration after approved release.

## 0.3.1 - 2026-12-27 (experimental)

- Discover the official Nord Pool HA integration for the chosen area; use its
  read-only price action, validate quarter-hour timestamps and convert SEK/MWh
  to SEK/kWh. Independent today/tomorrow cache and bounded retries. No helpers.
- Preserve existing planner entries and previous price formats. Use native
  numeric and datetime selectors, translated options, and saved priority and
  local departure-clock suggestions for known vehicles.
- Extend the confirmed observed connection only while genuinely fresh measured
  SOC supports planning (maximum 48 h); manual estimates still expire after 45
  minutes. Invalidations remain latched; no automatic identity inference.
- Display price coverage before goals are configured and per-vehicle schedule
  summaries. No physical control or phase-safe headroom calculation. Actual
  HA installation, translated rendering and source behavior remain unverified.

## 0.3.0 - 2026-12-27 (experimental)

- Add independent read-only EV planning with known vehicle profiles, explicit
  owner-confirmed goals, guest energy/duration, required departure priority,
  and a configurable simulated aggregate AC charging budget.
- Read explicit quarter-hour price attributes from an existing HA sensor;
  use a single price basis and never schedule missing or elapsed quarters.
- Deterministic multi-vehicle allocation, per-goal unmet energy, local plan
  sensor attributes, energy and estimated cost; no electrical control.
- Reject conflicting/changed assignments, expired confirmations, missing
  observations and targets above reported vehicle limits. Manual SOC is an
  estimate; no automatic deduction of delivered energy from manual goals.
- Document onboarding, price format, limitations and rollback. Live HA
  setup, source compatibility and actual charging remain unverified.

## 0.2.1 - 2026-12-26 (experimental)

- Add read-only Equalizer entry with import/export power, optional explicit phase
  current and phase-neutral voltage, reported max continuous current and online.
- Add optional master-charger Equalizer limit, explicitly not spare capacity.
- Edit existing HA source mappings and remove optional inputs without deleting
  entries; preserve source device identity, entity registry identity and vehicle
  assignment. Reload only the changed entry.
- Translate Equalizer setup, reconfiguration and assignment dialogs in English
  and Swedish; test key coverage. Document browser cache refresh after upgrades.
- Live HA installation/labels and Equalizer behavior remain to be verified. No
  scheduling or control.

## 0.2.0 - 2026-12-26 (experimental)

- Add independent read-only Easee charger entries using existing HA status, AC power,
  optional session energy, pilot mode and online sources. No vendor login or control.
- Support multiple chargers; manually assign configured cars, guest/unknown or
  unassigned per charger; reject duplicate known-car assignments, preserve intent
  across restart without claiming physical identity.
- Validate upstream semantic keys, devices, units and HA observation age;
  report uncertainty, offline and conflicting inputs without fabricating zero.
- Add translated charger entities, local configuration and redacted diagnostics.
  Existing VW and Peugeot entities and configuration remain unchanged.
- Live Easee onboarding and physical checks require owner validation; charging
  schedules, Equalizer and household control remain out of scope.

## 0.1.9 - 2026-12-26 (experimental)

- Add independent Peugeot/Stellantis onboarding through existing Stellantis
  Vehicles HA entities (SOC, optional range, plug and charging). No direct
  Stellantis credentials, requests or vehicle commands.
- Validate source provenance and units; keep HA observation time separate
  from vehicle measurement time. Hide stale volatile observations.
- Suppress VW remaining charge time unless reported charging is active and
  available; label reported charge type and error code.
- Investigate VW capture time grouping: the continuous dictionary and flat
  export do not establish per-signal association. Keep unknown timestamp.
- Translate entity names and bounded statuses in Swedish and English;
  preserve existing VW IDs. Live HA and Peugeot validation still outstanding.

## 0.1.8 - 2026-12-26 (experimental)

- Interpret Volkswagen charging error as not actively charging, without
  inferring cable connection. Missing or unknown charge states clear the
  previous active state.
- Map validated continuous-data UUIDs for charge limit, remaining charge
  duration, HV battery charging power (kW), charged energy (kWh), charge
  type, AC current setting, charge mode, scenario and error code.
- Discover telemetry entities per vehicle on first decodable observation;
  remember supported signal names across reloads, retain unique IDs, disable
  unsupported legacy placeholders and respect user-disabled entries.
- Distinguish exact field time, a single estimated report time and unknown
  time when independent reports disagree. Missing SOC is last known, not
  confirmed fresh; volatile data is unavailable on missing/old deliveries.
- Extend redacted field reports and regression coverage. Live HA upgrade,
  VW power semantics and device lifecycle still require validation. Read-only.

## 0.1.7 - 2026-12-26 (experimental)

- Add a WattNav device diagnostic button that writes a dedicated Volkswagen
  field report to the Home Assistant configuration directory on user request.
- Include validated field IDs, allowlisted field paths, JSON value types, and
  bounded charging, plug and range-unit tokens for mapping review. Exclude VIN,
  account data, timestamps, numeric telemetry values, arbitrary field names,
  URLs, filenames, credentials and raw dataset content.
- Add regression tests for field normalization, report privacy and file writing.
- The report button and file retrieval have not yet been validated in a live
  Home Assistant instance. The integration remains read-only.

## 0.1.6 - 2026-12-26 (experimental)

- Recognize only the exact classic Identity OAuth callback `/success` continuation
  (with optional trailing slash) from the validated consent landing. Continue with
  a passive GET; success still requires the portal callback session cookie.
- Add synthetic regression coverage for the reported redirect shape, missing
  session cookie, and near-miss paths/hosts. No credential POST replay or
  automated consent action.
- Adopt Project-Template 2.2 lightweight orchestrator and proportional agent
  routing configuration and instructions.
- Live Volkswagen authentication and Home Assistant lifecycle validation remain
  pending; this release does not establish that the real account flow succeeds.

## 0.1.5 - 2026-12-26 (experimental)

- Diagnose the reported consent landing 302 to an unrecognized Identity route:
  report the known Identity host, a fixed-vocabulary route shape and recognized
  query-key presence. Redact unknown segments and names; never log values, URLs,
  credentials, cookies or page contents. Unknown destinations remain blocked.
- Recognize the exact classic Identity OAuth callback with one optional trailing
  slash (no fragment or path parameters), retaining callback-cookie and owner-consent checks.
  Add synthetic regression tests for the reported failure, narrow callback
  compatibility, blocked variants and diagnostic privacy.
- No automatic consent or terms actions, no data-request writes and no vehicle
  or electrical control. Live authentication and HA validation remain pending;
  the real redirect destination has not yet been identified.

## 0.1.4 - 2026-12-26 (experimental)

- Permit method-preserving HTTP 307/308 redirects only from the validated
  passive classic consent GET to a known OAuth continuation; never replay a
  credential POST. Align the portal callback check with the existing trailing-slash handling.
- Distinguish the consent landing, identity callback, portal login and portal
  callback in failure diagnostics; include HTTP status, fixed redirect/target
  categories and whether the callback session cookie was missing (no values).
- Add synthetic regression tests for safe/blocked redirects, failures after
  consent, missing session cookies and privacy. No automatic consent or terms
  actions, no data-request writes and no vehicle or electrical control.
- Adopt Project-Template 2.1: one PR per planned release, including changes,
  tests, documentation and synchronized version metadata; owner approval and CI remain required.
- Actual Volkswagen authentication and HA lifecycle validation remain pending;
  the precise cause of the reported v0.1.3 failure has not been established.

## 0.1.3 - 2026-12-26 (experimental)

- Allow a read-only GET of the exact classic Volkswagen consent landing and
  continue only on a server-issued redirect to a known OAuth continuation.
- Keep owner-operated consent, callback session validation and destination
  restrictions. No automated acceptance of terms or consent.
- Add fixed authentication stage/outcome diagnostics without credentials,
  identity URLs, identifiers, session tokens or page contents.
- Add synthetic regression tests for existing consent, blocked redirects,
  HTTP failures and diagnostic privacy.
- Clarify how to select the tagged prerelease in Marketplace.
  Live Volkswagen authentication and Home Assistant validation remain pending.
  No changes to data requests, energy optimization or control.

## 0.1.2 - 2026-12-26 (experimental)

- Recognize Volkswagen account consent and terms prompts without automatically
  submitting or skipping them. Continue to try direct sign-in first.
- Distinguish explicit credential rejection, unexpected authentication flows
  and temporary service errors; avoid exposing identity URLs or page content.
- Improve Swedish and English onboarding and reauthentication feedback.
- Add an offline energy data model and validation foundation (EO-1), including
  explicit source timestamps, data quality and price interval validation.
  No optimizer execution, energy control or additional integration setup.
- Add synthetic authentication regression tests. Live Volkswagen account and
  Home Assistant lifecycle validation remain outstanding.

## 0.1.1 - 2026-12-25 (experimental)

- Bootstrap correction: sort manifest keys for hassfest and add repository topics.
- No changes to telemetry, authentication, polling or control behavior.

## 0.1.0 - 2026-12-25 (experimental)

- Standalone WattNav integration for Volkswagen passenger vehicles.
- Guided account, vehicle and continuous-request onboarding.
- Read-only SOC, plug, charging and range sensors with source timestamps,
  diagnostics, shared coordinator, bounded downloads and backoff.
- Swedish/English configuration screens; synthetic tests and privacy-minimising
  local request-probe tooling.
- MIT licensing, public repository and Marketplace-compatible installation files.
- The portal request still requires owner action. No automated request writes,
  no control commands, no live Volkswagen or HA runtime validation yet.
