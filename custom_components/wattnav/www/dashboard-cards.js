/* Packaged WattNav-only Lovelace cards. All displayed values come from HA state. */
const PHASE_DISPLAY_SCALE_A = 25;
const TEXT = {
  sv: {
    status: "Status", connected: "Anslutning", power: "Faktisk laddeffekt",
    automaticControl: "Automatisk laddstyrning", requestSent: "Laddkommando skickat",
    startObserved: "Laddning observerad", stopObserved: "Stopp observerat",
    controlDisabled: "Styrning avstängd", controlNotConfigured: "Åtgärder saknas",
    waitingForPlan: "Väntar på planerat intervall", feedbackUnknown: "Återkoppling okänd",
    feedbackUnconfirmed: "Laddkommandot ej bekräftat", commandFailed: "Laddkommando misslyckades",
    feedbackMismatch: "Återkopplingen stämmer inte", chargerDisconnected: "Laddboxen är frånkopplad",
    actionInvalid: "Laddåtgärden är ogiltig", targetUnavailable: "Laddboxen är inte tillgänglig",
    actionMissing: "Start- eller stoppåtgärd saknas",
    conflictWarning: "Easee-scheman och andra HA-automationer kan motverka planen. WattNav upptäcker inte alla sådana regler och ändrar dem inte.",
    wantedCharging: "Planen begär laddning", wantedIdle: "Planen begär paus",
    powerExplanation: "Värdet är en observation från den valda effektentiteten, inte ett laddmål.",
    sessionExplanation: "Rapporterad sessionsenergi från laddboxen, inte planerad energi.",
    explanation: "Förklaring", phaseScaleValue: "Skala 25 A",
    statusUnknown: "Status okänd",
    current: "Rapporterad laddström", session: "Sessionsenergi", battery: "Batteri",
    target: "Mål", strategy: "Strategi", deadline: "Klar senast", confirm: "Bekräfta laddmål",
    chooseTime: "Välj tid", openTimePicker: "Öppna tidsväljaren", hour: "Timme", minute: "Minut",
    useTime: "Använd tid", cancelTime: "Avbryt", timePickerTitle: "Välj sluttid",
    edit: "Ändra mål", remove: "Ta bort mål", cancel: "Stäng", confirmed: "Laddmål bekräftat",
    sim: "Simulerad plan", noPlan: "Ingen genomförbar plan", noGoal: "Inget bekräftat laddmål",
    planStatus: "Planstatus", planned: "Planerad AC-energi", cost: "Beräknad kostnad",
    finish: "Beräknad färdigtid", quality: "Datakvalitet", fresh: "Aktuell",
    estimate: "Manuellt uppskattad", unknown: "Okänd", stale: "Inaktuell",
    ambiguous: "Tvetydig", invalid: "Ogiltig mättid", none: "Ej tilldelad",
    vehicle: "Välj fordon", guest: "Gästbil / okänd", guestProfileNote: "Ingen batterinivå eller kapacitet antas för gästbilen.", import: "Nätimport",
    evPower: "Faktisk total laddeffekt", coverage: "Pristäckning", cap: "Simulerad effektgräns",
    horizon: "Planeringshorisont", error: "Fel / otillgänglig", unplugged: "Urkopplad",
    priceCoverage: "Tillgängliga kvartpriser",
    plugged: "Inkopplad", lastKnownConnected: "Senast inkopplad", lastKnownUnplugged: "Senast urkopplad", auth: "Väntar på behörighet", scheduled: "Väntar på schemalagd laddning",
    waitingStart: "Väntar på laddstart", waitingLoadBalancing: "Väntar på lastbalansering",
    waitingSmartStart: "Väntar på smartstart", paused: "Pausad", charging: "Aktiv laddning",
    authenticating: "Väntar på autentisering", deauthorizing: "Avslutar behörighet",
    starting: "Startar laddning", stopping: "Avslutar laddning", searching: "Söker huvudenhet",
    waiting: "Väntar", ready: "Ansluten, ej laddning",
    achievedTrusted: "Målet uppnått",
    noFurtherNeed: "Inget ytterligare beräknat laddbehov", noNeedManual: "Inget ytterligare beräknat laddbehov",
    achievedUnverified: "Målet verkar uppnått – ej verifierat", guestSatisfied: "Gästbilens energimål uppnått i simuleringen",
    previousSatisfiedUnverified: "Ingen ytterligare beräknad laddning behövs – ej verifierat",
    assignmentNeedsConfirm: "Biltilldelningen har ändrats. Laddmålet behöver bekräftas på nytt.",
    assignmentPending: "Byter fordon … fordonsdata visas när tilldelningen har bekräftats.",
    goalErrorMissingAssignment: "Kontrollera fordonstilldelningen och bekräfta igen.", goalErrorAssignmentChanged: "Biltilldelningen ändrades. Bekräfta igen.", goalErrorNotConnected: "Anslut bilen innan du bekräftar laddmålet.", goalErrorConnectionUnknown: "Bilens anslutning kunde inte verifieras.", goalErrorSourceUnavailable: "Nödvändiga fordons- eller ladddata saknas.", goalErrorCapacity: "Ange användbar batterikapacitet i fordonsprofilen.", goalErrorSoc: "Ange eller verifiera bilens laddnivå.", goalErrorDeadline: "Välj en giltig sluttid inom de närmaste 24 timmarna. Tvetydiga eller ogiltiga tider vid sommartidsbyte godtas inte.", goalErrorInvalid: "Kontrollera laddmålets värden.", goalErrorPermission: "Behörighet för åtgärden saknas.", goalErrorService: "Den lokala WattNav-åtgärden kunde inte genomföras.",
    targetChoices: "Laddmål i procent", legacyTarget: "befintligt mål",
    groupPlanning: "Planering och elpriser", groupLoad: "Lastvakt", groupBoxes: "Laddboxar", groupVehicles: "Tilldelade fordon och SOC",
    technicalDetails: "Tekniska detaljer",
    phaseScale: "Staplarna visar fasström på fast 25 A-skala; detta är inte tillgänglig laddkapacitet.",
    planOnly: "Planvärden är simulerade; faktisk laddning visas separat.",
    planMissing: "Planering saknas", pricesMissing: "Användbara elpriser saknas",
    socMissing: "SOC saknas eller är otillgänglig", capacityMissing: "Batterikapacitet saknas",
    spaceMissing: "Otillräckligt planeringsutrymme", goalUnavailable: "Underlaget räcker inte för en plan",
    editing: "Ändringar är ännu inte bekräftade", saveProfile: "Spara fordonsprofil",
    capacity: "Användbar batterikapacitet", maxPower: "Antagen maximal AC-laddeffekt",
    efficiency: "AC-laddverkningsgrad", manualSoc: "Manuellt bekräftad SOC",
    chargerLimit: "Laddboxens simuleringsgräns", capWarning: "100 kW är en simuleringsgräns, inte en uppgift om fysisk kapacitet.",
    load: "Lastvakt", phases: "Fasströmmar", reportedLimit: "Rapporterad max kontinuerlig ström",
    export: "Export", importPower: "Import", timeline: "Simulerad laddplan och kvartpriser",
    basisSpot: "Spotpris", basisBuy: "Marginalt inköpspris", price: "Pris (öre/kWh)",
    unavailable: "Lucka · pris ej tillgängligt", quarter: "Kvart", energy: "Planerad energi",
    chartLegend: "Teckenförklaring", chartPrice: "Stapelhöjd = pris per 15 min (öre/kWh)", chartPlanned: "Fordonsrader = simulerade laddkvartar", chartGap: "Streck = pris saknas",
    chartDescription: "Grafen visar en simulering, inte faktisk laddeffekt, Lastvaktens lediga kapacitet eller laddkommandon. Tidszon:",
    details: "Kvartstabell", source: "Källa", measured: "Källans mättid", observed: "HA-observation",
    checked: "Senaste källkontroll", priceRange: "Prisintervall", diagnostics: "Diagnostik",
    sourceEntities: "Konfigurerade HA-källor", sourceReasons: "Källorsaker", sourceObservationTimes: "Källornas HA-observationer",
    lastTransition: "Senaste övergång", fromState: "Från", toState: "Till",
    transitionTime: "Övergångstid", previousStatus: "Föregående laddboxstatus",
    currentStatus: "Aktuell laddboxstatus", diagnosisReason: "Bedömningsorsak",
    lastKnownConnection: "Senast kända anslutning", lastKnownConnectionObservationTimes: "Observationstid för senast kända anslutning",
    retention: "Lagring",
    runtimeOnly: "Endast under aktuell HA-körning",
    reasonSourceMissing: "Den konfigurerade HA-källan saknas.",
    reasonObserved: "Källan har en aktuell HA-observation.",
    reasonSourceUnavailable: "HA-källan rapporterar okänt eller otillgängligt tillstånd.",
    reasonSourceMismatch: "Källan matchar inte den konfigurerade Easee-laddboxen.",
    reasonInvalidTimestamp: "Källans observationstid är ogiltig.",
    reasonInvalidValue: "Källvärdet eller dess enhet kan inte användas.",
    reasonStale: "Senaste observationen är äldre än aktuellgränsen.",
    reasonExplicitDisconnect: "En aktuell källa rapporterar frånkoppling.",
    reasonChargerOffline: "Laddboxen rapporterar offline; fysisk anslutning är okänd.",
    reasonConnectionConfirmed: "Aktuella status- och anslutningsdata bekräftar anslutning.",
    reasonChargerWaiting: "Bilen är ansluten; laddboxstatusen anger vänteläge.",
    reasonInsufficientEvidence: "Tillgängliga aktuella källor räcker inte för att bekräfta anslutning.",
    reasonSnapshotMissing: "Ingen Easee-observation har ännu lästs.",
    reasonSourceChanged: "Den konfigurerade källan ändrades.",
    reasonUnknown: "Orsaken kan inte fastställas från aktuella källor.",
    manualAssignment: "Tilldelningen är manuell – inte fysisk identifiering av bilen.",
    connectionMissing: "Fysisk anslutning är inte bekräftad", connectionNeedsConfirm: "Anslutningen behöver bekräftas igen",
    connectionPaused: "Laddmålet finns kvar och väntar på aktuella Easee-värden",
    assignmentChanged: "Biltilldelningen har ändrats", confirmationExpired: "Laddmålets bekräftelse har löpt ut",
    departurePassed: "Färdtiden har passerat", chargeLimit: "Målet överskrider rapporterad fordonsgräns",
    inputsInvalid: "Planeringsunderlaget är ogiltigt",
    guestAssignmentUpdating: "WattNav väntar på aktuell gästtilldelning. Vänta tills synkroniseringen är klar och kontrollera sedan laddboxkortet igen.",
    guestControlsMissing: "Gästbilens laddkontroller saknas eller är inte tillgängliga. Kontrollera att WattNav-entiteterna är aktiverade och ladda om dashboarden.",
    guestControlsStale: "Gästbilens laddkontroller matchar inte den aktuella tilldelningen ännu. Vänta på synkronisering eller ladda om dashboarden.",
    energyMode: "Återstående energi", durationMode: "Återstående tid", guestNeed: "Gästbilens behov",
    guestNeedHelp: "Ange återstående energi eller tid vid maxeffekten. Ingen batterikapacitet eller SOC antas.",
    guestAsapHelp: "ASAP simulerar tidigast möjliga laddkvartar inom planeringshorisonten. Behov och batteridata är okända; planen anger därför ingen färdigtid.",
    openEndedPlan: "ASAP · behov okänt",
    goalErrorMissingGuestNeed: "Ange gästbilens återstående energi eller tid för den valda strategin.",
    amount: "Återstående behov", maxPowerLabel: "Maxeffekt",
    invalidValue: "Värdet är tomt eller utanför entitetens tillåtna intervall.", actionFailed: "Home Assistant kunde inte bekräfta WattNav-åtgärden.",
    partialPlan: "Delvis planerat", remaining: "Återstår oplanerat", lastPlanned: "Sista planerade laddperiod",
    noAllocation: "Ingen laddperiod kunde planeras", noNeed: "Målet kräver ingen ytterligare energi",
    noNeedReported: "Inget ytterligare beräknat laddbehov",
    priceBasis: "Spotpris exklusive moms", siteLimit: "Gemensam simulerad gräns",
    completedPlan: "Komplett simulerad plan", timeZone: "Europe/Stockholm",
  },
  en: {
    status: "Status", connected: "Connection", power: "Actual charging power",
    automaticControl: "Automatic charging control", requestSent: "Charging command sent",
    startObserved: "Charging observed", stopObserved: "Stopped observed",
    controlDisabled: "Control disabled", controlNotConfigured: "Actions missing",
    waitingForPlan: "Waiting for a planned interval", feedbackUnknown: "Feedback unknown",
    feedbackUnconfirmed: "Charging command unconfirmed", commandFailed: "Charging command failed",
    feedbackMismatch: "Feedback does not match", chargerDisconnected: "Charger disconnected",
    actionInvalid: "Charging action is invalid", targetUnavailable: "Charger is unavailable",
    actionMissing: "Start or stop action is missing",
    conflictWarning: "Easee schedules and other HA automations may counteract the plan. WattNav cannot detect every such rule and does not change them.",
    wantedCharging: "Plan requests charging", wantedIdle: "Plan requests pause",
    powerExplanation: "This is an observation from the selected power entity, not a charging target.",
    sessionExplanation: "Session energy reported by the charger, not planned energy.",
    explanation: "Explanation", phaseScaleValue: "25 A scale",
    statusUnknown: "Status unknown",
    current: "Reported charging current", session: "Session energy", battery: "Battery",
    target: "Target", strategy: "Strategy", deadline: "Ready by", confirm: "Confirm charge goal",
    chooseTime: "Choose a time", openTimePicker: "Open time picker", hour: "Hour", minute: "Minute",
    useTime: "Use time", cancelTime: "Cancel", timePickerTitle: "Choose finish time",
    edit: "Edit goal", remove: "Remove goal", cancel: "Close", confirmed: "Charge goal confirmed",
    sim: "Simulated plan", noPlan: "No feasible plan", noGoal: "No confirmed charge goal",
    planStatus: "Plan status", planned: "Planned AC energy", cost: "Estimated cost",
    finish: "Estimated finish", quality: "Data quality", fresh: "Current",
    estimate: "Manual estimate", unknown: "Unknown", stale: "Stale",
    ambiguous: "Ambiguous", invalid: "Invalid measurement time", none: "Unassigned",
    vehicle: "Choose vehicle", guest: "Guest / unknown", guestProfileNote: "No battery level or capacity is assumed for the guest vehicle.", import: "Grid import",
    evPower: "Actual total charging power", coverage: "Price coverage", cap: "Simulated power limit",
    horizon: "Planning horizon", error: "Error / unavailable", unplugged: "Unplugged",
    priceCoverage: "Available quarter prices",
    plugged: "Connected", lastKnownConnected: "Last seen connected", lastKnownUnplugged: "Last seen unplugged", auth: "Waiting for authorization", scheduled: "Waiting for scheduled charging",
    waitingStart: "Waiting to start charging", waitingLoadBalancing: "Waiting for load balancing",
    waitingSmartStart: "Waiting for smart start", paused: "Paused", charging: "Charging",
    authenticating: "Waiting for authentication", deauthorizing: "Finishing authorization",
    starting: "Starting charging", stopping: "Stopping charging", searching: "Searching for master charger",
    waiting: "Waiting", ready: "Connected, not charging",
    achievedTrusted: "Goal met",
    noFurtherNeed: "No additional calculated charging need", noNeedManual: "No additional calculated charging need",
    achievedUnverified: "Goal appears met — not verified", guestSatisfied: "Guest energy goal met in simulation",
    previousSatisfiedUnverified: "No additional charging is planned — not verified",
    assignmentNeedsConfirm: "Vehicle assignment changed. The charge goal needs confirmation again.",
    assignmentPending: "Changing vehicle … vehicle data will appear when the assignment is confirmed.",
    goalErrorMissingAssignment: "Check the vehicle assignment and confirm again.", goalErrorAssignmentChanged: "The vehicle assignment changed. Confirm again.", goalErrorNotConnected: "Connect the vehicle before confirming the charging target.", goalErrorConnectionUnknown: "The vehicle connection could not be verified.", goalErrorSourceUnavailable: "Required vehicle or charger data is unavailable.", goalErrorCapacity: "Enter usable battery capacity in the vehicle profile.", goalErrorSoc: "Enter or verify the vehicle charge level.", goalErrorDeadline: "Choose a valid finish time within the next 24 hours. Ambiguous or nonexistent daylight-saving times are rejected.", goalErrorInvalid: "Check the charging goal values.", goalErrorPermission: "Permission for this action is missing.", goalErrorService: "The local WattNav action could not be completed.",
    targetChoices: "Charging target percentage", legacyTarget: "existing target",
    groupPlanning: "Planning and electricity prices", groupLoad: "Load monitor", groupBoxes: "Charging boxes", groupVehicles: "Assigned vehicles and SOC",
    technicalDetails: "Technical details",
    phaseScale: "Bars show phase current on a fixed 25 A scale; this is not available charging capacity.",
    planOnly: "Plan values are simulated; actual charging is shown separately.",
    planMissing: "Planning unavailable", pricesMissing: "No usable electricity prices",
    socMissing: "SOC missing or unavailable", capacityMissing: "Battery capacity unavailable",
    spaceMissing: "Insufficient planning space", goalUnavailable: "Inputs are insufficient for a plan",
    editing: "Changes are not confirmed yet", saveProfile: "Save vehicle profile",
    capacity: "Usable battery capacity", maxPower: "Assumed maximum AC charging power",
    efficiency: "AC charging efficiency", manualSoc: "Manually confirmed SOC",
    chargerLimit: "Charger simulation limit", capWarning: "100 kW is a simulation limit, not a physical-capacity claim.",
    load: "Load monitor", phases: "Phase currents", reportedLimit: "Reported maximum continuous current",
    export: "Export", importPower: "Import", timeline: "Simulated charging plan and quarter prices",
    basisSpot: "Spot price", basisBuy: "Marginal buy price", price: "Price (öre/kWh)",
    unavailable: "Gap · price unavailable", quarter: "Quarter", energy: "Planned energy",
    chartLegend: "Chart legend", chartPrice: "Bar height = price per 15 min (öre/kWh)", chartPlanned: "Vehicle lanes = simulated charging quarters", chartGap: "Dashed line = price missing",
    chartDescription: "This chart is a simulation, not actual charging power, available capacity from the load monitor, or charging commands. Time zone:",
    details: "Quarter table", source: "Source", measured: "Source measurement time", observed: "HA observation",
    checked: "Latest source check", priceRange: "Price range", diagnostics: "Diagnostics",
    sourceEntities: "Configured HA sources", sourceReasons: "Source reasons", sourceObservationTimes: "HA source observations",
    lastTransition: "Latest transition", fromState: "From", toState: "To",
    transitionTime: "Transition time", previousStatus: "Previous charger status",
    currentStatus: "Current charger status", diagnosisReason: "Assessment reason",
    lastKnownConnection: "Last-known connection", lastKnownConnectionObservationTimes: "Last-known connection observation times",
    retention: "Retention",
    runtimeOnly: "Retained only for the current HA runtime",
    reasonSourceMissing: "The configured HA source is missing.",
    reasonObserved: "The source has a current HA observation.",
    reasonSourceUnavailable: "The HA source reports unknown or unavailable.",
    reasonSourceMismatch: "The source does not match the configured Easee charger.",
    reasonInvalidTimestamp: "The source observation timestamp is invalid.",
    reasonInvalidValue: "The source value or its unit cannot be used.",
    reasonStale: "The latest observation is older than the current-data threshold.",
    reasonExplicitDisconnect: "A current source reports a disconnection.",
    reasonChargerOffline: "The charger reports offline; physical connection is unknown.",
    reasonConnectionConfirmed: "Current status and connection data confirm a connection.",
    reasonChargerWaiting: "The vehicle is connected; charger status reports a waiting state.",
    reasonInsufficientEvidence: "Available current sources are insufficient to confirm a connection.",
    reasonSnapshotMissing: "No Easee observation has been read yet.",
    reasonSourceChanged: "The configured source changed.",
    reasonUnknown: "The cause cannot be established from current sources.",
    manualAssignment: "Assignment is manual—not physical vehicle identification.",
    connectionMissing: "Physical connection is not confirmed", connectionNeedsConfirm: "Connection needs confirmation again",
    connectionPaused: "The charge goal is retained and waiting for current Easee values",
    assignmentChanged: "Vehicle assignment has changed", confirmationExpired: "Charge-goal confirmation has expired",
    departurePassed: "Departure time has passed", chargeLimit: "Target exceeds reported vehicle limit",
    inputsInvalid: "Planning inputs are invalid",
    guestAssignmentUpdating: "WattNav is waiting for the current guest assignment. Wait for synchronization, then check the charger card again.",
    guestControlsMissing: "Guest charging controls are missing or unavailable. Check that WattNav entities are enabled and reload the dashboard.",
    guestControlsStale: "Guest charging controls do not match the current assignment yet. Wait for synchronization or reload the dashboard.",
    energyMode: "Remaining energy", durationMode: "Remaining time", guestNeed: "Guest vehicle need",
    guestNeedHelp: "Enter remaining energy or time at the maximum power. No battery capacity or SOC is assumed.",
    guestAsapHelp: "ASAP simulates the earliest possible charging quarters within the planning horizon. Need and battery data are unknown, so the plan has no completion time.",
    openEndedPlan: "ASAP · need unknown",
    goalErrorMissingGuestNeed: "Enter the guest vehicle's remaining energy or time for the selected strategy.",
    amount: "Remaining need", maxPowerLabel: "Max power",
    invalidValue: "Value is empty or outside the entity's allowed range.", actionFailed: "Home Assistant could not confirm the WattNav action.",
    partialPlan: "Partially planned", remaining: "Unplanned remaining", lastPlanned: "Last planned charging period",
    noAllocation: "No charging period could be planned", noNeed: "The goal needs no additional energy",
    noNeedReported: "No additional charging is included",
    priceBasis: "Spot price excluding VAT", siteLimit: "Shared simulated limit",
    completedPlan: "Complete simulated plan", timeZone: "Europe/Stockholm",
  },
};

