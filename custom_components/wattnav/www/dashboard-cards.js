/* Packaged WattNav-only Lovelace cards. All displayed values come from HA state. */
const TEXT = {
  sv: {
    status: "Status", connected: "Anslutning", power: "Faktisk laddeffekt",
    current: "Rapporterad laddström", session: "Sessionsenergi", battery: "Batteri",
    target: "Mål", strategy: "Strategi", deadline: "Klar senast", confirm: "Bekräfta laddmål",
    edit: "Ändra mål", remove: "Ta bort mål", cancel: "Stäng", confirmed: "Laddmål bekräftat",
    sim: "Simulerad plan", noPlan: "Ingen genomförbar plan", noGoal: "Inget bekräftat laddmål",
    planStatus: "Planstatus", planned: "Planerad AC-energi", cost: "Beräknad kostnad",
    finish: "Beräknad färdigtid", quality: "Datakvalitet", fresh: "Aktuell",
    estimate: "Manuellt uppskattad", unknown: "Okänd", stale: "Inaktuell",
    ambiguous: "Tvetydig", invalid: "Ogiltig mättid", none: "Ej tilldelad",
    vehicle: "Välj fordon", guest: "Gästbil / okänd", import: "Nätimport",
    evPower: "Faktisk total laddeffekt", coverage: "Pristäckning", cap: "Simulerad effektgräns",
    horizon: "Planeringshorisont", error: "Fel / otillgänglig", unplugged: "Urkopplad",
    plugged: "Inkopplad", auth: "Väntar på behörighet", scheduled: "Väntar på schemalagd laddning",
    paused: "Pausad", charging: "Aktiv laddning", waiting: "Väntar", ready: "Ansluten, ej laddning",
    achieved: "Rapporterad SOC har nått eller passerat målet",
    achievedTrusted: "Målet uppnått enligt tillförlitlig SOC",
    noFurtherNeed: "Inget ytterligare beräknat laddbehov", planOnly: "Planvärden är simulerade; faktisk laddning visas separat.",
    planMissing: "Planering saknas", pricesMissing: "Användbara elpriser saknas",
    socMissing: "SOC saknas eller är otillgänglig", capacityMissing: "Batterikapacitet saknas",
    spaceMissing: "Otillräckligt planeringsutrymme", goalUnavailable: "Underlaget räcker inte för en plan",
    editing: "Ändringar är ännu inte bekräftade", saveProfile: "Spara fordonsprofil",
    capacity: "Användbar batterikapacitet", maxPower: "Antagen maximal AC-laddeffekt",
    efficiency: "AC-laddverkningsgrad", manualSoc: "Manuellt bekräftad SOC",
    chargerLimit: "Laddboxens simuleringsgräns", capWarning: "100 kW är en simuleringsgräns, inte en uppgift om fysisk kapacitet.",
    load: "Lastvakt", phases: "Fasströmmar", reportedLimit: "Rapporterad max kontinuerlig ström",
    export: "Export", importPower: "Import", qualityLabel: "Källkvalitet", timeline: "Simulerad laddplan och kvartpriser",
    basisSpot: "Spotpris", basisBuy: "Marginalt inköpspris", price: "Pris (öre/kWh)",
    unavailable: "Lucka · pris ej tillgängligt", quarter: "Kvart", energy: "Planerad energi",
    details: "Kvartstabell", source: "Källa", measured: "Källans mättid", observed: "HA-observation",
    checked: "Senaste källkontroll", priceRange: "Prisintervall", diagnostics: "Diagnostik",
    manualAssignment: "Tilldelningen är manuell – inte fysisk identifiering av bilen.",
    connectionMissing: "Fysisk anslutning är inte bekräftad", connectionNeedsConfirm: "Anslutningen behöver bekräftas igen",
    assignmentChanged: "Biltilldelningen har ändrats", confirmationExpired: "Laddmålets bekräftelse har löpt ut",
    departurePassed: "Färdtiden har passerat", chargeLimit: "Målet överskrider rapporterad fordonsgräns",
    inputsInvalid: "Planeringsunderlaget är ogiltigt",
    energyMode: "Energi", durationMode: "Varaktighet", amount: "Mängd", maxPowerLabel: "Maxeffekt",
  },
  en: {
    status: "Status", connected: "Connection", power: "Actual charging power",
    current: "Reported charging current", session: "Session energy", battery: "Battery",
    target: "Target", strategy: "Strategy", deadline: "Ready by", confirm: "Confirm charge goal",
    edit: "Edit goal", remove: "Remove goal", cancel: "Close", confirmed: "Charge goal confirmed",
    sim: "Simulated plan", noPlan: "No feasible plan", noGoal: "No confirmed charge goal",
    planStatus: "Plan status", planned: "Planned AC energy", cost: "Estimated cost",
    finish: "Estimated finish", quality: "Data quality", fresh: "Current",
    estimate: "Manual estimate", unknown: "Unknown", stale: "Stale",
    ambiguous: "Ambiguous", invalid: "Invalid measurement time", none: "Unassigned",
    vehicle: "Choose vehicle", guest: "Guest / unknown", import: "Grid import",
    evPower: "Actual total charging power", coverage: "Price coverage", cap: "Simulated power limit",
    horizon: "Planning horizon", error: "Error / unavailable", unplugged: "Unplugged",
    plugged: "Connected", auth: "Waiting for authorization", scheduled: "Waiting for scheduled charging",
    paused: "Paused", charging: "Charging", waiting: "Waiting", ready: "Connected, not charging",
    achieved: "Reported SOC has reached or exceeded the target",
    achievedTrusted: "Target reached according to reliable SOC",
    noFurtherNeed: "No additional calculated charging need", planOnly: "Plan values are simulated; actual charging is shown separately.",
    planMissing: "Planning unavailable", pricesMissing: "No usable electricity prices",
    socMissing: "SOC missing or unavailable", capacityMissing: "Battery capacity unavailable",
    spaceMissing: "Insufficient planning space", goalUnavailable: "Inputs are insufficient for a plan",
    editing: "Changes are not confirmed yet", saveProfile: "Save vehicle profile",
    capacity: "Usable battery capacity", maxPower: "Assumed maximum AC charging power",
    efficiency: "AC charging efficiency", manualSoc: "Manually confirmed SOC",
    chargerLimit: "Charger simulation limit", capWarning: "100 kW is a simulation limit, not a physical-capacity claim.",
    load: "Load monitor", phases: "Phase currents", reportedLimit: "Reported maximum continuous current",
    export: "Export", importPower: "Import", qualityLabel: "Source quality", timeline: "Simulated charging plan and quarter prices",
    basisSpot: "Spot price", basisBuy: "Marginal buy price", price: "Price (öre/kWh)",
    unavailable: "Gap · price unavailable", quarter: "Quarter", energy: "Planned energy",
    details: "Quarter table", source: "Source", measured: "Source measurement time", observed: "HA observation",
    checked: "Latest source check", priceRange: "Price range", diagnostics: "Diagnostics",
    manualAssignment: "Assignment is manual—not physical vehicle identification.",
    connectionMissing: "Physical connection is not confirmed", connectionNeedsConfirm: "Connection needs confirmation again",
    assignmentChanged: "Vehicle assignment has changed", confirmationExpired: "Charge-goal confirmation has expired",
    departurePassed: "Departure time has passed", chargeLimit: "Target exceeds reported vehicle limit",
    inputsInvalid: "Planning inputs are invalid",
    energyMode: "Energy", durationMode: "Duration", amount: "Amount", maxPowerLabel: "Max power",
  },
};

