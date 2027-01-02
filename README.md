# WattNav

**Intelligent home energy management for Home Assistant.**

> Volkswagen EU Data Act, Peugeot/Stellantis and Easee chargers / Equalizer use
> existing HA entities. Easee control is an experimental, opt-in feature that
> can call only the owner's explicitly configured Home Assistant start/stop
> actions for a selected charger; it is disabled by default. WattNav does not
> configure charger protections, electrical limits, vehicle controls or other
> Home Assistant automations. The WattNav device now includes a
> user-triggered field report for comparing VW fields with WattNav's parser.
> The report omits VIN, account details, timestamps and numeric telemetry.
> Live authentication and Home Assistant installation still require validation.
> WattNav is an independent community project, not affiliated with Volkswagen
> or Home Assistant.

WattNav brings vehicle telemetry, charging coordination, energy prices and
household energy optimization together in one integration. Dashboard planning
controls change WattNav's local simulation settings. When separate Easee
control is enabled and actions are configured, the planner may call those
selected start/stop actions; goals remain simulations and the integration
does not add another electrical protection layer.

## Install

[![Open WattNav in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=lillknurra&repository=WattNav&category=integration)

Requires Home Assistant 2026.11.0 or newer (target test version: 2026.12.2).
Add the repository as a custom integration from Settings → Marketplace or use
the link above. A GitHub connection in Marketplace is required for custom sources.
Under Settings → Devices & services → Marketplace, enable the repository's
Pre-release entity if disabled and turn the switch on. Choose a published
release tag explicitly, not a commit SHA. For this experimental update, select
tag 0.4.2 once it is available in Marketplace. If already installed from
a commit, use the update or version picker to select the intended published tag.
Verify that both installed and latest versions show the selected tag. Keep
prereleases enabled only when testing experimental builds. v0.3.5 adds packaged
WattNav dashboard cards and the theme-aware `wattnav:compass` icon. Create a new
dashboard from Home Assistant's dashboard settings after the integration is
loaded; existing dashboards and icons are left untouched. See the [dashboard
guide](docs/guides/dashboard-ev-planning-sv.md) for refresh behavior, manual assignment,
simulated goals, icon fallback, ownership, permissions and rollback.
Restart Home Assistant, then add WattNav from Settings → Devices & services.

### After updating

If the dashboard still shows old text or behavior after an update, first hard-
reload the Home Assistant page to bypass cached frontend files. On Windows,
try **Ctrl+F5** or **Ctrl+Shift+R** (the exact shortcut depends on the browser).
On macOS in Chrome or Edge, press **⌘+Shift+R**. In Safari, enable **Show
features for web developers** under **Safari → Settings → Advanced** if needed,
then choose **Develop → Empty Caches** and reload with **⌘+R**. A hard reload
refreshes browser frontend files; it does not change Home Assistant
configuration or WattNav data. It is not a substitute for restarting Home
Assistant after an integration update that changes Python/backend code. If HA
has not loaded the updated integration, or logs show a setup error, restart HA
normally and check the logs.

WattNav is not listed in the official Marketplace catalog yet.
For manual installation, copy only `custom_components/wattnav` to
`<config>/custom_components/wattnav`, then restart.

## Configuration

### Volkswagen

1. Choose Volkswagen in the provider selector and sign in to WattNav using the account that is the vehicle's primary user.
   No separate browser sign-in is required by WattNav before attempting login.
   If Volkswagen requests an account action, review it yourself in the official
   portal, then retry in WattNav.
2. Select Volkswagen passenger vehicle.
3. Review the continuous-request step. Open Volkswagen's official [EU Data Act
   portal](https://eu-data-act.vwgroup-datahub.com/) if needed, select All Data,
   continuous delivery and 15 minutes. Do not replace an existing customized
   request without reviewing it: the portal permits only one at a time.
4. Return to WattNav to verify the presence of a request identifier or finish
   setup while waiting for delivery. An identifier alone does not confirm the
   interval, selected clusters, or validity of a request.

**WattNav does not create, renew, delete or accept terms for a request.**
Automatic provisioning is a research goal and requires a verified, permitted
API and explicit user consent. The data portal's internal web API is not a
guaranteed public API; account/vehicle capabilities and availability can vary.

### Peugeot / Stellantis

Install and authenticate the independent [Stellantis Vehicles](https://github.com/andreadegiovine/homeassistant-stellantis-vehicles) integration first. Verify that it reports your Peugeot's traction battery percentage. Add another WattNav entry, select **Peugeot / Stellantis (HA)** and choose the traction battery sensor and optional electric range, charging and cable binary sensors from the same upstream vehicle. No separate WattNav login, wake-up, subscription or control is performed. Each vehicle has a separate coordinator.

WattNav reads HA's existing cached states every minute. It does not claim that a recent HA update proves fresh vehicle data: measurement time remains unknown, and volatile readings older than 45 minutes by HA observation are unavailable. SOC may be displayed as last reported. The upstream integration owns authentication, access costs (if any), and polling behavior; its status semantics and real account access require validation. Select **Configure → Change source entities** to edit the mapping for the same upstream vehicle without removing the WattNav entry. This does not affect Volkswagen.

Direct end-user API access is [available on request](https://developer.groupe-psa.io/webapi/b2c/quickstart/connect/) and requires app registration; cost-free continuous direct access is not verified. No paid intermediary, mobile app credential replay or automatic consent is included.

### Easee chargers and vehicle assignment

1. Set up [Easee](https://github.com/nordicopen/easee_hass) in HA first.
2. Add a WattNav entry → **Easee (HA)**. Name the charger and select its Status
   and Power sensors, optionally Session Energy, Pilot Mode, Online and the master charger's reported Equalizer limit. Select
   matching actual charger readings, not Equalizer, circuit, or lifetime values.
   WattNav verifies upstream platform, device and semantic translation keys.
3. Repeat for each charger. Open Configure on each WattNav charger entry and
   choose Assign vehicle, then select a configured VW/Peugeot, Guest (unknown vehicle), or clear assignment.
   Selecting a known car already assigned elsewhere swaps the assignments
   automatically. Guest assignments are independent for each charger.
4. Check the charger device's assignment (vehicle name in attributes), reported
   status, plug, charging, AC power and optional session energy against Easee.

Assignment persists locally across restart; it is **manual intent, not proof
of physical identity**. Verify/change it every time a vehicle connects.
It does not change vehicle telemetry or calculate physical charging. WattNav
reads HA's cache every 30 seconds. For a local simulation it may use the latest
valid reported status, power, session energy or SOC even when the observation is
old; values retain their original timestamp and are labeled as last reported.
Age does not turn a missing, invalid or never-observed value into a value.
The 10-minute threshold is only for presenting current live evidence used by
physical-action checks: stale values do not prove current connection, charging
or actual power. The charger card still shows the latest valid, source-scoped
connection classification regardless of age; Diagnostics exposes its age and
source reason. HA report time is not the physical measurement time. Status and power remain distinct:
reported charging is not proof of energy flow, and session energy is not a lifetime meter. If a selected entity is
renamed or removed, use Configure → Change source entities to update it. No commands, new
Easee login, load balancing changes or automatic vehicle identification.
Experimental EV planning is available separately (see below).

### Easee Equalizer

Add a separate WattNav entry → **Easee Equalizer (HA)**. Select original
Easee Equalizer Import Power and Export Power; optionally Current, Voltage,
Max Continuous Limit and Online (enable disabled sensors in Easee if needed).
Current and voltage use the source attributes for phases L1/L2/L3 and L–N;
the upstream scalar is a maximum, not a phase measurement. Do not select
template helpers, reactive power, Power Balance, lifetime energy, or switches.
Missing phase attributes remain unavailable. The charger-side Equalizer limit
is a separate optional input on the master charger, not the installation's
available current. No headroom, protection, scheduling or electrical control
is calculated. HA report age is not physical measurement age.

**Configure** allows updating sources for a charger, Peugeot or Equalizer
without deleting the entry. Only the same original device is accepted.
Clear optional fields to hide their sensors; existing entity IDs, manual
assignments and user-disabled entities are retained. The change reloads this
entry only. For old dashboard content after updating, follow the [hard-reload
instructions](#after-updating); restart HA only when the updated integration
backend must be loaded or HA reports a setup error.

### EV charging plan and optional Easee control

Add **EV planning / Laddplanering** as a separate entry. Choose official Nord
Pool or a compatible HA price sensor, area, assumed simulated AC power budget
and 24/48-hour horizon. The local dashboard provides charger assignment,
vehicle profiles, guest needs, target, strategy, deadline, confirmation and
budget controls. Draft edits do not activate goals. Its Economic,
Finish by and ASAP strategies define the local plan. Physical Easee actions are
separate: they remain disabled until enabled in planner options and both direct
actions are configured on each Easee entry. See the [control and limitations in
EV planning and price setup](docs/guides/ev-advisory-sv.md).

See [EV planning and price setup](docs/guides/ev-advisory-sv.md) for accepted sensor
formats, the local plan view, reconfirmation rules and limitations. The
Equalizer reports measured observations separately; no spare headroom or
phase constraints are calculated from it. Existing protection remains in charge.
See the [native EV dashboard guide](docs/guides/dashboard-ev-planning-sv.md) for
local entity mapping, strategy controls and dashboard generation.
Download the planner diagnostic to compare accepted quarter prices, observed
price revision times, coverage and anonymous per-goal simulated allocations.
Review the report before sharing: energy/deadline patterns and custom marginal
prices may reveal charging habits. No real telemetry belongs in public Git.

### Entities and privacy

- Battery SOC, reported charging status, vehicle charge limit, estimated remaining
  charge time (only while charging is reported active), vehicle charging power (kW at the HV battery), charged energy,
  charge type and AC current setting when delivered and validated.
- Optional cable and range sensors appear only after a supported value is
  observed. Capabilities are remembered per vehicle; missing subsequent values
  become unavailable rather than removing the entity. Charge mode, scenario
  and error code are diagnostics. No cable inference from charge state.
- Vehicle charging power and energy are reported by VW, not charger AC meter
  readings or confirmed live values. Charge energy is not a lifetime counter.
- Request status, measurement timestamp and data quality.
- A conservative "Battery data confirmed fresh" signal requires a real
  field timestamp and validated data, at most 45 minutes old. The flag is
  recalculated at polling updates. Multiple unrelated report timestamps leave
  the field time unknown; a single report time is only estimated. Future
  control logic must check timestamps
  at decision time, not rely on this flag alone.
- One shared coordinator per selected vehicle, about 15-minute polling,
  backoff on errors, bounded ZIP download/decoding, no raw export stored.
- No precise location, user IDs, raw dataset, cookies, credentials or VIN
  in shareable diagnostics. The WattNav device's **Create field report** button
  writes a value-free field inventory to `/config/wattnav/field_report.json`.
  HA config entries do store account credentials
  and vehicle identifiers; protect your HA backups.
- No paid third-party service. Availability and charges for a provider's
  existing connectivity services are outside the project.

If login fails, share only the sanitized `Volkswagen login:` warning from HA
Core logs. It includes a stage, HTTP status, redirect and target categories,
callback cookie presence, and a redacted Identity route signature (known host,
fixed-vocabulary path segments and recognized query-key presence; no values).

See [Swedish installation instructions](docs/guides/installation-sv.md) and
[request API investigation](docs/reports/vw-request-probe-sv.md).

## Development

```bash
python3 -m pip install aiohttp
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components tools tests
```

Local tests use synthetic data and mocked API calls. They do not test a real
Volkswagen/Peugeot account or real HA lifecycle. See [development workflow](DEVELOPMENT.md),
[changelog](CHANGELOG.md) and [security reporting](SECURITY.md).

## License and credits

Original WattNav code: [MIT](LICENSE).
The Volkswagen transport and a limited field dictionary derive from
[HA_VAG-EU-Data-Act](https://github.com/TommiG1/HA_VAG-EU-Data-Act) v0.7.0 (MIT).
The upstream copyright and license are preserved in
[`LICENSE.upstream`](custom_components/wattnav/providers/volkswagen/LICENSE.upstream).
WattNav modifies the transport to constrain destinations and download sizes,
suppress sensitive logs, and require the account owner to complete consent
prompts themselves. No affiliation or endorsement is implied.

## Roadmap

See [development plan](docs/plans/energy-optimizer-development-plan.md):
Volkswagen telemetry (0.1.8) → Stellantis/Peugeot (0.1.9) → Easee and vehicle
assignment (0.2.0) → advisory EV scheduling (0.3.0) → bounded opt-in Easee
start/stop (0.4.0) → EV charging decisions informed by configured prices, PV,
household load and Dyness SOC → separately scoped Dyness battery control →
appliance-specific household control. Each later stage requires its own
validated inputs, control scope and approval; see the plan for boundaries.

See the [documentation index](docs/README.md) for guides, plans, reports and
historical release notes.