const QUALITY = {
  fresh: "fresh", measured: "fresh", manual_estimate: "estimate", estimated_timestamp: "estimate",
  stale: "stale", ambiguous: "ambiguous", invalid_timestamp: "invalid", unknown_timestamp: "unknown", missing: "unknown",
};

const STATUS = {
  disconnected: ["unplugged", "muted"], awaiting_authorization: ["auth", "warning"],
  awaiting_authentication: ["auth", "warning"], authenticating: ["authenticating", "warning"],
  de_authorizing: ["deauthorizing", "info"], awaiting_scheduled_start: ["scheduled", "warning"],
  awaiting_smart_start: ["waitingSmartStart", "warning"], awaiting_start: ["waitingStart", "warning"],
  awaiting_load_balancing: ["waitingLoadBalancing", "warning"], paused_due_to_equalizer: ["paused", "warning"],
  start_charging: ["starting", "info"], stop_charging: ["stopping", "info"],
  searching_for_master: ["searching", "warning"], erratic_ev: ["error", "bad"],
  error_dead_powerboard: ["error", "bad"], error_overcurrent: ["error", "bad"],
  error_pen_fault: ["error", "bad"], error_temperature_too_high: ["error", "bad"],
  charging: ["charging", "good"], ready_to_charge: ["ready", "info"], completed: ["ready", "info"],
  error: ["error", "bad"], offline: ["error", "bad"],
};

const PLAN_STATUS = {
  no_goals: ["no goals", "Inga planmål"], invalid_inputs: ["invalid inputs", "Ogiltiga indata"],
  inputs_changed: ["inputs changed", "Indata ändrade"], waiting_for_prices: ["waiting for prices", "Väntar på priser"],
  partial: ["partial plan", "Delvis plan"], simulated: ["simulated", "Simulerad"],
};

function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

function numeric(state) {
  if (!state || ["unknown", "unavailable", "none", ""].includes(String(state.state).toLowerCase())) return null;
  const value = Number(state.state);
  return Number.isFinite(value) ? value : null;
}

function phaseBarWidth(current) {
  if (current === null) return 0;
  return Math.min(100, Math.max(current === 0 ? 0 : 3, Math.abs(current) / PHASE_DISPLAY_SCALE_A * 100));
}

function localDate(value, hass, options = {}) {
  if (!value) return null;
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return null;
  const dateOptions = options.timeZoneName && (options.dateStyle || options.timeStyle)
    ? { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZoneName: options.timeZoneName }
    : options;
  try {
    return new Intl.DateTimeFormat(hass.locale?.language || "en", {
      timeZone: hass.config?.time_zone || "UTC", ...dateOptions,
    }).format(date);
  } catch (_error) {
    return new Intl.DateTimeFormat(hass.locale?.language || "en", dateOptions).format(date);
  }
}