const QUALITY = {
  fresh: "fresh", measured: "fresh", manual_estimate: "estimate", estimated_timestamp: "estimate",
  stale: "stale", ambiguous: "ambiguous", invalid_timestamp: "invalid", unknown_timestamp: "unknown", missing: "unknown",
};

const STATUS = {
  disconnected: ["unplugged", "muted"], awaiting_authorization: ["auth", "warning"],
  awaiting_authentication: ["auth", "warning"], awaiting_scheduled_start: ["scheduled", "warning"],
  awaiting_smart_start: ["waiting", "warning"], awaiting_start: ["waiting", "warning"],
  awaiting_load_balancing: ["waiting", "warning"], paused_due_to_equalizer: ["paused", "warning"],
  charging: ["charging", "good"], ready_to_charge: ["ready", "info"], completed: ["ready", "info"],
  error: ["error", "bad"], offline: ["error", "bad"], authenticating: ["waiting", "warning"],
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

class WattNavCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._editing = false;
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("WattNav card configuration is required");
    this._config = config;
    this.render();
  }

  set hass(value) {
    this._hass = value;
    this.render();
  }

  get hass() { return this._hass; }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  t(key) {
    return (TEXT[this._hass?.locale?.language?.toLowerCase().startsWith("sv") ? "sv" : "en"] || TEXT.en)[key] || key;
  }

  state(entity) { return entity ? this._hass?.states?.[entity] : null; }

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
    const key = QUALITY[value] || "unknown";
    return { key, label: this.t(key === "fresh" ? "fresh" : key === "estimate" ? "estimate" : key) };
  }

  diagnosticQuality(value) {
    const text = this._hass?.locale?.language?.toLowerCase().startsWith("sv");
    const labels = text
      ? { fresh: "Aktuell", observed: "Observerad", manual_estimate: "Manuellt uppskattad", estimated_timestamp: "Uppskattad mättid", stale: "Inaktuell", ambiguous: "Tvetydig", invalid_timestamp: "Ogiltig mättid", unknown_timestamp: "Okänd mättid", unavailable: "Otillgänglig", offline: "Frånkopplad", missing: "Saknas" }
      : { fresh: "Current", observed: "Observed", manual_estimate: "Manual estimate", estimated_timestamp: "Estimated time", stale: "Stale", ambiguous: "Ambiguous", invalid_timestamp: "Invalid measurement time", unknown_timestamp: "Unknown measurement time", unavailable: "Unavailable", offline: "Offline", missing: "Missing" };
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

  async service(entity, service, data = {}) {
    if (!entity || !this._hass?.states?.[entity]) return;
    // The strategy supplies only registry-resolved WattNav entities. Recheck
    // platform metadata so edited card YAML cannot redirect a local action.
    if (this._hass.entities?.[entity]?.platform !== "wattnav") return;
    const domain = entity.split(".")[0];
    const permitted = {
      select: new Set(["select_option"]), number: new Set(["set_value"]),
      datetime: new Set(["set_value"]), button: new Set(["press"]),
    };
    if (!permitted[domain]?.has(service)) return;
    await this._hass.callService(domain, service, { entity_id: entity, ...data });
  }

  assignmentControl() {
    const entity = this._config.assignment;
    const state = this.state(entity);
    if (!state || this._hass.entities?.[entity]?.platform !== "wattnav") return "";
    const current = state.state;
    const options = Array.isArray(state.attributes?.options) ? state.attributes.options : [];
      return `<select class="assignment" aria-label="${this.t("vehicle")}" data-select="${escapeText(entity)}"><option value="" disabled ${options.includes(current) ? "" : "selected"}>${this.t("vehicle")}</option>${options.map((option) => `<option value="${escapeText(option)}" ${option === current ? "selected" : ""}>${escapeText(option)}</option>`).join("")}</select>`;
  }

  addBaseStyles() {
    return `<style>
      :host{display:block;color:var(--primary-text-color);font:inherit;--wn-border:var(--divider-color,#8886);--wn-surface:var(--ha-card-background,var(--card-background-color,#fff));--wn-muted:var(--secondary-text-color,#666);--wn-accent:var(--primary-color,#03a9f4);--wn-ok:var(--success-color,#2e7d32);--wn-warn:var(--warning-color,#edb300);--wn-bad:var(--error-color,#c62828)}
      *{box-sizing:border-box}.card{background:var(--wn-surface);border:1px solid var(--wn-border);border-radius:var(--ha-card-border-radius,12px);padding:14px;min-width:0}.row{display:flex;align-items:center;justify-content:space-between;gap:10px;min-width:0}.stack{display:grid;gap:12px}.muted{color:var(--wn-muted)}.tiny{font-size:.82em}.title{font-size:1.04em;font-weight:600;min-width:0;overflow-wrap:anywhere}.subhead{font-size:.9em;font-weight:600;margin:0}.pill{display:inline-flex;align-items:center;gap:6px;border-radius:20px;padding:3px 9px;border:1px solid var(--wn-border);font-size:.83em;line-height:1.25}.pill:before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}.good{color:var(--wn-ok)}.warning{color:var(--wn-warn)}.bad{color:var(--wn-bad)}.info{color:var(--wn-accent)}.muted{color:var(--wn-muted)}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px}.metric{border:1px solid var(--wn-border);border-radius:9px;padding:9px;min-width:0}.metric strong{display:block;margin-top:3px;overflow-wrap:anywhere}.actions{display:flex;flex-wrap:wrap;gap:8px}button,select,input{font:inherit;color:inherit}button{border:1px solid var(--wn-border);border-radius:8px;padding:7px 10px;background:var(--secondary-background-color,var(--wn-surface));cursor:pointer;min-height:36px}button.primary{background:var(--primary-color,var(--wn-accent));color:var(--text-primary-color,#fff);border-color:transparent}button:focus-visible,button:focus,select:focus-visible,select:focus,input:focus-visible,input:focus,summary:focus-visible,summary:focus{outline:2px solid var(--wn-accent);outline-offset:2px}select,input{background:var(--wn-surface);border:1px solid var(--wn-border);border-radius:7px;padding:7px;min-width:0;max-width:100%}.assignment{flex:0 1 54%;min-width:120px;text-overflow:ellipsis}label{display:grid;gap:4px;font-size:.88em}.battery{position:relative;height:14px;border:1px solid var(--wn-border);border-radius:8px;background:var(--secondary-background-color,#8882);overflow:visible}.battery-fill{height:100%;border-radius:8px;background:var(--wn-accent)}.battery-target{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--primary-text-color);z-index:1}.battery-target:after{content:"";position:absolute;left:-3px;top:-2px;border-left:4px solid transparent;border-right:4px solid transparent;border-top:5px solid var(--primary-text-color)}.quality{font-size:.78em}.form{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(140px,100%),1fr));gap:10px}.note{border-left:3px solid var(--wn-accent);padding:6px 9px;color:var(--wn-muted);font-size:.88em}.chart{width:100%;height:auto;display:block}.axis{stroke:var(--wn-border);stroke-width:1}.price-bar{fill:var(--primary-color,var(--wn-accent));opacity:.78}.slot-gap{stroke:var(--wn-muted);stroke-width:1;stroke-dasharray:3 3}.vehicle-slot{fill:var(--wn-accent);opacity:.85}.phase{display:grid;grid-template-columns:30px minmax(40px,1fr) auto;gap:8px;align-items:center}.track{height:8px;background:var(--secondary-background-color,#8882);border-radius:8px;overflow:hidden}.track>i{display:block;height:100%;background:var(--wn-accent)}details{border-top:1px solid var(--wn-border);padding-top:8px}summary{cursor:pointer;font-weight:600}table{width:100%;border-collapse:collapse;font-size:.82em}td,th{text-align:left;padding:5px 3px;border-bottom:1px solid var(--wn-border)}.table-wrap{overflow:auto;max-height:300px}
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
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card metrics" aria-label="WattNav energy overview">${rows.map(([label, entity, precision]) => `<div class="metric"><span class="muted tiny">${this.t(label)}</span><strong>${escapeText(label === "planStatus" ? this.planStatus(this.state(entity)?.state) : `${this.value(entity, precision)}${label === "horizon" ? " h" : ""}`)}</strong></div>`).join("")}</section>`;
  }
}