function inputDateTime(value, hass) {
  if (!value) return "";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return String(value).slice(0, 16);
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: hass.config?.time_zone || "UTC", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(date).reduce((result, part) => ({ ...result, [part.type]: part.value }), {});
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

function inputTime(value, hass) {
  return inputDateTime(value, hass).slice(11, 16);
}

function withinNext24Hours(value, now = Date.now()) {
  const deadline = new Date(value).getTime();
  return Number.isFinite(deadline) && deadline > now && deadline <= now + 24 * 60 * 60 * 1000;
}

class WattNavCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const positionHelpTooltip = (event) => {
      const help = event.target instanceof Element ? event.target.closest(".help") : null;
      if (!help || !this.shadowRoot.contains(help)) return;
      const bounds = help.getBoundingClientRect();
      const width = Math.min(280, Math.max(0, window.innerWidth - 32));
      const left = Math.max(16, Math.min(bounds.left, window.innerWidth - width - 16));
      const top = Math.max(8, Math.min(bounds.bottom + 7, window.innerHeight - 80));
      help.style.setProperty("--help-tooltip-left", `${left}px`);
      help.style.setProperty("--help-tooltip-top", `${top}px`);
    };
    this.shadowRoot.addEventListener("pointerover", positionHelpTooltip);
    this.shadowRoot.addEventListener("focusin", positionHelpTooltip);
    this._config = {};
    this._hass = null;
    this._editing = false;
    this._drafts = new Map();
    this._draftAssignments = new Map();
    this._lastSent = new Map();
    this._pending = new Map();
    this._pendingPayload = new Map();
    this._requestSequence = 0;
    this._dependencySnapshot = null;
    this._serviceError = null;
    this._assignmentPending = null;
    this._deadlinePicker = null;
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("WattNav card configuration is required");
    this._config = config;
    this._dependencySnapshot = null;
    this.render();
  }

  set hass(value) {
    const previous = this._dependencySnapshot;
    this._hass = value;
    const next = this.dependenciesSnapshot();
    const authoritativeAssignment = this.assignmentContext();
    if (this._assignmentPending && this.state(this._config.assignment)?.state === this._assignmentPending.value
        && (authoritativeAssignment?.id !== this._assignmentPending.previousId
          || Number(authoritativeAssignment?.generation) !== Number(this._assignmentPending.previousGeneration))) {
      clearTimeout(this._assignmentPending.timer);
      this._assignmentPending = null;
    }
    if (previous) {
      const assignment = this._config.assignment;
      if (assignment && JSON.stringify(previous[assignment]) !== JSON.stringify(next[assignment])) {
        // A draft belongs to the old vehicle. Never carry it across a swap.
        this._deadlinePicker = null;
        this._drafts.clear();
        this._draftAssignments.clear();
        this._lastSent.clear();
        this._editing = false;
      }
      for (const [entity, draft] of this._drafts) {
        if (this.draftMatchesState(entity, draft)) {
          this._drafts.delete(entity);
          this._draftAssignments.delete(entity);
          this._lastSent.delete(entity);
        }
      }
      if (JSON.stringify(previous) === JSON.stringify(next)) return;
    }
    this._dependencySnapshot = next;
    this.renderPreservingInteraction();
  }

  get hass() { return this._hass; }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  t(key) {
    return (TEXT[this._hass?.locale?.language?.toLowerCase().startsWith("sv") ? "sv" : "en"] || TEXT.en)[key] || key;
  }

  helpTooltip(description, id) {
    const text = escapeText(description);
    return `<span class="help" tabindex="0" data-help="${text}" aria-label="${this.t("explanation")}" aria-describedby="${id}">ⓘ</span><span id="${id}" hidden>${text}</span>`;
  }

  state(entity) { return entity ? this._hass?.states?.[entity] : null; }

  dependenciesSnapshot() {
    const entities = new Set();
    const visit = (value) => {
      if (typeof value === "string" && /^[a-z_]+\.[a-z0-9_]+$/.test(value)) entities.add(value);
      else if (Array.isArray(value)) value.forEach(visit);
      else if (value && typeof value === "object") Object.values(value).forEach(visit);
    };
    visit(this._config);
    const result = {};
    for (const entity of [...entities].sort()) {
      result[entity] = [this._hass?.states?.[entity] || null, this._hass?.entities?.[entity] || null];
    }
    result.__context = [this._hass?.locale?.language || "en", this._hass?.config?.time_zone || "UTC"];
    return result;
  }

  renderPreservingInteraction() {
    const active = this.shadowRoot?.activeElement;
    const activeKey = active && (active.dataset.number || active.dataset.datetime || active.dataset.select
      ? `${active.dataset.number ? "number" : active.dataset.datetime ? "datetime" : "select"}:${active.dataset.number || active.dataset.datetime || active.dataset.select}`
      : active.dataset.action ? `action:${active.dataset.action}`
        : active.dataset.deadlineHour !== undefined ? "picker-hour"
          : active.dataset.deadlineMinute !== undefined ? "picker-minute" : null);
    const activeValue = active && "value" in active ? active.value : null;
    const selection = active && typeof active.selectionStart === "number"
      ? [active.selectionStart, active.selectionEnd, active.selectionDirection] : null;
    const details = [...(this.shadowRoot?.querySelectorAll("details") || [])].map((node) => node.open);
    const scroll = [...(this.shadowRoot?.querySelectorAll(".table-wrap") || [])].map((node) => [node.scrollTop, node.scrollLeft]);
    this.render();
    for (const [index, node] of [...(this.shadowRoot?.querySelectorAll("details") || [])].entries()) node.open = Boolean(details[index]);
    for (const [index, node] of [...(this.shadowRoot?.querySelectorAll(".table-wrap") || [])].entries()) {
      node.scrollTop = scroll[index]?.[0] || 0;
      node.scrollLeft = scroll[index]?.[1] || 0;
    }
    if (this._serviceError) this.setFeedback(this._serviceError.message, this._serviceError.error);
    if (activeKey) {
      const [kind, entityOrAction] = activeKey.split(":");
      const selector = kind === "action" ? `[data-action="${entityOrAction}"]`
        : kind === "picker-hour" ? "[data-deadline-hour]"
          : kind === "picker-minute" ? "[data-deadline-minute]" : `[data-${kind}="${entityOrAction}"]`;
      const replacement = this.shadowRoot?.querySelector(selector);
      if (replacement) {
        if (activeValue !== null && "value" in replacement && this._drafts.has(entityOrAction)) replacement.value = activeValue;
        replacement.focus();
        if (selection && typeof replacement.setSelectionRange === "function") replacement.setSelectionRange(...selection);
      }
    }
  }

  draftValue(entity, fallback = "") {
    return entity && this._drafts.has(entity) ? this._drafts.get(entity) : fallback;
  }

  selectValue(entity, fallback = "") {
    return this.draftValue(entity, this.state(entity)?.state ?? fallback);
  }

  draftMatchesState(entity, draft) {
    const state = this.state(entity);
    if (!state) return false;
    if (entity.startsWith("number.")) return draft !== "" && Number.isFinite(Number(draft)) && numeric(state) === Number(draft);
    if (entity.startsWith("datetime.")) {
      return inputTime(state.state, this._hass) === draft
        && withinNext24Hours(state.state);
    }
    return String(state.state) === String(draft);
  }

  setDraft(entity, value) {
    if (!entity) return;
    this._drafts.set(entity, value);
    this._lastSent.delete(entity);
    const assignment = this.assignmentContext();
    if (this._config.assignment && entity !== this._config.assignment && assignment) this._draftAssignments.set(entity, assignment);
  }

  assignmentContext() {
    if (!this._config.assignment) return null;
    const state = this.state(this._config.assignment);
    if (!state) return null;
    return { id: state.attributes?.wattnav_assignment_id, generation: state.attributes?.wattnav_assignment_generation };
  }

  scopedState(entity, context = this.assignmentContext()) {
    const state = this.state(entity);
    if (!state || !context || context.id === undefined || context.generation === undefined) return null;
    const attrs = state.attributes || {};
    return attrs.wattnav_assignment_id === context.id
      && Number(attrs.wattnav_assignment_generation) === Number(context.generation) ? state : null;
  }

  goalError(error) {
    const reason = typeof error?.message === "string" ? error.message.match(/WATTNAV_CONTROL:([a-z_]+)/)?.[1] : null;
    const key = ({ missing_assignment: "goalErrorMissingAssignment", assignment_changed: "goalErrorAssignmentChanged",
      vehicle_not_connected: "goalErrorNotConnected", connection_unknown: "goalErrorConnectionUnknown",
      missing_guest_need: "goalErrorMissingGuestNeed",
      source_unavailable: "goalErrorSourceUnavailable", missing_capacity: "goalErrorCapacity",
      missing_soc: "goalErrorSoc", invalid_deadline: "goalErrorDeadline", missing_deadline: "goalErrorDeadline",
      invalid_target: "goalErrorInvalid", invalid_input: "goalErrorInvalid", permission_denied: "goalErrorPermission",
      service_failure: "goalErrorService" })[reason] || "actionFailed";
    return this.t(key);
  }

  assignmentContextMatches(expected, entity = null) {
    if (!this._config.assignment) return true;
    if (entity === this._config.assignment) return true;
    if (!expected || expected.id === undefined || expected.generation === undefined) return false;
    const current = this.assignmentContext();
    return current?.id === expected.id && Number(current?.generation) === Number(expected.generation);
  }

  setFeedback(message, error = false) {
    this._serviceError = message ? { message, error } : null;
    const card = this.shadowRoot?.querySelector(".card");
    if (!card) return;
    let node = this.shadowRoot.querySelector("[data-feedback]");
    if (!this._serviceError) {
      node?.remove();
      return;
    }
    if (!node) {
      node = document.createElement("p");
      node.dataset.feedback = "";
      node.setAttribute("role", error ? "alert" : "status");
      node.className = "note";
      card.append(node);
    }
    node.textContent = message;
  }

  value(entity, precision = 1) {
    const state = this.state(entity);
    const value = numeric(state);
    if (value === null) return this.t("unknown");
    const number = new Intl.NumberFormat(this._hass?.locale?.language || "en", {
      maximumFractionDigits: precision,
    }).format(value);
    return `${number}${state.attributes?.unit_of_measurement ? ` ${state.attributes.unit_of_measurement}` : ""}`;
  }

  formatNumber(value, digits = 1) {
    return new Intl.NumberFormat(this._hass?.locale?.language || "en", {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    }).format(value);
  }

  quality(entity) {
    const value = this.state(entity)?.attributes?.data_quality;
    return this.qualityFromValue(value);
  }

  qualityFromState(state) {
    return this.qualityFromValue(state?.attributes?.data_quality);
  }

  qualityFromValue(value) {
    const key = QUALITY[value] || "unknown";
    return { key, label: this.t(key === "fresh" ? "fresh" : key === "estimate" ? "estimate" : key) };
  }

  diagnosticQuality(value) {
    if (STATUS[value]) return this.t(STATUS[value][0]);
    if (PLAN_STATUS[value]) return this.planStatus(value);
    const text = this._hass?.locale?.language?.toLowerCase().startsWith("sv");
    const labels = text
      ? { fresh: "Aktuell", measured: "Uppmätt", observed: "Observerad", manual_estimate: "Manuellt uppskattad", estimated_timestamp: "Uppskattad mättid", stale: "Inaktuell", ambiguous: "Tvetydig", invalid_timestamp: "Ogiltig mättid", unknown_timestamp: "Okänd mättid", unavailable: "Otillgänglig", offline: "Frånkopplad", disconnected: "Urkopplad", no_goals: "Inga bekräftade mål", missing: "Saknas", off: "Av", on: "På" }
      : { fresh: "Current", measured: "Measured", observed: "Observed", manual_estimate: "Manual estimate", estimated_timestamp: "Estimated time", stale: "Stale", ambiguous: "Ambiguous", invalid_timestamp: "Invalid measurement time", unknown_timestamp: "Unknown measurement time", unavailable: "Unavailable", offline: "Offline", disconnected: "Unplugged", no_goals: "No confirmed goals", missing: "Missing", off: "Off", on: "On" };
    return labels[value] || value || this.t("unknown");
  }

  planStatus(value) {
    const pair = PLAN_STATUS[value];
    return pair ? pair[this._hass?.locale?.language?.toLowerCase().startsWith("sv") ? 1 : 0] : value || this.t("unknown");
  }

  strategyLabel(value) {
    return value === "economic" ? (this._hass?.locale?.language?.toLowerCase().startsWith("sv") ? "Ekonomisk" : "Economic")
      : value === "finish_by" ? (this._hass?.locale?.language?.toLowerCase().startsWith("sv") ? "Klar senast" : "Finish by")
        : value === "asap" ? "ASAP" : this.t("unknown");
  }

  async service(entity, service, data = {}, assignmentContext = null) {
    if (!entity || !this._hass?.states?.[entity]) return false;
    // The strategy supplies only registry-resolved WattNav entities. Recheck
    // platform metadata so edited card YAML cannot redirect a local action.
    if (this._hass.entities?.[entity]?.platform !== "wattnav") return false;
    const domain = entity.split(".")[0];
    const permitted = {
      select: new Set(["select_option"]), number: new Set(["set_value"]),
      datetime: new Set(["set_value"]), button: new Set(["press"]),
    };
    if (!permitted[domain]?.has(service)) return false;
    if (!this.assignmentContextMatches(assignmentContext, entity)) {
      this.setFeedback(this.t("assignmentChanged"), true);
      return false;
    }
    const key = `${entity}:${service}`;
    const payload = JSON.stringify(data);
    const existing = this._pending.get(key);
    if (existing && existing.payload === payload) return existing.promise;
    if (existing) return existing.promise.then((ok) => ok
      ? this.service(entity, service, data, assignmentContext) : false);
    const request = { id: ++this._requestSequence, payload };
    const isCurrent = () => this._pending.get(key) === request;
    const operation = Promise.resolve().then(async () => {
      try {
        if (!this.assignmentContextMatches(assignmentContext, entity)) {
          this.setFeedback(this.t("assignmentChanged"), true);
          return false;
        }
        if (assignmentContext && entity !== this._config.assignment) {
          await this._hass.callService("wattnav", "apply_ev_control", {
            entity_id: entity,
            action: service,
            ...data,
            assignment_id: assignmentContext.id,
            assignment_generation: assignmentContext.generation,
          });
        } else {
          await this._hass.callService(domain, service, { entity_id: entity, ...data });
        }
        // Assignment selection itself has no vehicle-bound token. Its ACK is
        // still authoritative for the selector, not for dependent entities.
        if (entity !== this._config.assignment && !this.assignmentContextMatches(assignmentContext)) {
          if (!isCurrent()) return false;
          this.setFeedback(this.t("assignmentChanged"), true);
          return false;
        }
        if (isCurrent()) this.setFeedback(null);
        return true;
      } catch (error) {
        if (isCurrent()) this.setFeedback(this.goalError(error), true);
        return false;
      }
    });
    let timer;
    const timeout = new Promise((resolve) => {
      timer = setTimeout(() => resolve(false), 15000);
    });
    request.promise = Promise.race([operation, timeout]).then((result) => {
      clearTimeout(timer);
      if (isCurrent()) {
        this._pending.delete(key);
        this._pendingPayload.delete(key);
      }
      return result;
    });
    this._pending.set(key, request);
    this._pendingPayload.set(key, payload);
    return request.promise;
  }

  async commitControl(input, expectedAssignment = undefined) {
    if (!input) return false;
    const entity = input.dataset.number || input.dataset.datetime || input.dataset.select;
    if (!entity) return false;
    const value = input.value;
    if (value === "" || !input.checkValidity()) {
      this.setFeedback(this.t("invalidValue"), true);
      return false;
    }
    if (this.draftMatchesState(entity, value)) {
      this._drafts.delete(entity);
      this._draftAssignments.delete(entity);
      this._lastSent.delete(entity);
      return true;
    }
    if (this._lastSent.get(entity) === value) {
      const pending = this._pending.get(`${entity}:${entity.split(".")[0] === "select" ? "select_option" : "set_value"}`);
      return pending ? await pending.promise : true;
    }
    const assignment = expectedAssignment === undefined
      ? (this._draftAssignments.get(entity) || this.assignmentContext()) : expectedAssignment;
    if (this._config.assignment && !this.assignmentContextMatches(assignment, entity)) {
      this.setFeedback(this.t("assignmentChanged"), true);
      return false;
    }
    if (entity.startsWith("number.")) {
      const state = this.state(entity);
      const number = Number(value);
      const min = Number(state?.attributes?.min ?? (input.min || 0));
      const max = Number(state?.attributes?.max ?? (input.max || 100));
      const step = Number(state?.attributes?.step ?? (input.step || 1));
      if (!Number.isFinite(number) || number < min || number > max
          || (step > 0 && Math.abs((number - min) / step - Math.round((number - min) / step)) > 1e-7)) {
        this.setFeedback(this.t("invalidValue"), true);
        return false;
      }
      const ok = await this.service(entity, "set_value", { value: number }, assignment);
      if (ok) this._lastSent.set(entity, value);
      return ok;
    }
    if (entity.startsWith("datetime.")) {
      if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value)) {
        this.setFeedback(this.t("invalidValue"), true);
        return false;
      }
      const ok = await this.service(entity, "set_value", { time: value }, assignment);
      if (ok) this._lastSent.set(entity, value);
      return ok;
    }
    let assignmentTransition = null;
    if (entity === this._config.assignment) {
      if (this._assignmentPending) return false;
      const previous = this.assignmentContext();
      const transition = { id: ++this._requestSequence, value,
        previousId: previous?.id, previousGeneration: previous?.generation };
      transition.timer = setTimeout(() => {
        if (this._assignmentPending !== transition) return;
        this._assignmentPending = null;
        this._drafts.delete(entity);
        this._draftAssignments.delete(entity);
        this._lastSent.delete(entity);
        this.setFeedback(this.t("actionFailed"), true);
        this.renderPreservingInteraction();
      }, 15000);
      this._assignmentPending = transition;
      assignmentTransition = transition;
      this.renderPreservingInteraction();
      this.shadowRoot.querySelector(".assignment")?.focus();
    }
    const ok = await this.service(entity, "select_option", { option: value }, entity === this._config.assignment ? null : assignment);
    if (entity === this._config.assignment && !ok && this._assignmentPending?.value === value) {
      clearTimeout(this._assignmentPending.timer);
      this._assignmentPending = null;
      this._drafts.delete(entity);
      this._draftAssignments.delete(entity);
      this._lastSent.delete(entity);
      this.renderPreservingInteraction();
    }
    const authoritative = this.assignmentContext();
    if (entity === this._config.assignment && ok && assignmentTransition
        && this._assignmentPending === assignmentTransition
        && (authoritative?.id !== assignmentTransition.previousId
          || Number(authoritative?.generation) !== Number(assignmentTransition.previousGeneration))) {
      clearTimeout(assignmentTransition.timer);
      this._assignmentPending = null;
      this.renderPreservingInteraction();
    }
    if (ok) this._lastSent.set(entity, value);
    return ok;
  }

  bindControls() {
    this.shadowRoot.querySelectorAll("[data-number],[data-datetime],[data-select]").forEach((input) => {
      input.addEventListener("input", () => {
        const entity = input.dataset.number || input.dataset.datetime || input.dataset.select;
        if (entity === this._config.assignment && this._assignmentPending) {
          input.value = this._assignmentPending.value;
          return;
        }
        this.setDraft(entity, input.value);
        if (entity === this._config.target) this.syncTargetPresentation(input.value);
      });
      input.addEventListener("change", () => {
        const entity = input.dataset.number || input.dataset.datetime || input.dataset.select;
        void this.commitControl(input).then(() => {
          if (entity === this._config.guest_mode || entity === this._config.strategy) this.renderPreservingInteraction();
        });
      });
    });
    const battery = this.shadowRoot.querySelector(".battery[data-target-entity]");
    const targetControl = battery && this.shadowRoot.querySelector(`[data-number="${battery.dataset.targetEntity}"]`);
    if (battery && targetControl) {
      let pointerId = null;
      let pointerAssignment = null;
      let pointerStart = null;
      const chooseTarget = (event) => {
        const bounds = battery.getBoundingClientRect();
        const percent = Math.max(60, Math.min(100, (event.clientX - bounds.left) / Math.max(bounds.width, 1) * 100));
        const value = String(Math.round(percent / 10) * 10);
        setTarget(value, pointerAssignment);
      };
      const setTarget = (value, expectedAssignment = this.assignmentContext()) => {
        if (!this.assignmentContextMatches(expectedAssignment)) return false;
        targetControl.value = value;
        this.setDraft(battery.dataset.targetEntity, value);
        this._draftAssignments.set(battery.dataset.targetEntity, expectedAssignment);
        battery.setAttribute("aria-valuenow", value);
        battery.setAttribute("aria-valuetext", `${value}% ${this.t("target")}`);
        const marker = battery.querySelector(".battery-target");
        if (marker) marker.style.left = `${value}%`;
        const targetLabel = this.shadowRoot.querySelector("[data-target-value]");
        if (targetLabel) targetLabel.textContent = `${this.t("target")} ${value}%`;
        return true;
      };
      battery.addEventListener("keydown", (event) => {
        const current = Number(battery.getAttribute("aria-valuenow")) || 60;
        const choices = [60, 70, 80, 90, 100];
        const next = event.key === "ArrowRight" || event.key === "ArrowUp" ? (choices.find((value) => value > current) ?? 100)
          : event.key === "ArrowLeft" || event.key === "ArrowDown" ? ([...choices].reverse().find((value) => value < current) ?? 60)
            : event.key === "Home" ? 60 : event.key === "End" ? 100 : null;
        if (next === null) return;
        event.preventDefault();
        const assignment = this.assignmentContext();
        if (setTarget(String(next), assignment)) void this.commitControl(targetControl, assignment);
      });
      battery.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pointerAssignment = this.assignmentContext();
        if (!pointerAssignment) return;
        pointerStart = targetControl.value;
        pointerId = event.pointerId;
        battery.setPointerCapture(pointerId);
        chooseTarget(event);
        event.preventDefault();
      });
      battery.addEventListener("pointermove", (event) => {
        if (event.pointerId === pointerId && this.assignmentContextMatches(pointerAssignment)) chooseTarget(event);
      });
      battery.addEventListener("pointerup", (event) => {
        if (event.pointerId !== pointerId) return;
        const assignment = pointerAssignment;
        if (this.assignmentContextMatches(assignment)) chooseTarget(event);
        pointerId = null;
        pointerAssignment = null;
        if (this.assignmentContextMatches(assignment)) void this.commitControl(targetControl, assignment);
      });
      battery.addEventListener("pointercancel", () => {
        pointerId = null;
        if (pointerStart !== null && this.assignmentContextMatches(pointerAssignment)) setTarget(pointerStart, pointerAssignment);
        pointerAssignment = null;
        pointerStart = null;
      });
    }
    this.bindDeadlinePicker();
  }

  bindDeadlinePicker() {
    const panel = this.shadowRoot.querySelector("[data-deadline-picker]");
    const trigger = this.shadowRoot.querySelector('[data-action="open-deadline-picker"]');
    const picker = this._deadlinePicker;
    if (!panel || !trigger || !picker?.open || picker.entity !== trigger.dataset.datetime) return;
    const hour = panel.querySelector("[data-deadline-hour]");
    const minute = panel.querySelector("[data-deadline-minute]");
    const confirm = panel.querySelector("[data-deadline-confirm]");
    const close = () => {
      this._deadlinePicker = null;
      this.renderPreservingInteraction();
      const currentTrigger = this.shadowRoot.querySelector('[data-action="open-deadline-picker"]');
      currentTrigger?.focus();
    };
    const updateValue = () => {
      picker.value = hour.textContent.trim() !== "—" && minute.value ? `${hour.textContent.trim()}:${minute.value}` : "";
      confirm.disabled = !picker.value;
    };
    const moveHour = (delta) => {
      const current = Number(hour.textContent);
      const next = Number.isInteger(current) ? (current + delta + 24) % 24 : (delta + 24) % 24;
      hour.textContent = String(next).padStart(2, "0");
      hour.setAttribute("aria-valuenow", String(next));
      hour.setAttribute("aria-valuetext", hour.textContent);
      updateValue();
    };
    panel.querySelector("[data-deadline-hour-previous]").addEventListener("click", () => moveHour(-1));
    panel.querySelector("[data-deadline-hour-next]").addEventListener("click", () => moveHour(1));
    hour.addEventListener("keydown", (event) => {
      if (event.key === "ArrowUp" || event.key === "ArrowRight") { event.preventDefault(); moveHour(1); }
      if (event.key === "ArrowDown" || event.key === "ArrowLeft") { event.preventDefault(); moveHour(-1); }
    });
    minute.addEventListener("change", updateValue);
    panel.querySelector("[data-deadline-cancel]").addEventListener("click", close);
    confirm.addEventListener("click", async () => {
      updateValue();
      if (!picker.value) return;
      const entity = picker.entity;
      const value = picker.value;
      this.setDraft(entity, value);
      const control = {
        dataset: { datetime: entity },
        value,
        checkValidity: () => /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value),
      };
      if (!await this.commitControl(control)) return;
      this._deadlinePicker = null;
      this.renderPreservingInteraction();
      this.shadowRoot.querySelector('[data-action="open-deadline-picker"]')?.focus();
    });
  }

  openDeadlinePicker(entity) {
    if (!entity) return;
    this._deadlinePicker = {
      entity,
      value: this.draftValue(entity, inputTime(this.state(entity)?.state, this._hass)),
      open: true,
    };
    const time = this._deadlinePicker.value;
    if (/^\d{2}:\d{2}$/.test(time)) {
      const [hour, minute] = time.split(":").map(Number);
      const rounded = Math.round(minute / 15) * 15;
      this._deadlinePicker.value = `${String((hour + Math.floor(rounded / 60)) % 24).padStart(2, "0")}:${String(rounded % 60).padStart(2, "0")}`;
    }
    this.renderPreservingInteraction();
    this.shadowRoot.querySelector("[data-deadline-hour]")?.focus();
  }

  syncTargetPresentation(value) {
    const battery = this.shadowRoot?.querySelector(".battery[data-target-entity]");
    if (!battery) return;
    const target = Number(value);
    if (!Number.isFinite(target)) return;
    const marker = battery.querySelector(".battery-target");
    if (marker) marker.style.left = `${target}%`;
    battery.setAttribute("aria-valuenow", String(target));
    battery.setAttribute("aria-valuetext", `${target}% ${this.t("target")}`);
    const label = this.shadowRoot.querySelector("[data-target-value]");
    if (label) label.textContent = `${this.t("target")} ${target}%`;
  }

  async flushDrafts(selector = "[data-number],[data-datetime],[data-select]", expectedAssignment = undefined) {
    const assignment = expectedAssignment === undefined ? this.assignmentContext() : expectedAssignment;
    if (this._config.assignment && !this.assignmentContextMatches(assignment)) {
      this.setFeedback(this.t("assignmentChanged"), true);
      return false;
    }
    const controls = [...this.shadowRoot.querySelectorAll(selector)];
    for (const control of controls) {
      const entity = control.dataset.number || control.dataset.datetime || control.dataset.select;
      if (entity && this._drafts.has(entity) && !await this.commitControl(control, assignment)) return false;
      if (this._config.assignment && !this.assignmentContextMatches(assignment)) {
        this.setFeedback(this.t("assignmentChanged"), true);
        return false;
      }
    }
    return true;
  }

  assignmentControl() {
    const entity = this._config.assignment;
    const state = this.state(entity);
    if (!state || this._hass.entities?.[entity]?.platform !== "wattnav") return "";
    const current = state.state;
    const options = Array.isArray(state.attributes?.options) ? state.attributes.options : [];
      const selected = this._assignmentPending?.value || this.selectValue(entity, current);
      return `<select class="assignment" aria-label="${this.t("vehicle")}" data-select="${escapeText(entity)}" ${this._assignmentPending ? "aria-busy=\"true\"" : ""}><option value="" disabled ${options.includes(selected) ? "" : "selected"}>${this.t("vehicle")}</option>${options.map((option) => `<option value="${escapeText(option)}" ${option === selected ? "selected" : ""}>${escapeText(option)}</option>`).join("")}</select>`;
  }

  addBaseStyles() {
    return `<style>
      :host{display:block;color:var(--primary-text-color);font:inherit;--wn-border:var(--divider-color,#8886);--wn-surface:var(--ha-card-background,var(--card-background-color,#fff));--wn-muted:var(--secondary-text-color,#666);--wn-accent:var(--primary-color,#03a9f4);--wn-ok:var(--success-color,#2e7d32);--wn-warn:var(--warning-color,#edb300);--wn-bad:var(--error-color,#c62828)}
      *{box-sizing:border-box}.card{background:var(--wn-surface);border:1px solid var(--wn-border);border-radius:var(--ha-card-border-radius,12px);padding:14px;min-width:0}.row{display:flex;align-items:center;justify-content:space-between;gap:10px;min-width:0}.stack{display:grid;gap:12px}.muted{color:var(--wn-muted)}.tiny{font-size:.82em}.title{font-size:1.04em;font-weight:600;min-width:0;overflow-wrap:anywhere}.subhead{font-size:.9em;font-weight:600;margin:0}.pill{display:inline-flex;align-items:center;gap:6px;border-radius:20px;padding:3px 9px;border:1px solid var(--wn-border);font-size:.83em;line-height:1.25}.pill:before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}.good{color:var(--wn-ok)}.warning{color:var(--wn-warn)}.bad{color:var(--wn-bad)}.info{color:var(--wn-accent)}.muted{color:var(--wn-muted)}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px}.metric{border:1px solid var(--wn-border);border-radius:9px;padding:9px;min-width:0}.metric strong{display:block;margin-top:3px;overflow-wrap:anywhere}.metric-label{display:flex;align-items:center;gap:4px;font-size:.82em;color:var(--wn-muted)}.load-metric{display:grid;grid-template-columns:auto auto auto;align-items:center;gap:4px 6px}.plan-summary{display:flex;flex-wrap:wrap;gap:8px 14px}.load-summary{display:grid;gap:8px}.load-metrics{display:flex;flex-wrap:wrap;gap:8px 16px}.actions{display:flex;flex-wrap:wrap;gap:8px}button,select,input{font:inherit;color:inherit}button{border:1px solid var(--primary-color,var(--wn-accent));border-radius:8px;padding:7px 12px;background:var(--primary-color,var(--wn-accent));color:var(--text-primary-color,#fff);cursor:pointer;min-height:38px}button.primary{background:var(--primary-color,var(--wn-accent));color:var(--text-primary-color,#fff);border-color:transparent}button:disabled{opacity:.55;cursor:not-allowed;filter:none}button:hover:not(:disabled){filter:brightness(.94)}button:focus-visible,button:focus,select:focus-visible,select:focus,input:focus-visible,input:focus,summary:focus-visible,summary:focus,.battery:focus-visible{outline:2px solid var(--wn-accent);outline-offset:2px}select,input{background:var(--wn-surface);border:1px solid var(--wn-border);border-radius:7px;padding:7px;min-width:0;max-width:100%}.assignment{flex:0 1 54%;min-width:120px;text-overflow:ellipsis}label{display:grid;gap:4px;font-size:.88em}.deadline{grid-column:1/-1}.deadline input{width:100%;min-width:0}.battery{position:relative;height:14px;border:1px solid var(--wn-border);border-radius:8px;background:var(--secondary-background-color,#8882);overflow:visible}.battery.target-draggable{touch-action:none;cursor:ew-resize}.battery-fill{height:100%;border-radius:8px;background:var(--wn-accent)}.battery-target{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--primary-text-color);z-index:1}.battery-target:after{content:"";position:absolute;left:-3px;top:-2px;border-left:4px solid transparent;border-right:4px solid transparent;border-top:5px solid var(--primary-text-color)}.quality{font-size:.78em}.form{display:grid;grid-template-columns:1fr;gap:12px}.note{border-left:3px solid var(--wn-accent);padding:6px 9px;color:var(--wn-muted);font-size:.88em}.help{position:relative;display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border:1px solid var(--wn-border);border-radius:50%;color:var(--wn-muted);font-size:.78em;cursor:help;vertical-align:middle}.help::after{content:attr(data-help);display:none;position:fixed;z-index:5;left:var(--help-tooltip-left,16px);top:var(--help-tooltip-top,16px);width:min(280px,calc(100vw - 32px));padding:8px 10px;border-radius:8px;background:var(--primary-text-color);color:var(--wn-surface);font-size:12px;font-weight:400;line-height:1.4;box-shadow:0 3px 14px #0004;opacity:0;visibility:hidden;transform:translateY(-3px);transition:opacity .12s,transform .12s}.help:hover::after,.help:focus::after{display:block;opacity:1;visibility:visible;transform:none}.help:focus-visible{outline:2px solid var(--wn-accent);outline-offset:2px}.chart{width:100%;height:auto;display:block}.axis{stroke:var(--primary-text-color);stroke-width:1.6}.gridline{stroke:var(--wn-border);stroke-width:1;stroke-dasharray:3 5}.tick{stroke:var(--wn-muted);stroke-width:1}.chart-label{paint-order:stroke;stroke:var(--wn-surface);stroke-width:2px;stroke-linejoin:round}.price-bar{fill:var(--primary-color,var(--wn-accent));opacity:.78}.slot-gap{stroke:var(--wn-muted);stroke-width:1;stroke-dasharray:3 3}.vehicle-slot{fill:var(--wn-accent);opacity:.9}.vehicle-slot-1{fill:var(--wn-ok)}.vehicle-slot-2{fill:var(--wn-warn)}.vehicle-slot-3{fill:var(--wn-bad)}.phase{display:grid;grid-template-columns:30px minmax(40px,1fr) auto 22px;gap:8px;align-items:center}.phase-label{font-variant-numeric:tabular-nums}.phase .track{height:20px;background:var(--secondary-background-color,#8882);border:1px solid var(--wn-border);border-radius:4px;overflow:hidden}.phase .track>i{background:var(--wn-accent)}.phase-heading{display:flex;align-items:center;justify-content:space-between;gap:8px}.phase-heading>span{display:flex;align-items:center;gap:4px}.load-summary>.title{display:flex;align-items:center;gap:5px}.track>i{display:block;height:100%;background:var(--wn-accent)}.goal-timeline{display:grid;gap:5px;min-width:0}.goal-track{position:relative;height:10px;border:1px solid var(--wn-border);border-radius:8px;background:var(--secondary-background-color,#8882);overflow:hidden}.goal-track i{position:absolute;top:0;bottom:0;background:var(--wn-accent);border-right:1px solid var(--wn-surface)}details{border-top:1px solid var(--wn-border);padding-top:8px}summary{cursor:pointer;font-weight:600}table{width:100%;border-collapse:collapse;font-size:.82em}td,th{text-align:left;padding:5px 3px;border-bottom:1px solid var(--wn-border)}.table-wrap{overflow:auto;max-height:300px}.goal-timeline,.table-wrap,label,.metric,.row{min-width:0;max-width:100%}.assignment{max-width:55%}
      .deadline{display:grid;gap:5px}.deadline-label{font-size:.88em}.deadline-trigger{display:flex;align-items:center;justify-content:flex-start;gap:10px;width:100%;min-height:46px;background:var(--wn-surface);border-color:var(--wn-border);color:inherit;text-align:left}.deadline-value{flex:1}.deadline-clock{font-size:1.35em;line-height:1}.deadline-picker{display:grid;gap:12px;padding:12px;border:1px solid var(--wn-border);border-radius:10px;background:var(--wn-surface)}.deadline-picker h2{margin:0;font-size:1.05em}.deadline-picker p{margin:0}.deadline-time{display:grid;grid-template-columns:1fr 1fr;gap:12px}.deadline-time select{width:100%;min-height:44px}.deadline-hour{display:grid;grid-template-columns:1fr auto auto auto;align-items:end;gap:6px}.deadline-hour .deadline-label{grid-column:1/-1}.deadline-hour button{min-width:40px;min-height:44px}.deadline-hour [role=spinbutton]{display:grid;place-items:center;min-width:54px;min-height:44px;border:1px solid var(--wn-border);border-radius:8px;font-variant-numeric:tabular-nums}.deadline-picker .actions{justify-content:flex-end}.deadline-picker .actions button{min-width:100px}@media(max-width:420px){.deadline-time{grid-template-columns:1fr 1fr;gap:8px}.deadline-hour{grid-template-columns:1fr auto auto auto;gap:4px}.deadline-hour button{min-width:36px}}
      details,.table-wrap,label{min-width:0;max-width:100%}.table-wrap{width:100%;overflow-x:auto}table{table-layout:fixed}td,th{overflow-wrap:anywhere}input,select{width:100%;min-width:0}
      .battery-fill{display:block}@media(max-width:480px){.card{padding:11px}.row{gap:7px;flex-wrap:wrap}.row>.pill,.row>.tiny{min-width:0}.actions button{flex:1 1 auto}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}
    </style>`;
  }

  render() {}
}

class WattNavOverviewCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const p = this._config.planning || {};
    const rows = [
      ["import", p.network_import, 2], ["evPower", p.actual_ev_power, 2],
      ["coverage", p.coverage, 0], ["cap", p.budget, 1], ["horizon", p.horizon, 0],
      ["planStatus", p.status, 0],
    ].filter(([, entity]) => entity);
    const load = this._config.lastvakt || {};
    const loadRows = [["importPower", load.import_kw, 2], ["export", load.export_kw, 2]]
      .filter(([, entity]) => entity);
    const phaseRows = [["L1", load.current_l1], ["L2", load.current_l2], ["L3", load.current_l3]]
      .filter(([, entity]) => entity);
    const phaseSummary = phaseRows.map(([label, entity]) => {
      const current = numeric(this.state(entity));
      const width = phaseBarWidth(current);
      const scale = ` / ${PHASE_DISPLAY_SCALE_A} A`;
      return `<div class="phase"><span class="phase-label">${label}</span><div class="track" role="img" aria-label="${label}: ${escapeText(this.value(entity, 1))}${scale}"><i style="width:${width}%"></i></div><strong>${escapeText(this.value(entity, 1))}</strong></div>`;
    }).join("");
    const loadMetrics = loadRows.map(([label, entity, precision]) => {
      return `<span class="load-metric"><span class="metric-label">${this.t(label)}</span><b>${escapeText(this.value(entity, precision))}</b></span>`;
    }).join("");
    const loadCard = loadRows.length || phaseRows.length ? `<section class="load-summary" aria-label="${this.t("load")}"><div class="row"><strong class="title">${this.t("load")}</strong></div>${phaseRows.length ? `<div class="phase-heading"><h3 class="subhead">${this.t("phases")}</h3><span class="tiny muted">${this.t("phaseScaleValue")}${this.helpTooltip(this.t("phaseScale"), "overview-phase-scale-description")}</span></div>` : ""}${phaseSummary}<div class="load-metrics">${loadMetrics}${load.max_current_a ? `<span class="load-metric"><span class="metric-label">${this.t("reportedLimit")}</span><b>${escapeText(this.value(load.max_current_a, 1))}</b></span>` : ""}</div></section>` : "";
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack overview-wide" aria-label="WattNav energy overview"><div class="metrics">${rows.map(([label, entity, precision]) => `<div class="metric"><span class="metric-label">${this.t(label)}</span><strong>${escapeText(label === "planStatus" ? this.planStatus(this.state(entity)?.state) : `${this.value(entity, precision)}${label === "horizon" ? " h" : ""}`)}</strong></div>`).join("")}</div>${loadCard}</section>`;
  }
}