class WattNavChargerCard extends WattNavCard {
  physicalStatus() {
    const status = this.state(this._config.charger_status)?.state;
    const connected = this.state(this._config.connected)?.state;
    const charging = connected === "on" && status === "charging";
    if (connected === "off" || status === "disconnected") return { key: "unplugged", label: this.t("unplugged"), tone: "muted" };
    if (status === "unavailable" || status === "unknown" || !status) return { key: "error", label: this.t("error"), tone: "bad" };
    const [label, tone] = STATUS[status] || (charging ? ["charging", "good"] : ["ready", "info"]);
    return { key: label, label: this.t(label), tone };
  }

  goal() {
    const plan = this.state(this._config.plan)?.attributes || {};
    const goals = Array.isArray(plan.goal_summary) && plan.goal_summary.length ? plan.goal_summary : plan.goals || [];
    return Array.isArray(goals) ? goals.find((item) => item?.charger_id === this._config.charger_id) : null;
  }

  confirmed(goal) {
    return Boolean(goal && (goal.target_pct !== undefined || goal.confirmation_basis || goal.required_kwh !== undefined || goal.status));
  }

  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    const status = this.physicalStatus();
    const connectedState = this.state(c.connected)?.state;
    const socState = this.state(c.assigned_soc);
    const soc = numeric(socState);
    const quality = this.quality(c.assigned_soc);
    const targetState = this.state(c.target);
    const targetDraft = numeric(targetState);
    const goal = this.goal();
    const confirmed = this.confirmed(goal);
    const assignment = this.state(c.assignment_status)?.state || "unassigned";
    const assigned = assignment === "known" || assignment === "guest";
    const known = assignment === "known";
    const guest = assignment === "guest";
    const target = numeric({ state: goal?.target_pct }) ?? targetDraft;
    const reliable = quality.key === "fresh";
    const achieved = soc !== null && target !== null && soc >= target;
    const actualPower = this.value(c.charger_power, 2);
    const planState = this.state(c.plan)?.state;
    const planAttrs = this.state(c.plan)?.attributes || {};
    const summary = goal?.goal_summary || goal;
    const goalDraftChanged = confirmed && (
      (targetDraft !== null && target !== null && targetDraft !== target)
      || (goal?.strategy && this.state(c.strategy)?.state !== goal.strategy)
      || (goal?.departure && inputDateTime(this.state(c.deadline)?.state, this._hass) !== String(goal.departure).slice(0, 16))
    );
    const statusText = status.key === "error" ? `${status.label} · ${escapeText(this.state(c.charger_status)?.state || "")}` : status.label;
    const hasPlan = confirmed && (summary?.planned_kwh !== undefined && summary?.planned_kwh !== null);
    let planningMessage = "";
    if (confirmed && !hasPlan) {
      const detailedReason = new Set(["soc_unconfirmed", "connection_unconfirmed", "reconfirm_connection", "assignment_changed", "confirmation_expired", "departure_passed", "charge_limit"]).has(goal?.status);
      const state = detailedReason ? goal.status : planState;
      const reasonKey = {
        waiting_for_prices: "pricesMissing", soc_unconfirmed: "socMissing", connection_unconfirmed: "connectionMissing",
        reconfirm_connection: "connectionNeedsConfirm", assignment_changed: "assignmentChanged",
        confirmation_expired: "confirmationExpired", departure_passed: "departurePassed",
        charge_limit: "chargeLimit", partial: planAttrs.missing_price_slots ? "pricesMissing" : "spaceMissing",
        invalid_inputs: "inputsInvalid",
      }[state] || (planAttrs.missing_price_slots ? "pricesMissing" : "goalUnavailable");
      const reason = this.t(reasonKey);
      planningMessage = `<p class="note">${this.t("noPlan")}: ${escapeText(reason)}</p>`;
    }
    const battery = soc === null ? `<div class="row"><span class="muted">${this.t("unknown")}</span><span class="quality muted">${this.t("quality")}: ${escapeText(quality.label)}</span></div>` : `<div class="row"><strong>${escapeText(this.value(c.assigned_soc, 0))}</strong><span class="quality muted">${escapeText(quality.label)}</span></div><div class="battery" role="img" aria-label="${this.t("battery")} ${soc.toFixed(0)} percent${target !== null ? `, ${this.t("target")} ${target.toFixed(0)} percent` : ""}"><span class="battery-fill" style="width:${Math.max(0, Math.min(100, soc))}%"></span>${target !== null ? `<span class="battery-target" style="left:${Math.max(0, Math.min(100, target))}%"></span>` : ""}</div><div class="row tiny muted"><span>${this.t("battery")}</span>${target !== null ? `<span>${this.t("target")} ${target.toFixed(0)}%</span>` : ""}</div>`;
    const strategyField = `<label>${this.t("strategy")}<select data-select="${escapeText(c.strategy || "")}">${["economic", "finish_by", "asap"].map((value) => `<option value="${value}" ${this.state(c.strategy)?.state === value ? "selected" : ""}>${value === "economic" ? (this._hass.locale?.language?.startsWith("sv") ? "Ekonomisk" : "Economic") : value === "finish_by" ? (this._hass.locale?.language?.startsWith("sv") ? "Klar senast" : "Finish by") : "ASAP"}</option>`).join("")}</select></label>`;
    const deadlineField = this.state(c.strategy)?.state === "finish_by" ? `<label>${this.t("deadline")}<input type="datetime-local" value="${escapeText(inputDateTime(this.state(c.deadline)?.state, this._hass))}" data-datetime="${escapeText(c.deadline || "")}" /></label>` : "";
    const editFields = `<div class="form">${known ? `<label>${this.t("target")} (%)<input type="number" min="0" max="100" step="1" value="${targetDraft ?? ""}" data-number="${escapeText(c.target || "")}" /></label>${strategyField}${deadlineField}` : guest ? `<label>${this.t("guest") }<select data-select="${escapeText(c.guest_mode || "")}"><option value="energy" ${this.state(c.guest_mode)?.state === "energy" ? "selected" : ""}>${this.t("energyMode")}</option><option value="duration" ${this.state(c.guest_mode)?.state === "duration" ? "selected" : ""}>${this.t("durationMode")}</option></select></label><label>${this.t("amount")}<input type="number" value="${numeric(this.state(c.guest_amount)) ?? ""}" data-number="${escapeText(c.guest_amount || "")}" /></label><label>${this.t("maxPowerLabel")}<input type="number" value="${numeric(this.state(c.max_power)) ?? ""}" data-number="${escapeText(c.max_power || "")}" /></label>${strategyField}${deadlineField}` : ""}</div><div class="actions"><button class="primary" data-action="confirm">${this.t("confirm")}</button>${confirmed ? `<button data-action="close">${this.t("cancel")}</button>` : ""}</div>`;
    const planSummary = confirmed ? `<div class="stack"><div class="pill ${hasPlan ? "info" : "warning"}">${this.t("confirmed")}</div>${goalDraftChanged ? `<div class="note">${this.t("editing")}</div>` : ""}${planningMessage}${hasPlan ? `<div class="metrics"><div class="metric"><span class="muted tiny">${this.t("strategy")}</span><strong>${escapeText(this.strategyLabel(goal?.strategy))}</strong></div><div class="metric"><span class="muted tiny">${this.t("planStatus")}</span><strong>${escapeText(this.planStatus(planState))}</strong></div><div class="metric"><span class="muted tiny">${this.t("planned")}</span><strong>${escapeText(String(summary.planned_kwh))} kWh</strong></div><div class="metric"><span class="muted tiny">${this.t("cost")}</span><strong>${escapeText(summary.estimated_cost_sek === null ? this.t("unknown") : `${summary.estimated_cost_sek} SEK`)}</strong></div>${summary.last_slot_end_utc ? `<div class="metric"><span class="muted tiny">${this.t("finish")}</span><strong>${escapeText(localDate(summary.last_slot_end_utc, this._hass, { dateStyle: "short", timeStyle: "short" }) || this.t("unknown"))}</strong></div>` : ""}</div>` : ""}${achieved ? `<div class="note">${reliable ? this.t("achievedTrusted") : this.t("achieved")} · ${this.t("noFurtherNeed")}</div>` : ""}<div class="note">${this.t("planOnly")}</div><div class="actions"><button data-action="edit">${this.t("edit")}</button><button data-action="remove">${this.t("remove")}</button></div></div>` : editFields;
    const stateQuality = quality.key === "fresh" || quality.key === "estimate" ? quality.label : `${this.t("quality")}: ${quality.label}`;
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<article class="card stack"><header class="row"><span class="title">${escapeText(c.title || "WattNav")}</span>${this.assignmentControl()}</header><span class="tiny muted">${this.t("manualAssignment")}</span><div class="row"><span class="pill ${status.tone}">${escapeText(statusText)}</span><span class="muted tiny">${this.t("connected")}: ${connectedState === "on" ? this.t("plugged") : connectedState === "off" ? this.t("unplugged") : this.t("unknown")}</span></div><div class="metrics"><div class="metric"><span class="muted tiny">${this.t("power")}</span><strong>${escapeText(actualPower)}</strong></div>${c.session_energy ? `<div class="metric"><span class="muted tiny">${this.t("session")}</span><strong>${escapeText(this.value(c.session_energy, 2))}</strong></div>` : ""}</div>${assigned ? `${known ? `<section class="stack"><h3 class="subhead">${this.t("battery")}</h3>${battery}${stateQuality === this.t("quality") ? "" : `<span class="quality muted">${escapeText(stateQuality)}</span>`}</section>` : ""}<section class="stack">${this._editing || !confirmed ? editFields : planSummary}</section>` : ""}</article>`;
    this.shadowRoot.querySelectorAll("[data-select]").forEach((input) => input.addEventListener("change", () => this.service(input.dataset.select, "select_option", { option: input.value })));
    this.shadowRoot.querySelectorAll("[data-number]").forEach((input) => input.addEventListener("change", () => {
      const value = Number(input.value);
      const state = this.state(input.dataset.number);
      const min = Number(state?.attributes?.min ?? 0);
      const max = Number(state?.attributes?.max ?? 100);
      if (Number.isFinite(value) && value >= min && value <= max) this.service(input.dataset.number, "set_value", { value });
    }));
    this.shadowRoot.querySelectorAll("[data-datetime]").forEach((input) => input.addEventListener("change", () => {
      // Preserve the local wall-clock value for WattNav's existing DST validator.
      if (input.value) this.service(input.dataset.datetime, "set_value", { datetime: input.value });
    }));
    this.shadowRoot.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", async () => {
      const action = button.dataset.action;
      if (action === "edit") { this._editing = true; this.render(); return; }
      if (action === "close") { this._editing = false; this.render(); return; }
      if (action === "confirm") { await this.service(c.confirm, "press"); this._editing = false; return; }
      if (action === "remove") { await this.service(c.remove_goal, "press"); this._editing = false; }
    }));
  }
}

class WattNavPlannerCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const entity = this._config.plan;
    const state = this.state(entity);
    const attrs = state?.attributes || {};
    const rows = Array.isArray(attrs.timeline) ? attrs.timeline : [];
    const width = 960;
    const height = 235;
    const prices = rows.map((row) => row.price_sek_kwh).filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));
    const min = prices.length ? Math.min(...prices, 0) : -1;
    const max = prices.length ? Math.max(...prices, 0) : 1;
    const range = max - min || 1;
    const plotTop = 16;
    const plotBottom = 148;
    const zeroY = plotTop + (max / range) * (plotBottom - plotTop);
    const slotWidth = width / Math.max(rows.length, 1);
    const bars = rows.map((row, index) => {
      const price = row.price_sek_kwh;
      const x = index * slotWidth + 1;
      if (price === null || price === undefined || !Number.isFinite(Number(price))) return `<line class="slot-gap" x1="${x + slotWidth / 2}" y1="${plotTop}" x2="${x + slotWidth / 2}" y2="${plotBottom}" aria-label="${this.t("unavailable")}" />`;
      const y = plotTop + ((max - price) / range) * (plotBottom - plotTop);
      const top = Math.min(y, zeroY);
      const barHeight = Math.max(1, Math.abs(zeroY - y));
      return `<rect class="price-bar" x="${x}" y="${top}" width="${Math.max(1, slotWidth - 1)}" height="${barHeight}"><title>${escapeText(localDate(row.start_utc, this._hass, { dateStyle: "short", timeStyle: "short" }))}: ${escapeText(new Intl.NumberFormat(this._hass.locale?.language || "en", { maximumFractionDigits: 2 }).format(Number(price) * 100))} öre/kWh</title></rect>`;
    }).join("");
    const vehicleNames = [...new Set(rows.flatMap((row) => Object.keys(row.energy_kwh_by_ev || {})))].sort();
    const vehicleRows = vehicleNames.map((name, rowIndex) => {
      const y = 174 + rowIndex * 13;
      const rects = rows.map((row, index) => Number(row.energy_kwh_by_ev?.[name] || 0) > 0
        ? `<rect class="vehicle-slot" x="${index * slotWidth + 1}" y="${y}" width="${Math.max(1, slotWidth - 1)}" height="7"><title>${escapeText(name)} · ${escapeText(localDate(row.start_utc, this._hass, { dateStyle: "short", timeStyle: "short" }))} · ${escapeText(row.energy_kwh_by_ev[name])} kWh</title></rect>` : "").join("");
      return `${rects}<text x="3" y="${y + 6}" font-size="10" fill="currentColor">${escapeText(name)}</text>`;
    }).join("");
    const goals = Array.isArray(attrs.goal_summary) ? attrs.goal_summary : [];
    const summary = goals.map((goal) => `<div class="metric"><span class="muted tiny">${escapeText(goal.alias || this.t("sim"))}</span><strong>${escapeText(goal.planned_kwh == null ? this.t("unknown") : `${goal.planned_kwh} kWh`)} · ${escapeText(goal.estimated_cost_sek == null ? this.t("unknown") : `${goal.estimated_cost_sek} SEK`)}</strong>${goal.last_slot_end_utc ? `<span class="tiny muted">${this.t("finish")}: ${escapeText(localDate(goal.last_slot_end_utc, this._hass, { dateStyle: "short", timeStyle: "short" }) || "")}</span>` : ""}</div>`).join("");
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
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${this.t("timeline")}</strong><span class="pill info">${this.t("sim")}</span></header><div class="metrics"><div class="metric"><span class="muted tiny">${this.t("planStatus")}</span><strong>${escapeText(this.planStatus(state?.state))}</strong></div><div class="metric"><span class="muted tiny">${this.t("price")}</span><strong>${escapeText(basis)}</strong></div><div class="metric"><span class="muted tiny">${this.t("priceRange")}</span><strong>${escapeText(rangeLabel)}</strong></div>${this._config.budget ? `<label class="metric"><span class="muted tiny">${this.t("cap")}</span><input type="number" value="${numeric(budgetState) ?? ""}" min="${budgetState?.attributes?.min ?? 0.1}" max="${budgetState?.attributes?.max ?? 100}" step="${budgetState?.attributes?.step ?? 0.1}" data-number="${escapeText(this._config.budget)}" /></label>` : ""}${this._config.horizon ? `<label class="metric"><span class="muted tiny">${this.t("horizon")}</span><select data-select="${escapeText(this._config.horizon)}">${horizonOptions.map((option) => `<option value="${escapeText(option)}" ${String(option) === String(horizonState?.state) ? "selected" : ""}>${escapeText(option)} h</option>`).join("")}</select></label>` : ""}</div><svg class="chart" viewBox="0 0 ${width} ${Math.max(height, 190 + vehicleNames.length * 13)}" role="img" aria-label="${this.t("timeline")}; ${this.t("price")}: ${escapeText(basis)}"><line class="axis" x1="0" y1="${zeroY}" x2="${width}" y2="${zeroY}" />${bars}${vehicleRows}</svg><p class="note">${this.t("planOnly")} ${escapeText(basis)} · ${this.t("price")}. ${this._hass.locale?.language?.toLowerCase().startsWith("sv") ? "Okända kvart visas som luckor." : "Unknown quarters are shown as gaps."}</p>${summary ? `<div class="metrics">${summary}</div>` : ""}<details><summary>${this.t("details")}</summary><div class="table-wrap"><table><thead><tr><th>${this.t("quarter")}</th><th>${this.t("price")}</th><th>${this.t("energy")}</th></tr></thead><tbody>${table}</tbody></table></div></details></section>`;
    this.shadowRoot.querySelectorAll("[data-number]").forEach((input) => input.addEventListener("change", () => {
      const value = Number(input.value); const current = this.state(input.dataset.number);
      if (Number.isFinite(value) && value >= Number(current?.attributes?.min ?? 0.1)
          && value <= Number(current?.attributes?.max ?? 100)) this.service(input.dataset.number, "set_value", { value });
    }));
    this.shadowRoot.querySelectorAll("[data-select]").forEach((input) => input.addEventListener("change", () =>
      this.service(input.dataset.select, "select_option", { option: input.value })));
  }
}

class WattNavProfileCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    const assignment = this.state(c.assignment_status)?.state || "unassigned";
    const fields = [
      ["capacity", "capacity", "kWh"], ["max_power", "maxPower", "kW"],
      ["efficiency", "efficiency", "%"], ["manual_soc", "manualSoc", "%"],
    ].filter(([key]) => c[key]);
    const profile = assignment === "known" ? `<div class="form">${fields.map(([key, label, unit]) => `<label>${this.t(label)}<span><input type="number" value="${numeric(this.state(c[key])) ?? ""}" data-number="${escapeText(c[key])}" aria-label="${this.t(label)}" /> <span class="muted tiny">${unit}${key === "max_power" && numeric(this.state(c[key])) === 100 ? ` · ${this.t("capWarning")}` : ""}</span></span></label>`).join("")}</div><div class="actions"><button data-action="save">${this.t("saveProfile")}</button></div>` : `<p class="muted">${assignment === "guest" ? this.t("guest") : this.t("none")}</p>`;
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${escapeText(c.title || "WattNav")}</strong>${this.assignmentControl?.() || ""}</header>${profile}${c.charger_limit ? `<label>${this.t("chargerLimit")}<input type="number" value="${numeric(this.state(c.charger_limit)) ?? ""}" data-number="${escapeText(c.charger_limit)}"/><span class="muted tiny">${numeric(this.state(c.charger_limit)) === 100 ? this.t("capWarning") : ""}</span></label>` : ""}</section>`;
    this.shadowRoot.querySelectorAll("[data-number]").forEach((input) => input.addEventListener("change", () => {
      const value = Number(input.value);
      if (Number.isFinite(value)) this.service(input.dataset.number, "set_value", { value });
    }));
    this.shadowRoot.querySelectorAll("[data-action=save]").forEach((button) => button.addEventListener("click", () => this.service(c.save_profile, "press")));
  }
}

class WattNavLastvaktCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const c = this._config;
    const phaseRows = [["L1", c.current_l1], ["L2", c.current_l2], ["L3", c.current_l3]].filter(([, id]) => id);
    const powerRows = [["importPower", c.import_kw], ["export", c.export_kw]].filter(([, id]) => id);
    const phases = phaseRows.map(([name, id]) => {
      const value = numeric(this.state(id));
      return `<div class="phase"><span>${name}</span><div class="track" aria-label="${name}"><i style="width:${value === null ? 0 : Math.min(100, Math.abs(value))}%"></i></div><strong>${escapeText(this.value(id, 1))}</strong></div>`;
    }).join("");
    const quality = c.source_quality ? this.state(c.source_quality)?.state : null;
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><header class="row"><strong class="title">${this.t("load")}</strong>${quality ? `<span class="pill ${quality === "observed" ? "good" : "warning"}">${this.t("qualityLabel")}: ${escapeText(quality)}</span>` : ""}</header>${phases ? `<h3 class="subhead">${this.t("phases")}</h3>${phases}` : ""}<div class="metrics">${powerRows.map(([label, id]) => `<div class="metric"><span class="muted tiny">${this.t(label)}</span><strong>${escapeText(this.value(id, 2))}</strong></div>`).join("")}${c.max_current_a ? `<div class="metric"><span class="muted tiny">${this.t("reportedLimit")}</span><strong>${escapeText(this.value(c.max_current_a, 1))}</strong></div>` : ""}</div></section>`;
  }
}