class WattNavChargerCard extends WattNavCard {
  chargerValue(entity, precision) {
    return this.value(entity, precision);
  }

  physicalStatus() {
    const statusState = this.state(this._config.charger_status);
    const status = statusState?.state;
    const connected = this.state(this._config.connected)?.state;
    const statusQuality = statusState?.attributes?.data_quality;
    const charging = connected === "on" && status === "charging";
    if (connected === "off" || (status === "disconnected" && statusQuality !== "stale")) return { key: "unplugged", label: this.t("unplugged"), tone: "muted" };
    if (connected === "on" && statusQuality === "missing") return { key: "unknown", label: this.t("statusUnknown"), tone: "info" };
    if (statusQuality === "offline" || statusQuality === "unavailable") return { key: "error", label: this.t("error"), tone: "bad" };
    if (statusQuality === "stale" && typeof status === "string" && status !== "unknown" && status !== "unavailable") {
      const [label] = STATUS[status] || (charging ? ["charging"] : ["ready"]);
      return { key: label, label: this.t(label), tone: STATUS[status]?.[1] || "info" };
    }
    if (typeof status === "string" && status.startsWith("error")) return { key: "error", label: this.t("error"), tone: "bad" };
    if (status === "unavailable" || status === "unknown" || !status) return { key: "error", label: this.t("error"), tone: "bad" };
    const [label, tone] = STATUS[status] || (charging ? ["charging", "good"] : ["ready", "info"]);
    return { key: label, label: this.t(label), tone };
  }

  connectionStatus() {
    const connection = this.state(this._config.connected);
    const connected = connection?.state;
    if (connected === "on") return "plugged";
    if (connected === "off") return "unplugged";
    const lastKnown = connection?.attributes?.last_known_connection;
    return lastKnown === "connected" ? "lastKnownConnected"
      : lastKnown === "disconnected" ? "lastKnownUnplugged" : "unknown";
  }

  goal() {
    const plan = this.state(this._config.plan)?.attributes || {};
    const details = Array.isArray(plan.goals) ? plan.goals : [];
    const summaries = Array.isArray(plan.goal_summary) ? plan.goal_summary : [];
    const detail = details.find((item) => item?.charger_id === this._config.charger_id);
    const summary = summaries.find((item) => item?.charger_id === this._config.charger_id);
    if (!detail && !summary) return null;
    const assignment = this.state(this._config.assignment);
    const assignmentId = assignment?.attributes?.wattnav_assignment_id;
    const assignmentGeneration = assignment?.attributes?.wattnav_assignment_generation;
    const matches = (item) => !item || (item.assignment_id === undefined && item.assignment_generation === undefined)
      || (assignmentId !== undefined && item.assignment_id === assignmentId
        && Number(item.assignment_generation ?? 0) === Number(assignmentGeneration ?? 0));
    const assignmentMismatch = !matches(detail) || !matches(summary);
    return { ...(detail || summary), summary, assignmentMismatch };
  }