class WattNavDiagnosticsCard extends WattNavCard {
  render() {
    if (!this.shadowRoot || !this._hass) return;
    const items = this._config.items || [];
    const rows = items.map((item) => {
      const state = this.state(item.entity);
      const attrs = state?.attributes || {};
      const quality = attrs.data_quality || state?.state || this.t("unknown");
      const dates = [
        ["measured_at", attrs.measured_at], ["observed", attrs.ha_observed_at || attrs.observed_at],
        ["checked", attrs.checked_at || (state?.attributes?.device_class === "timestamp" ? state.state : null)],
      ].filter(([, value]) => value && value !== state?.state).map(([label, value]) => `<span class="tiny muted">${this.t(label)}: ${escapeText(localDate(value, this._hass, { dateStyle: "medium", timeStyle: "short", timeZoneName: "short" }) || this.t("unknown"))}</span>`).join("");
      const price = item.plan && attrs.price_summary ? `<span class="tiny muted">${this.t("priceRange")}: ${attrs.price_summary.spot_min_sek_kwh == null ? this.t("unknown") : `${Number(attrs.price_summary.spot_min_sek_kwh * 100).toFixed(1)}–${Number(attrs.price_summary.spot_max_sek_kwh * 100).toFixed(1)} öre/kWh`} · ${escapeText(attrs.price_basis || this.t("unknown"))}</span>` : "";
      const details = state ? `<details><summary>${this.t("details")}</summary><div class="table-wrap"><table><tbody><tr><th>${this.t("source")}</th><td>${escapeText(item.entity)}</td></tr><tr><th>${this.t("status")}</th><td>${escapeText(state.state)}</td></tr>${Object.entries(attrs).map(([key, value]) => `<tr><th>${escapeText(key)}</th><td>${escapeText(typeof value === "object" ? JSON.stringify(value) : value)}</td></tr>`).join("")}</tbody></table></div></details>` : "";
      return `<div class="metric"><span class="muted tiny">${escapeText(item.name || this.t("source"))}</span><strong>${escapeText(this.diagnosticQuality(quality))}</strong>${dates}${price}${details}</div>`;
    }).join("");
    this.shadowRoot.innerHTML = `${this.addBaseStyles()}<section class="card stack"><strong class="title">${this.t("diagnostics")}</strong><div class="metrics">${rows || `<span class="muted">${this.t("unknown")}</span>`}</div></section>`;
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