  confirmed(goal) {
    return Boolean(goal && !goal.assignmentMismatch
      && (goal.target_pct !== undefined || goal.confirmation_basis || goal.required_kwh !== undefined || goal.status));
  }

  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    const status = this.physicalStatus();
    const assignmentState = this.state(c.assignment);
    const context = this.assignmentContext();
    const socState = this.scopedState(c.assigned_soc, context);
    const soc = numeric(socState);
    const quality = this.qualityFromState(socState);
    const targetState = this.scopedState(c.target, context);
    const targetDraft = this.draftValue(c.target, numeric(targetState) ?? "");
    const targetDraftNumber = numeric({ state: targetDraft });
    const goal = this.goal();
    const connection = this.connectionStatus();
    const controlReading = this.state(c.control_state);
    const controlState = controlReading?.state;
    const controlLabels = {
      disabled: "controlDisabled", not_configured: "controlNotConfigured",
      waiting_for_plan: "waitingForPlan", request_sent: "requestSent",
      start_observed: "startObserved", stop_observed: "stopObserved",
      feedback_unknown: "feedbackUnknown", feedback_unconfirmed: "feedbackUnconfirmed",
      feedback_mismatch: "feedbackMismatch", charger_disconnected: "chargerDisconnected",
      command_failed: "commandFailed", action_invalid: "actionInvalid",
      action_missing: "actionMissing", target_unavailable: "targetUnavailable",
    };
    const controlLabel = controlState ? this.t(controlLabels[controlState] || "unknown") : null;
    const requestedPlan = controlReading?.attributes?.desired === true ? this.t("wantedCharging")
      : controlReading?.attributes?.desired === false ? this.t("wantedIdle") : null;
    const controlMarkup = c.control_state && controlLabel
      && controlState !== "disabled"
      ? `<div class="note"><strong>${this.t("automaticControl")}: ${escapeText(controlLabel)}</strong>${requestedPlan ? `<div class="tiny muted">${escapeText(requestedPlan)}</div>` : ""}<div class="tiny muted">${this.t("observed")}: ${this.t(controlReading?.attributes?.observed === "charging" ? "charging" : controlReading?.attributes?.observed === "idle" ? "ready" : "unknown")}</div></div>`
      : "";
    const controlWarning = controlState && controlState !== "disabled"
      ? `<p class="note" role="note">${this.t("conflictWarning")}</p>` : "";
    const confirmed = this.confirmed(goal);
    const assignment = assignmentState?.attributes?.wattnav_assignment_status || this.state(c.assignment_status)?.state || "unassigned";
    const known = assignment === "known";
    const guest = assignment === "guest";
    const strategyState = this.scopedState(c.strategy, context);
    const requiredDeadline = strategyState?.state === "finish_by" ? c.deadline : null;
    const guestRequiresDeadline = guest && strategyState?.state === "finish_by";
    const knownRequiredControls = [c.target, c.strategy, requiredDeadline, c.confirm].filter(Boolean);
    const guestRequiresQuantity = guest && strategyState?.state !== "asap";
    const guestRequiredControlEntries = guest
      ? [["strategy", c.strategy], ["confirm", c.confirm], ["max_power", c.max_power]]
      : [];
    if (guestRequiresQuantity) guestRequiredControlEntries.push(["guest_mode", c.guest_mode],
      ["guest_amount", c.guest_amount]);
    if (guestRequiresDeadline) guestRequiredControlEntries.push(["deadline", c.deadline]);
    const missingControls = guestRequiredControlEntries.filter(([, entity]) => !entity || !this.state(entity));
    const mismatchedControls = guestRequiredControlEntries.filter(([, entity]) =>
      entity && this.state(entity) && !this.scopedState(entity, context));
    const contextReady = Boolean(context && context.id !== undefined && context.generation !== undefined);
    const guestScopedReady = contextReady && guestRequiredControlEntries.length > 0
      && missingControls.length === 0 && mismatchedControls.length === 0;
    const scopedReady = known
      ? Boolean(context) && knownRequiredControls.every((entity) => this.scopedState(entity, context))
      : guest && guestScopedReady;
    const assigned = !this._assignmentPending && scopedReady && (known || guest);
    const guestUnavailableReason = !guest || assigned ? null
      : this._assignmentPending || !contextReady ? "guestAssignmentUpdating"
        : missingControls.length ? "guestControlsMissing" : "guestControlsStale";
    const currentGoal = goal && !goal.assignmentMismatch && assigned ? goal : null;
    const target = targetDraftNumber ?? numeric({ state: currentGoal?.target_pct }) ?? numeric(targetState);
    const reliable = quality.key === "fresh";
    const achieved = soc !== null && target !== null && soc >= target;
    const actualPower = this.value(c.charger_power, 2);
    const planAttrs = this.state(c.plan)?.attributes || {};
    const summary = currentGoal?.summary || null;
    const currentSocBasis = summary?.soc_basis ?? currentGoal?.soc_basis;
    const goalStatus = currentGoal?.status;
    const outcome = summary?.plan_outcome || currentGoal?.plan_outcome || "unavailable";
    const goalDraftChanged = confirmed && (
      (targetDraftNumber !== null && target !== null && targetDraftNumber !== target)
      || (currentGoal?.strategy && this.state(c.strategy)?.state !== currentGoal.strategy)
      || (currentGoal?.strategy === "finish_by" && currentGoal?.departure
        && (!withinNext24Hours(currentGoal.departure)
          || this.draftValue(c.deadline, inputTime(this.state(c.deadline)?.state, this._hass))
            !== inputTime(currentGoal.departure, this._hass)))
    );
    const statusText = status.key === "error" ? `${status.label} · ${escapeText(this.state(c.charger_status)?.state || "")}` : status.label;
    const hasPlan = confirmed && summary?.planned_kwh !== undefined && summary?.planned_kwh !== null;
    const partialPlan = hasPlan && outcome === "partial";
    const completePlan = hasPlan && outcome === "complete";
    let planningMessage = "";
    if (confirmed && !hasPlan) {
      const detailedReason = new Set(["soc_unconfirmed", "connection_unconfirmed", "connection_paused", "reconfirm_connection", "assignment_changed", "confirmation_expired", "departure_passed", "charge_limit", "invalid_charger_power_limit"]).has(goalStatus);
      const reasonKey = {
        waiting_for_prices: "pricesMissing", soc_unconfirmed: "socMissing", connection_unconfirmed: "connectionMissing",
        connection_paused: "connectionPaused", reconfirm_connection: "connectionNeedsConfirm", assignment_changed: "assignmentChanged",
        confirmation_expired: "confirmationExpired", departure_passed: "departurePassed",
        charge_limit: "chargeLimit", partial: planAttrs.missing_price_slots ? "pricesMissing" : "spaceMissing",
        invalid_inputs: "inputsInvalid",
      }[detailedReason ? goalStatus : ""]
        || (planAttrs.usable_price_slots === 0 && planAttrs.missing_price_slots > 0 ? "pricesMissing" : "goalUnavailable");
      const reason = this.t(reasonKey);
      // These two messages repeat the assignment/connection confirmation
      // state already shown elsewhere in the panel and were explicitly
      // removed from the compact charger summary.
      if (outcome !== "already_satisfied" && !["reconfirm_connection", "assignment_changed"].includes(goalStatus)) {
        planningMessage = `<p class="note">${this.t(outcome === "no_allocation" ? "noAllocation" : "noPlan")}: ${escapeText(reason)}</p>`;
      }
    }
    const targetDraggable = known && (this._editing || !confirmed) && c.target;
    const battery = soc === null ? `<div class="row"><span class="muted">${this.t("unknown")}</span></div>` : `<div class="row"><strong>${escapeText(this.formatNumber(soc, 0))} %</strong></div><div class="battery${targetDraggable ? " target-draggable" : ""}" role="${targetDraggable ? "slider" : "img"}" aria-label="${targetDraggable ? this.t("targetChoices") : this.t("battery")}" ${targetDraggable ? `tabindex="0" aria-valuemin="60" aria-valuemax="100" aria-valuenow="${Math.max(60, Math.min(100, target ?? 60))}" aria-valuetext="${target !== null && ![60,70,80,90,100].includes(target) ? `${target}% ${this.t("legacyTarget")}` : `${target ?? 60}% ${this.t("target")}`}" data-target-entity="${escapeText(c.target)}"` : `aria-label="${this.t("battery")} ${soc.toFixed(0)} percent${target !== null ? `, ${this.t("target")} ${target.toFixed(0)} percent` : ""}"`}><span class="battery-fill" style="width:${Math.max(0, Math.min(100, soc))}%"></span>${target !== null ? `<span class="battery-target" style="left:${Math.max(0, Math.min(100, target))}%"></span>` : ""}</div><div class="row tiny muted">${target !== null ? `<span ${targetDraggable ? "data-target-value" : ""}>${this.t("target")} ${this.formatNumber(target, 0)}%</span>` : ""}</div>`;
    const strategyDraft = this.selectValue(c.strategy, "economic");
    const strategyField = `<label>${this.t("strategy")}<select data-select="${escapeText(c.strategy || "")}">${["economic", "finish_by", "asap"].map((value) => `<option value="${value}" ${strategyDraft === value ? "selected" : ""}>${value === "economic" ? (this._hass.locale?.language?.startsWith("sv") ? "Ekonomisk" : "Economic") : value === "finish_by" ? (this._hass.locale?.language?.startsWith("sv") ? "Klar senast" : "Finish by") : "ASAP"}</option>`).join("")}</select></label>`;
    const deadlineValue = this.draftValue(c.deadline, inputTime(this.state(c.deadline)?.state, this._hass));
    if (this._deadlinePicker?.open && (strategyDraft !== "finish_by" || this._deadlinePicker.entity !== c.deadline)) {
      this._deadlinePicker = null;
    }
    const pickerOpen = Boolean(this._deadlinePicker?.open && this._deadlinePicker.entity === c.deadline);
    const pickerValue = pickerOpen ? this._deadlinePicker.value : deadlineValue;
    const [pickerHour = "", pickerMinute = "00"] = /^\d{2}:\d{2}$/.test(pickerValue) ? pickerValue.split(":") : [];
    const minuteOptions = ["00", "15", "30", "45"];
    const timeZone = escapeText(this._hass.config?.time_zone || "UTC");
    const deadlineHint = `${timeZone} · ${this._hass.locale?.language?.toLowerCase().startsWith("sv") ? "inom 24 timmar" : "within 24 hours"}`;
    const deadlineField = strategyDraft === "finish_by" ? `<div class="deadline"><span class="deadline-label">${this.t("deadline")}</span><button class="deadline-trigger" type="button" data-action="open-deadline-picker" data-datetime="${escapeText(c.deadline || "")}" aria-label="${this.t("openTimePicker")}${deadlineValue ? `: ${escapeText(deadlineValue)}` : ""}" aria-describedby="deadline-hint" aria-expanded="${pickerOpen ? "true" : "false"}"><span class="deadline-clock" aria-hidden="true">◷</span><span class="deadline-value">${deadlineValue ? escapeText(deadlineValue) : this.t("chooseTime")}</span><span aria-hidden="true">▾</span></button><span class="tiny muted" id="deadline-hint">${deadlineHint}</span><input type="hidden" data-datetime="${escapeText(c.deadline || "")}" value="${escapeText(deadlineValue)}" />${pickerOpen ? `<section class="deadline-picker" data-deadline-picker aria-labelledby="deadline-picker-title" aria-describedby="deadline-picker-hint"><h2 id="deadline-picker-title">${this.t("timePickerTitle")}</h2><p class="tiny muted" id="deadline-picker-hint">${deadlineHint}</p><div class="deadline-time"><div class="deadline-hour"><span class="deadline-label">${this.t("hour")}</span><button type="button" data-deadline-hour-previous aria-label="${this._hass.locale?.language?.startsWith("sv") ? "Föregående timme" : "Previous hour"}">−</button><span data-deadline-hour role="spinbutton" tabindex="0" aria-label="${this.t("hour")}" aria-valuemin="0" aria-valuemax="23" aria-valuenow="${pickerHour || "0"}" aria-valuetext="${pickerHour || this.t("chooseTime")}">${pickerHour || "—"}</span><button type="button" data-deadline-hour-next aria-label="${this._hass.locale?.language?.startsWith("sv") ? "Nästa timme" : "Next hour"}">+</button></div><label>${this.t("minute")}<select data-deadline-minute aria-label="${this.t("minute")}">${minuteOptions.map((value) => `<option value="${value}" ${value === pickerMinute ? "selected" : ""}>${value}</option>`).join("")}</select></label></div><div class="actions"><button type="button" data-deadline-cancel>${this.t("cancelTime")}</button><button type="button" class="primary" data-deadline-confirm ${pickerHour && pickerMinute ? "" : "disabled"}>${this.t("useTime")}</button></div></section>` : ""}</div>` : "";
    const guestMode = this.selectValue(c.guest_mode, "energy");
    const normalTargets = [60, 70, 80, 90, 100];
    const existingTarget = numeric(targetState);
    const targetOptions = [...(existingTarget !== null && !normalTargets.includes(existingTarget) ? [existingTarget] : []), ...normalTargets];
    const targetControl = `<label>${this.t("targetChoices")}<select aria-label="${this.t("targetChoices")}" data-number="${escapeText(c.target || "")}">${targetOptions.map((value) => `<option value="${value}" ${Number(targetDraft) === value ? "selected" : ""}>${value}%${value === existingTarget && !normalTargets.includes(value) ? ` · ${this.t("legacyTarget")}` : ""}</option>`).join("")}</select></label>`;
    const guestFields = guest ? `<p class="note">${this.t(strategyDraft === "asap" ? "guestAsapHelp" : "guestNeedHelp")}</p>${strategyDraft === "asap" ? "" : `<label>${this.t("guestNeed")}<select data-select="${escapeText(c.guest_mode || "")}"><option value="energy" ${guestMode === "energy" ? "selected" : ""}>${this.t("energyMode")}</option><option value="duration" ${guestMode === "duration" ? "selected" : ""}>${this.t("durationMode")}</option></select></label><label>${this.t("amount")} (${guestMode === "duration" ? "h" : "kWh"})<input type="number" min="0.1" max="${guestMode === "duration" ? 48 : 250}" step="0.1" value="${escapeText(this.draftValue(c.guest_amount, numeric(this.state(c.guest_amount)) ?? ""))}" data-number="${escapeText(c.guest_amount || "")}" /></label>`}<label>${this.t("maxPower")} (kW)<input type="number" min="0.1" max="100" step="0.1" value="${escapeText(this.draftValue(c.max_power, numeric(this.state(c.max_power)) ?? ""))}" data-number="${escapeText(c.max_power || "")}" /></label>${strategyField}${deadlineField}` : "";
    const editFields = `${controlWarning}<div class="form">${known ? `${targetControl}${strategyField}${deadlineField}` : guestFields}</div><div class="actions"><button class="primary" data-action="confirm">${this.t("confirm")}</button>${confirmed ? `<button data-action="close">${this.t("cancel")}</button>` : ""}</div>`;
    const guestUnavailable = guestUnavailableReason
      ? `<section class="stack"><p class="note" role="status">${this.t(guestUnavailableReason)}</p><div class="actions"><button class="primary" data-action="confirm" disabled>${this.t("confirm")}</button></div></section>` : "";
    const goalTimeline = "";
    const planStatusLabel = outcome === "open_ended_asap" ? this.t("openEndedPlan")
      : partialPlan ? this.t("partialPlan") : completePlan ? this.t("completedPlan")
        : outcome === "already_satisfied" ? this.t("noNeed") : this.t("noPlan");
    const costLabel = summary?.estimated_cost_sek == null ? this.t("unknown") : `${this.formatNumber(Number(summary.estimated_cost_sek), 2)} kr`;
    const plannedLabel = summary?.planned_kwh == null ? this.t("unknown") : `${this.formatNumber(Number(summary.planned_kwh), 2)} kWh`;
    const remainingLabel = summary?.unmet_kwh == null ? this.t("unknown") : `${this.formatNumber(Number(summary.unmet_kwh), 3)} kWh`;
    const lastPlanned = summary?.last_slot_end_utc ? localDate(summary.last_slot_end_utc, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }) : null;
    const satisfaction = outcome === "already_satisfied"
      ? (guest ? this.t("guestSatisfied")
        : currentSocBasis === "reported_soc" || currentGoal?.status === "reported_soc"
          ? `${this.t("noNeedReported")} · ${this.t("achievedUnverified")}`
        : currentSocBasis === "manual_estimate"
          || currentSocBasis == null && (currentGoal?.confirmation_basis === "manual_estimate" || currentGoal?.status === "manual_estimate")
          ? this.t("noNeedManual")
          : (currentSocBasis === "measured" || currentSocBasis == null && currentGoal?.confirmation_basis === "measured")
            && currentGoal?.status === "measured" && reliable && achieved
            ? `${this.t("achievedTrusted")} · ${this.t("noFurtherNeed")}`
            : this.t("previousSatisfiedUnverified"))
      : achieved ? this.t("achievedUnverified") : "";
    const alreadySatisfiedTone = outcome === "already_satisfied" && summary?.soc_basis !== "reported_soc" ? "good" : "info";
    const planSummary = confirmed ? `<div class="stack"><div class="pill ${completePlan ? "good" : partialPlan ? "warning" : alreadySatisfiedTone}">${this.t("confirmed")}</div>${goalDraftChanged ? `<div class="note">${this.t("editing")}</div>` : ""}${planningMessage}${hasPlan ? `<div class="plan-summary"><span title="${this.t("strategy")}">${escapeText(this.strategyLabel(currentGoal?.strategy))}</span><span title="${this.t("planStatus")}">${escapeText(planStatusLabel)}</span><span title="${this.t("planned")}">${escapeText(plannedLabel)}</span>${partialPlan ? `<span title="${this.t("remaining")}">${escapeText(remainingLabel)}</span>` : ""}<span title="${this.t("cost")}">${escapeText(costLabel)}</span>${completePlan && lastPlanned ? `<span title="${this.t("finish")}">${escapeText(lastPlanned)}</span>` : partialPlan && lastPlanned ? `<span title="${this.t("lastPlanned")}">${escapeText(lastPlanned)}</span>` : ""}</div>${goalTimeline}` : ""}${satisfaction ? `<div class="note">${satisfaction}</div>` : ""}<span class="help" tabindex="0" data-help="${this.t("planOnly")}" aria-label="${this.t("planOnly")}">ⓘ</span><div class="actions"><button data-action="edit">${this.t("edit")}</button><button data-action="remove">${this.t("remove")}</button></div></div>` : editFields;
    const assignmentHelp = `<span class="help" tabindex="0" data-help="${this.t("manualAssignment")}" aria-label="${this.t("manualAssignment")}">ⓘ</span>`;
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<article class="card stack"><header class="row"><span class="title">${escapeText(c.title || "WattNav")}</span><div class="row">${assignmentHelp}${this.assignmentControl()}</div></header>${this._assignmentPending && !guest ? `<p class="note" role="status" aria-live="polite">${this.t("assignmentPending")}</p>` : ""}<div class="row"><span class="pill ${status.tone}">${escapeText(statusText)}</span><span class="muted tiny">${this.t("connected")}: ${this.t(connection)}</span></div>${controlMarkup}<div class="metrics"><div class="metric"><span class="metric-label">${this.t("power")}${this.helpTooltip(this.t("powerExplanation"), "charger-power-description")}</span><strong aria-describedby="charger-power-description">${escapeText(this.chargerValue(c.charger_power, 2))}</strong></div>${c.session_energy ? `<div class="metric"><span class="metric-label">${this.t("session")}${this.helpTooltip(this.t("sessionExplanation"), "charger-session-description")}</span><strong aria-describedby="charger-session-description">${escapeText(this.chargerValue(c.session_energy, 2))}</strong></div>` : ""}</div>${assigned ? `${known ? `<section class="stack">${battery}</section>` : ""}<section class="stack">${this._editing || !confirmed ? editFields : planSummary}</section>` : guestUnavailable}</article>`;
    this.bindControls();
    this.shadowRoot.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", async () => {
      const action = button.dataset.action;
      if (action === "open-deadline-picker") { this.openDeadlinePicker(button.dataset.datetime); return; }
      if (action === "edit") { this._editing = true; this.render(); return; }
      if (action === "close") { this._editing = false; this._drafts.clear(); this._draftAssignments.clear(); this._lastSent.clear(); this.render(); return; }
      if (action === "confirm") {
        const assignment = this.assignmentContext();
        if (!assignment || !this.assignmentContextMatches(assignment)) return;
        if (!await this.flushDrafts("[data-number],[data-datetime],[data-select]", assignment)) return;
        if (!this.assignmentContextMatches(assignment)) { this.setFeedback(this.t("assignmentChanged"), true); return; }
        if (await this.service(c.confirm, "press", {}, assignment) && this.assignmentContextMatches(assignment)) { this._editing = false; this.render(); }
        return;
      }
      if (action === "remove") {
        const assignment = this.assignmentContext();
        if (await this.service(c.remove_goal, "press", {}, assignment) && this.assignmentContextMatches(assignment)) { this._editing = false; this.render(); }
      }
    }));
  }
}

class WattNavPlannerCard extends WattNavCard {
  connectedCallback() {
    if (typeof ResizeObserver === "undefined") return;
    this._chartResizeObserver = new ResizeObserver((entries) => {
      const width = Math.round(this.clientWidth || entries[0]?.contentRect?.width || 0);
      if (width < 120 || Math.abs(width - (this._layoutWidth || 0)) < 2) return;
      this._layoutWidth = width;
      if (this._resizeFrame) cancelAnimationFrame(this._resizeFrame);
      this._resizeFrame = requestAnimationFrame(() => {
        this._resizeFrame = null;
        if (this.isConnected && this._hass) this.renderPreservingInteraction();
      });
    });
    this._chartResizeObserver.observe(this);
  }

  disconnectedCallback() {
    this._chartResizeObserver?.disconnect();
    this._chartResizeObserver = null;
    if (this._resizeFrame) cancelAnimationFrame(this._resizeFrame);
    this._resizeFrame = null;
  }

  render() {
    if (!this.shadowRoot || !this._hass) return;
    const entity = this._config.plan;
    const state = this.state(entity);
    const attrs = state?.attributes || {};
    const rows = Array.isArray(attrs.timeline) ? attrs.timeline : [];
    const width = Math.max(340, Math.round((this._layoutWidth || this.clientWidth || 370) - 30));
    const plotLeft = 72;
    const plotRight = width - 8;
    const plotWidth = plotRight - plotLeft;
    const prices = rows.map((row) => row.price_sek_kwh).filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));
    const coverage = `${prices.length}/${rows.length}`;
    const min = prices.length ? Math.min(...prices, 0) : -1;
    const max = prices.length ? Math.max(...prices, 0) : 1;
    const range = max - min || 1;
    const plotTop = 20;
    const plotBottom = 190;
    const zeroY = plotTop + (max / range) * (plotBottom - plotTop);
    const slotWidth = plotWidth / Math.max(rows.length, 1);
    const bars = rows.map((row, index) => {
      const price = row.price_sek_kwh;
      const x = plotLeft + index * slotWidth + 1;
      if (price === null || price === undefined || !Number.isFinite(Number(price))) return `<line class="slot-gap" x1="${x + slotWidth / 2}" y1="${plotTop}" x2="${x + slotWidth / 2}" y2="${plotBottom}" aria-label="${this.t("unavailable")}" />`;
      const y = plotTop + ((max - price) / range) * (plotBottom - plotTop);
      const top = Math.min(y, zeroY);
      const barHeight = Math.max(1, Math.abs(zeroY - y));
      const end = new Date(Date.parse(row.start_utc) + 15 * 60 * 1000).toISOString();
      return `<rect class="price-bar" x="${x}" y="${top}" width="${Math.max(1, slotWidth - 1)}" height="${barHeight}"><title>${escapeText(localDate(row.start_utc, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }))}–${escapeText(localDate(end, this._hass, { timeStyle: "short", timeZoneName: "short" }))}: ${escapeText(this.formatNumber(Number(price) * 100, 2))} öre/kWh</title></rect>`;
    }).join("");
    const goals = Array.isArray(attrs.goal_summary) ? attrs.goal_summary : [];
    const hasAssignmentMap = Array.isArray(this._config.assignments);
    const validGoals = goals.filter((goal) => {
      if (!hasAssignmentMap) return true;
      const mapping = this._config.assignments.find((item) => item.charger_id === goal.charger_id);
      const current = mapping && this.state(mapping.entity);
      return Boolean(current
        && goal.assignment_id === current.attributes?.wattnav_assignment_id
        && Number(goal.assignment_generation ?? 0) === Number(current.attributes?.wattnav_assignment_generation ?? 0));
    });
    const validAliases = new Set(validGoals.map((goal) => goal.alias).filter(Boolean));
    const chartRows = rows.map((row) => ({ ...row, energy_kwh_by_ev: hasAssignmentMap
      ? Object.fromEntries(Object.entries(row.energy_kwh_by_ev || {}).filter(([name]) => validAliases.has(name)))
      : (row.energy_kwh_by_ev || {}) }));
    const vehicleNames = [...new Set(chartRows.flatMap((row) => Object.keys(row.energy_kwh_by_ev || {})))].sort();
    const height = Math.max(290, 260 + vehicleNames.length * 26);
    const vehicleRows = vehicleNames.map((name, rowIndex) => {
      const y = 246 + rowIndex * 26;
      const rects = chartRows.map((row, index) => Number(row.energy_kwh_by_ev?.[name] || 0) > 0
        ? `<rect class="vehicle-slot vehicle-slot-${rowIndex % 4}" x="${plotLeft + index * slotWidth + 1}" y="${y - 11}" width="${Math.max(1, slotWidth - 1)}" height="11"><title>${escapeText(name)} · ${escapeText(localDate(row.start_utc, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }))} · ${escapeText(row.energy_kwh_by_ev[name])} kWh</title></rect>` : "").join("");
      return `${rects}<text x="3" y="${y - 1}" font-size="12" fill="currentColor"><title>${escapeText(name)}</title>${escapeText(name)}</text>`;
    }).join("");
    const yTicks = [...new Set([max, 0, min])].map((value) => {
      const y = plotTop + ((max - value) / range) * (plotBottom - plotTop);
      return `<line class="gridline" x1="${plotLeft}" y1="${y}" x2="${plotRight}" y2="${y}"/><text class="chart-label" x="2" y="${y + 4}" font-size="13" fill="currentColor">${escapeText(this.formatNumber(value * 100, 0))}</text>`;
    }).join("");
    const tickCount = Math.min(rows.length, Math.max(2, Math.floor(plotWidth / 180) + 1));
    const tickIndices = rows.length <= 1 ? [0]
      : Array.from({ length: tickCount }, (_, index) => Math.round(index * (rows.length - 1) / (tickCount - 1)))
        .filter((value, index, list) => list.indexOf(value) === index);
    const xTicks = tickIndices.map((index, tickIndex) => {
      const row = rows[index];
      if (!row) return "";
      const x = plotLeft + (index + 0.5) * slotWidth;
      const shortTime = new Intl.DateTimeFormat(this._hass.locale?.language || "en", { timeZone: this._hass.config?.time_zone || "UTC", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(row.start_utc));
      const currentDay = new Intl.DateTimeFormat("en-CA", { timeZone: this._hass.config?.time_zone || "UTC", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(row.start_utc));
      const firstDay = new Intl.DateTimeFormat("en-CA", { timeZone: this._hass.config?.time_zone || "UTC", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(rows[0].start_utc));
      const dateParts = new Intl.DateTimeFormat(this._hass.locale?.language || "en", { timeZone: this._hass.config?.time_zone || "UTC", day: "numeric", month: "numeric" }).formatToParts(new Date(row.start_utc));
      const day = dateParts.find((part) => part.type === "day")?.value || "";
      const month = dateParts.find((part) => part.type === "month")?.value || "";
      const dayLabel = currentDay !== firstDay
        ? (this._hass.locale?.language?.toLowerCase().startsWith("sv") ? `${day}/${month}` : `${month}/${day}`)
        : "";
      const anchor = tickIndex === 0 ? "start" : tickIndex === tickIndices.length - 1 ? "end" : "middle";
      const labelX = tickIndex === 0 ? plotLeft : tickIndex === tickIndices.length - 1 ? plotRight : x;
      return `<line class="tick" x1="${x}" y1="${plotBottom}" x2="${x}" y2="${plotBottom + 5}"/><text class="chart-label" x="${labelX}" y="${plotBottom + (dayLabel ? 14 : 18)}" text-anchor="${anchor}" font-size="${dayLabel ? 10 : 12}" fill="currentColor"><title>${escapeText(localDate(row.start_utc, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }))}</title>${dayLabel ? `<tspan x="${labelX}" dy="0">${escapeText(dayLabel)}</tspan><tspan x="${labelX}" dy="12">${escapeText(shortTime)}</tspan>` : escapeText(shortTime)}</text>`;
    }).join("");
    const summary = validGoals.map((goal) => {
      const currency = this._hass.locale?.language?.toLowerCase().startsWith("sv") ? "kr" : "SEK";
      const outcome = goal.plan_outcome || "unavailable";
      const finish = outcome === "complete" && goal.last_slot_end_utc
        ? `<span class="tiny muted">${this.t("finish")}: ${escapeText(localDate(goal.last_slot_end_utc, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }) || "")}</span>` : "";
      return `<div class="metric"><span class="muted tiny">${escapeText(goal.alias || this.t("sim"))}</span><strong>${escapeText(outcome === "partial" ? this.t("partialPlan") : outcome === "complete" ? this.t("completedPlan") : outcome === "already_satisfied" ? this.t("noNeed") : this.t("noPlan"))}</strong><span>${escapeText(goal.planned_kwh == null ? this.t("unknown") : `${this.formatNumber(Number(goal.planned_kwh), 2)} kWh`)} · ${escapeText(goal.estimated_cost_sek == null ? this.t("unknown") : `${this.formatNumber(Number(goal.estimated_cost_sek), 2)} ${currency}`)}</span>${finish}</div>`;
    }).join("");
    const basis = attrs.price_basis === "marginal_buy" ? this.t("basisBuy") : attrs.price_basis === "spot_only" ? this.t("basisSpot") : this.t("unknown");
    const knownPriceValues = rows.map((row) => row.price_sek_kwh).filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));
    const rangeLabel = knownPriceValues.length ? `${this.formatNumber(Math.min(...knownPriceValues) * 100)}–${this.formatNumber(Math.max(...knownPriceValues) * 100)} öre/kWh` : this.t("unknown");
    const table = rows.map((row) => {
      const start = Date.parse(row.start_utc);
      const end = Number.isFinite(start) ? new Date(start + 15 * 60 * 1000).toISOString() : null;
      const interval = `${localDate(row.start_utc, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown")} – ${localDate(end, this._hass, { dateStyle: "short", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown")}`;
      return `<tr><td>${escapeText(interval)}</td><td>${row.price_sek_kwh === null || row.price_sek_kwh === undefined ? this.t("unavailable") : `${this.formatNumber(Number(row.price_sek_kwh) * 100, 2)} öre/kWh`}</td><td>${escapeText(vehicleNames.map((name) => row.energy_kwh_by_ev?.[name] ? `${name}: ${row.energy_kwh_by_ev[name]} kWh` : "").filter(Boolean).join(" · ") || "—")}</td></tr>`;
    }).join("");
    const budgetState = this.state(this._config.budget);
    const horizonState = this.state(this._config.horizon);
    const horizonOptions = Array.isArray(horizonState?.attributes?.options) ? horizonState.attributes.options : ["24", "48"];
    const localClock = this._hass.config?.time_zone || "UTC";
    const chartDescription = `${this.t("chartDescription")} ${localClock}.`;
    const transitionNote = hasAssignmentMap && validGoals.length < goals.length
      ? `<p class="note">${this.t("assignmentNeedsConfirm")}</p>` : "";
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${this.t("timeline")}</strong><span class="pill info">${this.t("sim")}</span></header><div class="metrics"><div class="metric"><strong title="${this.t("planStatus")}">${escapeText(this.planStatus(state?.state))}</strong></div><div class="metric"><strong title="${this.t("price")}">${escapeText(basis)}</strong></div><div class="metric"><strong title="${this.t("priceRange")}">${escapeText(rangeLabel)}</strong></div><div class="metric"><strong title="${this.t("priceCoverage")}">${escapeText(coverage)} ${this.t("quarter")}</strong></div>${this._config.budget ? `<label class="metric"><span class="muted tiny">${this.t("cap")}</span><input type="number" value="${escapeText(this.draftValue(this._config.budget, numeric(budgetState) ?? ""))}" min="${budgetState?.attributes?.min ?? 0.1}" max="${budgetState?.attributes?.max ?? 100}" step="${budgetState?.attributes?.step ?? 0.1}" data-number="${escapeText(this._config.budget)}" /></label>` : ""}${this._config.horizon ? `<label class="metric"><span class="muted tiny">${this.t("horizon")}</span><select data-select="${escapeText(this._config.horizon)}">${horizonOptions.map((option) => `<option value="${escapeText(option)}" ${String(option) === String(this.selectValue(this._config.horizon, horizonState?.state)) ? "selected" : ""}>${escapeText(option)} h</option>`).join("")}</select></label>` : ""}</div><div class="tiny muted" role="group" aria-label="${this.t("chartLegend")}">${this.t("chartPrice")} · ${this.t("chartPlanned")} · ${this.t("chartGap")}</div><p class="note" id="chart-description">${escapeText(chartDescription)}</p><svg class="chart chart-large" viewBox="0 0 ${width} ${height}" role="img" aria-describedby="chart-description" aria-label="${this.t("timeline")}; ${this.t("price")}: ${escapeText(basis)}"><line class="axis" x1="${plotLeft}" y1="${zeroY}" x2="${plotRight}" y2="${zeroY}" />${yTicks}${bars}${xTicks}${vehicleRows}</svg>${transitionNote}${summary ? `<div class="metrics">${summary}</div>` : ""}<details><summary>${this.t("details")}</summary><div class="table-wrap"><table><thead><tr><th>${this.t("quarter")}</th><th>${this.t("price")}</th><th>${this.t("energy")}</th></tr></thead><tbody>${table}</tbody></table></div></details></section>`;
    this.bindControls();
  }
}

class WattNavProfileCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    if (c.profile_kind === "guest") {
      this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${escapeText(c.title || this.t("guest"))}</strong></header><p class="muted">${this.t("guestProfileNote")}</p></section>`;
      return;
    }
    const assignment = this.state(c.assignment)?.attributes?.wattnav_assignment_status || this.state(c.assignment_status)?.state || "unassigned";
    const context = this.assignmentContext();
    const ready = !this._assignmentPending && Boolean(context) && fieldsReady(this, c, context);
    const fields = [
      ["capacity", "capacity", "kWh"], ["max_power", "maxPower", "kW"],
      ["efficiency", "efficiency", "%"], ["manual_soc", "manualSoc", "%"],
    ].filter(([key]) => c[key]);
    const numberInput = (entity) => {
      const state = this.scopedState(entity, context);
      return `<input type="number" min="${state?.attributes?.min ?? ""}" max="${state?.attributes?.max ?? ""}" step="${state?.attributes?.step ?? "any"}" value="${escapeText(this.draftValue(entity, numeric(state) ?? ""))}" data-number="${escapeText(entity)}" />`;
    };
    const profile = assignment === "known" && ready ? `<div class="form">${fields.map(([key, label, unit]) => `<label>${this.t(label)}<span class="unit-input">${numberInput(c[key])}<span class="muted tiny">${unit}</span></span></label>`).join("")}</div><div class="actions"><button data-action="save">${this.t("saveProfile")}</button></div>` : `<p class="muted" role="status">${assignment === "guest" ? this.t("guest") : assignment === "known" || this._assignmentPending ? this.t("assignmentPending") : this.t("none")}</p>`;
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${escapeText(c.title || "WattNav")}</strong></header>${profile}</section>`;
    this.bindControls();
    this.shadowRoot.querySelectorAll("[data-action=save]").forEach((button) => button.addEventListener("click", async () => {
      if (this._assignmentPending) return;
      const assignment = this.assignmentContext();
      if (!assignment || !this.assignmentContextMatches(assignment)) return;
      if (await this.flushDrafts("[data-number]", assignment)
          && this.assignmentContextMatches(assignment)) {
        await this.service(c.save_profile, "press", {}, assignment);
      }
    }));
  }
}

function fieldsReady(card, config, context) {
  return ["capacity", "max_power", "efficiency", "manual_soc"].filter((key) => config[key])
    .every((key) => card.scopedState(config[key], context));
}

class WattNavLastvaktCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    const phaseRows = [["L1", c.current_l1], ["L2", c.current_l2], ["L3", c.current_l3]].filter(([, id]) => id);
    const powerRows = [["importPower", c.import_kw], ["export", c.export_kw]].filter(([, id]) => id);
    const phases = phaseRows.map(([name, id]) => {
      const value = numeric(this.state(id));
      const width = phaseBarWidth(value);
      const scale = ` / ${PHASE_DISPLAY_SCALE_A} A`;
      return `<div class="phase"><span class="phase-label">${name}</span><div class="track" role="img" aria-label="${name}: ${escapeText(this.value(id, 1))}${scale}"><i style="width:${width}%"></i></div><strong>${escapeText(this.value(id, 1))}</strong></div>`;
    }).join("");
    const powerMetrics = powerRows.map(([label, id]) => {
      return `<div class="metric"><span class="metric-label">${this.t(label)}</span><strong>${escapeText(this.value(id, 2))}</strong></div>`;
    }).join("");
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${this.t("load")}</strong></header>${phases ? `<div class="phase-heading"><h3 class="subhead">${this.t("phases")}</h3><span class="tiny muted">${this.t("phaseScaleValue")}${this.helpTooltip(this.t("phaseScale"), "lastvakt-phase-scale-description")}</span></div>${phases}` : ""}<div class="metrics">${powerMetrics}${c.max_current_a ? `<div class="metric"><span class="metric-label">${this.t("reportedLimit")}</span><strong>${escapeText(this.value(c.max_current_a, 1))}</strong></div>` : ""}</div></section>`;
  }
}

class WattNavDiagnosticsCard extends WattNavCard {
  diagnosticReason(value) {
    const keys = {
      source_missing: "reasonSourceMissing", observed: "reasonObserved",
      source_unavailable: "reasonSourceUnavailable",
      unavailable: "reasonSourceUnavailable", unknown: "reasonSourceUnavailable",
      source_mismatch: "reasonSourceMismatch", invalid_timestamp: "reasonInvalidTimestamp",
      invalid_value_or_unit: "reasonInvalidValue", stale: "reasonStale",
      explicit_disconnect: "reasonExplicitDisconnect", charger_offline: "reasonChargerOffline",
      connection_confirmed: "reasonConnectionConfirmed", charger_waiting: "reasonChargerWaiting",
      insufficient_connection_evidence: "reasonInsufficientEvidence",
      snapshot_missing: "reasonSnapshotMissing",
      source_changed: "reasonSourceChanged",
    };
    return keys[value] ? this.t(keys[value]) : this.t("reasonUnknown");
  }

  diagnosticState(value) {
    const keys = { connected: "plugged", disconnected: "unplugged", unknown: "unknown", not_observed: "missing" };
    return keys[value] ? this.t(keys[value]) : this.diagnosticQuality(value);
  }

  diagnosticAttributeLabel(key) {
    const labels = {
      reason: "diagnosisReason", source_entities: "sourceEntities", source_reasons: "sourceReasons",
      source_observed_at: "sourceObservationTimes", last_transition: "lastTransition",
      last_known_connection: "lastKnownConnection",
      last_known_connection_observed_at: "lastKnownConnectionObservationTimes",
      from_state: "fromState", to_state: "toState", changed_at: "transitionTime",
      previous_status: "previousStatus", current_status: "currentStatus",
      retention: "retention",
    };
    return labels[key] ? this.t(labels[key]) : key;
  }

  diagnosticAttributeValue(key, value) {
    if (key === "reason") return this.diagnosticReason(value);
    if (key === "retention" && value === "runtime_only") return this.t("runtimeOnly");
    if (["charger_status", "previous_status", "current_status"].includes(key)) return this.diagnosticQuality(value);
    if (["source_entities", "source_reasons"].includes(key) && value && typeof value === "object") {
      return Object.entries(value).map(([source, detail]) => `${source}: ${key === "source_reasons" ? this.diagnosticReason(detail) : detail}`).map(escapeText).join(" · ");
    }
    if (key === "source_observed_at" && value && typeof value === "object") {
      return Object.entries(value).map(([source, time]) => `${source}: ${localDate(time, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown")}`).join(" · ");
    }
    if (key === "last_known_connection") return this.diagnosticState(value);
    if (key === "last_known_connection_observed_at" && value && typeof value === "object") {
      return Object.entries(value).map(([source, time]) => `${source}: ${localDate(time, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown")}`).join(" · ");
    }
    if (key === "last_transition" && value && typeof value === "object") {
      const sourceChange = value.source_changed ? ` · ${this.t("reasonSourceChanged")}` : "";
      return `${this.diagnosticState(value.from_state)} → ${this.diagnosticState(value.to_state)} · ${this.diagnosticReason(value.reason)}${sourceChange} · ${localDate(value.changed_at, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown")}`;
    }
    if (["from_state", "to_state"].includes(key)) return this.diagnosticState(value);
    if (["changed_at"].includes(key)) return localDate(value, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown");
    return escapeText(typeof value === "object" ? JSON.stringify(value) : value);
  }

  render() {
    if (!this.shadowRoot || !this._hass) return;
    const items = this._config.items || [];
    const groups = new Map();
    for (const item of items) {
      const group = item.group || (item.plan ? "planning" : "boxes");
      if (!groups.has(group)) groups.set(group, []);
      groups.get(group).push(item);
    }
    const groupLabels = { planning: "groupPlanning", load: "groupLoad", boxes: "groupBoxes", vehicles: "groupVehicles" };
    const renderedGroups = [...groups].map(([group, entries]) => {
      const rows = entries.map((item) => {
      const state = this.state(item.entity);
      const attrs = state?.attributes || {};
      const quality = attrs.data_quality || state?.state || this.t("unknown");
      const dates = [
        ["measured_at", attrs.measured_at], ["observed", attrs.ha_observed_at || attrs.observed_at],
        ["checked", attrs.checked_at || (state?.attributes?.device_class === "timestamp" ? state.state : null)],
      ].filter(([, value]) => value && value !== state?.state).map(([label, value]) => `<span class="tiny muted">${this.t(label === "measured_at" ? "measured" : label)}: ${escapeText(localDate(value, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown"))}</span>`).join("");
      const priceBasis = attrs.price_basis === "marginal_buy" ? this.t("basisBuy") : attrs.price_basis === "spot_only" ? this.t("basisSpot") : this.t("unknown");
      const price = item.plan && attrs.price_summary ? `<span class="tiny muted">${this.t("priceRange")}: ${attrs.price_summary.spot_min_sek_kwh == null ? this.t("unknown") : `${this.formatNumber(Number(attrs.price_summary.spot_min_sek_kwh) * 100)}–${this.formatNumber(Number(attrs.price_summary.spot_max_sek_kwh) * 100)} öre/kWh`} · ${escapeText(priceBasis)}</span>` : "";
      const details = state ? `<details><summary>${this.t("technicalDetails")}</summary><div class="table-wrap"><table><tbody><tr><th>${this.t("source")}</th><td>${escapeText(item.entity)}</td></tr><tr><th>${this.t("status")}</th><td>${escapeText(this.diagnosticQuality(state.state))}</td></tr>${Object.entries(attrs).filter(([key]) => !item.plan || !["timeline", "goal_summary", "goals"].includes(key)).map(([key, value]) => `<tr><th>${escapeText(this.diagnosticAttributeLabel(key))}</th><td>${this.diagnosticAttributeValue(key, value)}</td></tr>`).join("")}</tbody></table></div></details>` : "";
      return `<div class="metric"><span class="muted tiny">${escapeText(item.name || this.t("source"))}</span><strong>${escapeText(this.diagnosticQuality(quality))}</strong>${dates}${price}${details}</div>`;
      }).join("");
      const label = groupLabels[group] || "groupBoxes";
      return `<details class="diagnostic-group" open><summary>${this.t(label)}</summary><div class="metrics">${rows}</div></details>`;
    }).join("");
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><strong class="title">${this.t("diagnostics")}</strong>${renderedGroups || `<span class="muted">${this.t("unknown")}</span>`}</section>`;
  }
}

const CARD_TYPES = [
  ["wattnav-overview-card", WattNavOverviewCard], ["wattnav-charger-card", WattNavChargerCard],
  ["wattnav-planner-card", WattNavPlannerCard], ["wattnav-profile-card", WattNavProfileCard],
  ["wattnav-lastvakt-card", WattNavLastvaktCard], ["wattnav-diagnostics-card", WattNavDiagnosticsCard],
];
for (const [tag, card] of CARD_TYPES) {
  if (!customElements.get(tag)) customElements.define(tag, card);
}
window.customCards = window.customCards || [];
for (const [type, name] of [
  ["wattnav-overview-card", "WattNav energy overview"], ["wattnav-charger-card", "WattNav charger"],
  ["wattnav-planner-card", "WattNav simulated plan"], ["wattnav-profile-card", "WattNav vehicle profile"],
  ["wattnav-lastvakt-card", "WattNav load monitor"], ["wattnav-diagnostics-card", "WattNav diagnostics"],
]) {
  if (!window.customCards.some((item) => item.type === `custom:${type}`)) window.customCards.push({ type: `custom:${type}`, name, preview: true, description: "Packaged WattNav dashboard card" });
}
