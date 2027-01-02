import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

const matrix = [390, 768, 1280, 1920].flatMap((width) => ["light", "dark"].map((theme) => ({ width, theme })));
const screenshotDir = process.env.WATTNAV_SCREENSHOT_DIR || "test-results/screenshots";

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1000 });
  await page.clock.install({ time: new Date("2027-03-28T00:00:00Z") });
  await page.goto("http://127.0.0.1:4173/tests/frontend/fixtures/dashboard.html");
  await page.locator("wattnav-diagnostics-card").waitFor();
  await page.evaluate(async () => { await document.fonts.ready; return true; });
});

for (const { width, theme } of matrix) {
  test(`renders ${width}px ${theme} without overflow and records screenshot`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.evaluate((value) => { document.body.dataset.theme = value; }, theme);
    await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
    await page.evaluate(() => window.showThreeChargerView());
    const layout = await page.evaluate(() => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
      columns: getComputedStyle(document.querySelector("#chargers")).gridTemplateColumns.split(" ").length,
      overflowing: (() => {
        const nodes = [];
        const visit = (root) => root.querySelectorAll("*").forEach((node) => {
          nodes.push(node);
          if (node.shadowRoot) visit(node.shadowRoot);
        });
        visit(document.body);
        return nodes
        .map((node) => ({ tag: node.tagName.toLowerCase(), className: String(node.className || ""), right: Math.round(node.getBoundingClientRect().right * 10) / 10 }))
        .filter((node) => node.right > window.innerWidth + 0.5)
        .slice(-12);
      })(),
    }));
    expect(layout.document, JSON.stringify(layout.overflowing)).toBeLessThanOrEqual(layout.viewport);
    expect(layout.body, JSON.stringify(layout.overflowing)).toBeLessThanOrEqual(layout.viewport);
    expect(layout.columns).toBe(width <= 600 ? 1 : width <= 1023 ? 2 : 3);
    const chart = page.locator("wattnav-planner-card svg.chart");
    await expect.poll(async () => chart.evaluate((node) => {
      const box = node.getBoundingClientRect();
      const viewBoxWidth = Number(node.viewBox.baseVal.width);
      return Math.abs(box.width - viewBoxWidth) / Math.max(box.width, 1);
    })).toBeLessThan(0.02);
    const chartLayout = await chart.evaluate((node) => ({
      height: node.getBoundingClientRect().height,
      labelHeight: node.querySelector(".chart-label")?.getBBox().height || 0,
      laneLabels: [...node.querySelectorAll("text")].filter((label) => label.querySelector("title")?.textContent?.startsWith("EV "))
        .map((label) => { const box = label.getBBox(); return { x: box.x, right: box.x + box.width, y: box.y, bottom: box.y + box.height }; }),
      slots: [...node.querySelectorAll("rect.vehicle-slot")].map((slot) => {
        const box = slot.getBBox(); return { x: box.x, right: box.x + box.width, y: box.y, bottom: box.y + box.height };
      }),
    }));
    expect(chartLayout.height, JSON.stringify(chartLayout)).toBeGreaterThan(220);
    expect(chartLayout.height, JSON.stringify(chartLayout)).toBeLessThan(330);
    expect(chartLayout.labelHeight, JSON.stringify(chartLayout)).toBeLessThanOrEqual(15.5);
    for (const label of chartLayout.laneLabels) {
      for (const slot of chartLayout.slots.filter((item) => Math.abs(item.y - label.y) < 20)) {
        expect(label.right, JSON.stringify({ label, slot })).toBeLessThanOrEqual(slot.x + 1);
      }
    }
    expect(await page.locator("wattnav-charger-card").count()).toBe(3);
    const surface = await page.locator("wattnav-overview-card .card").evaluate((node) => getComputedStyle(node).backgroundColor);
    expect(surface).toBe(theme === "light" ? "rgb(255, 255, 255)" : "rgb(29, 40, 36)");
    await mkdir(screenshotDir, { recursive: true });
    await page.screenshot({ path: `${screenshotDir}/${width}-${theme}.png`, fullPage: true, animations: "disabled", caret: "hide" });
    await page.screenshot({ path: `${screenshotDir}/${width}-${theme}-viewport.png`, animations: "disabled", caret: "hide" });
    await expect(page).toHaveScreenshot(`${width}-${theme}-viewport.png`, {
      animations: "disabled",
      caret: "hide",
      maxDiffPixelRatio: 0.02,
      threshold: 0.18,
    });
  });
}

test("covers charger states, quality, guest and confirmed-plan presentation", async ({ page }) => {
  const cards = page.locator("wattnav-charger-card");
  await expect(cards.nth(0)).toContainText("Urkopplad");
  await expect(cards.nth(1)).toContainText("Väntar på behörighet");
  await expect(cards.nth(1).locator(".battery")).toHaveCount(0);
  await expect(cards.nth(1)).toContainText("Återstående energi");
  await expect(cards.nth(2)).toContainText("Väntar på schemalagd laddning");
  await expect(cards.nth(3)).toContainText("Aktiv laddning");
  await expect(cards.nth(3).locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await expect(cards.nth(3)).toContainText("Anslutning: Inkopplad");
  await expect(cards.nth(3)).toContainText("6,72 kW");
  await expect(cards.nth(3)).toContainText("65 %");
  await expect(cards.nth(3).locator(".plan-summary span").nth(2)).toHaveAttribute("title", "Planerad AC-energi");
  await expect(cards.nth(4)).toContainText("Pausad");
  await expect(cards.nth(4)).toContainText("Ingen genomförbar plan");
  await expect(cards.nth(5)).toContainText("Målet uppnått");
  await expect(cards.nth(5)).toContainText("Anslutning: Inkopplad");
  await expect(cards.nth(4)).toContainText("Anslutning: Okänd");
  await expect(cards.nth(6)).toContainText("Fel / otillgänglig");
  const noGoal = cards.nth(0);
  await expect(noGoal).toContainText("Anslutning: Urkopplad");
  await page.evaluate(() => {
    const config = window.chargerConfig[0];
    window.updateHass({
      [config.connected]: { ...window.hass.states[config.connected], state: "on" },
      [config.charger_status]: { ...window.hass.states[config.charger_status], state: "awaiting_start" },
    });
  });
  await expect(noGoal).toContainText("Anslutning: Inkopplad");
  await page.evaluate(() => {
    const config = window.chargerConfig[0];
    window.updateHass({ [config.connected]: { ...window.hass.states[config.connected], state: "off" } });
  });
  await expect(noGoal).toContainText("Anslutning: Urkopplad");
  await expect(cards.nth(0).locator("input[data-number]")).toHaveCount(0);
  const marker = cards.nth(3).locator(".battery-target");
  expect(await marker.evaluate((node) => getComputedStyle(node).left)).not.toBe("0px");
  const assignment = cards.nth(2).locator("select.assignment");
  await expect(assignment).toContainText("Vehicle — exceptionally long registered name for readability checks");
  await expect(page.locator("wattnav-profile-card").locator("select.assignment")).toHaveCount(0);
  await expect(page.locator("wattnav-profile-card input[data-number=\"number.wattnav_garage_f_charger_limit\"]")).toHaveCount(0);
  await mkdir(screenshotDir, { recursive: true });
  await page.screenshot({ path: `${screenshotDir}/states-1280-light.png`, fullPage: true, animations: "disabled", caret: "hide" });
  await page.screenshot({ path: `${screenshotDir}/states-1280-light-viewport.png`, animations: "disabled", caret: "hide" });
  await expect(page).toHaveScreenshot("states-1280-light-viewport.png", { animations: "disabled", caret: "hide", maxDiffPixelRatio: 0.02, threshold: 0.18 });
});

test("shows opt-in Easee feedback and conflict warning only while control is enabled", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  const controlEntity = await guest.evaluate((card) => card._config.control_state);
  expect(controlEntity).toBeTruthy();
  await page.evaluate((entity) => window.updateHass({
    [entity]: { entity_id: entity, state: "waiting_for_plan", attributes: { desired: true, observed: "idle" } },
  }), controlEntity);
  await expect(guest).toContainText("Automatisk laddstyrning");
  await expect(guest).toContainText("Easee-scheman och andra HA-automationer kan motverka planen");
  await page.evaluate((entity) => window.updateHass({
    [entity]: { entity_id: entity, state: "disabled", attributes: { desired: null, observed: "unknown" } },
  }), controlEntity);
  await expect(guest).not.toContainText("Automatisk laddstyrning");
  await expect(guest).not.toContainText("Planen kan motverkas av Easee-scheman");
  await page.evaluate((entity) => window.updateHass({
    [entity]: { entity_id: entity, state: "not_configured", attributes: { desired: null, observed: "unknown" } },
  }), controlEntity);
  await expect(guest).toContainText("Automatisk laddstyrning: Åtgärder saknas");
});

test("shows readable charger values without freshness annotations while preserving unknown values", async ({ page }) => {
  const config = await page.evaluate(() => window.chargerConfig[3]);
  const card = page.locator("wattnav-charger-card").nth(3);
  const updateStatus = async (value, quality = "observed") => page.evaluate(({ config, value, quality }) => {
    window.updateHass({
      [config.connected]: { ...window.hass.states[config.connected], state: "on" },
      [config.charger_status]: { ...window.hass.states[config.charger_status], state: value,
        attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: quality } },
    });
  }, { config, value, quality });

  await updateStatus("awaiting_start");
  await expect(card).toContainText("Väntar på laddstart");
  await expect(card).toContainText("Anslutning: Inkopplad");
  await updateStatus("awaiting_load_balancing");
  await expect(card).toContainText("Väntar på lastbalansering");
  await updateStatus("ready_to_charge");
  await expect(card).toContainText("Ansluten, ej laddning");

  await page.evaluate((config) => window.updateHass({
    [config.connected]: { ...window.hass.states[config.connected], state: "unknown",
      attributes: { ...window.hass.states[config.connected].attributes, last_known_connection: "connected" } },
    [config.charger_status]: { ...window.hass.states[config.charger_status],
      state: "awaiting_start", attributes: { ...window.hass.states[config.charger_status].attributes,
        data_quality: "stale" } },
    [config.charger_power]: { ...window.hass.states[config.charger_power], state: "0",
      attributes: { ...window.hass.states[config.charger_power].attributes, data_quality: "stale" } },
    [config.session_energy]: { ...window.hass.states[config.session_energy], state: "34.15",
      attributes: { ...window.hass.states[config.session_energy].attributes, data_quality: "stale" } },
  }), config);
  await expect(card).toContainText("Väntar på laddstart");
  await expect(card).toContainText("0 kW");
  await expect(card).toContainText("34,15 kWh");
  await expect(card).toContainText("Anslutning: Senast inkopplad");
  await expect(card).not.toContainText("Senast rapporterat");
  await expect(card).not.toContainText("Inaktuell");
});

test("keeps stale values simple on the default view and exposes source evidence in Diagnostics", async ({ page }) => {
  const config = await page.evaluate(() => window.chargerConfig[3]);
  const charger = page.locator("wattnav-charger-card").nth(3);
  const overview = page.locator("wattnav-overview-card");
  const diagnostics = page.locator("wattnav-diagnostics-card");
  await page.evaluate((config) => window.updateHass({
    [config.charger_status]: { ...window.hass.states[config.charger_status], state: "awaiting_start",
      attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "observed" } },
    [config.charger_power]: { ...window.hass.states[config.charger_power], state: "0",
      attributes: { ...window.hass.states[config.charger_power].attributes, data_quality: "observed" } },
    [config.session_energy]: { ...window.hass.states[config.session_energy], state: "34.15",
      attributes: { ...window.hass.states[config.session_energy].attributes, data_quality: "observed" } },
    [config.assigned_soc]: { ...window.hass.states[config.assigned_soc], state: "65",
      attributes: { ...window.hass.states[config.assigned_soc].attributes, data_quality: "fresh" } },
  }), config);
  let chargerText = await charger.evaluate((node) => node.shadowRoot.textContent);
  expect(chargerText).toContain("Väntar på laddstart");
  expect(chargerText).toContain("0 kW");
  expect(chargerText).toContain("34,15 kWh");
  const freshStatusAndValues = [await charger.locator(".pill").first().innerText(), ...await charger.locator(".metric strong").allTextContents()];
  await page.evaluate((config) => {
    const observed = "2026-12-30T21:24:00Z";
    const updates = {
      [config.charger_status]: { ...window.hass.states[config.charger_status], state: "awaiting_start",
        attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "stale", observed_at: observed } },
      [config.charger_power]: { ...window.hass.states[config.charger_power], state: "0",
        attributes: { ...window.hass.states[config.charger_power].attributes, data_quality: "stale", observed_at: observed } },
      [config.session_energy]: { ...window.hass.states[config.session_energy], state: "34.15",
        attributes: { ...window.hass.states[config.session_energy].attributes, data_quality: "stale", observed_at: observed } },
      [config.assigned_soc]: { ...window.hass.states[config.assigned_soc], state: "65",
        attributes: { ...window.hass.states[config.assigned_soc].attributes, data_quality: "stale", observed_at: observed } },
      "sensor.wattnav_load_l1": { ...window.hass.states["sensor.wattnav_load_l1"], state: "16.3",
        attributes: { ...window.hass.states["sensor.wattnav_load_l1"].attributes, data_quality: "stale", ha_observed_at: observed } },
    };
    window.updateHass(updates);
  }, config);
  chargerText = await charger.evaluate((node) => node.shadowRoot.textContent);
  expect(chargerText).toContain("Väntar på laddstart");
  expect(chargerText).toContain("0 kW");
  expect(chargerText).toContain("34,15 kWh");
  expect([await charger.locator(".pill").first().innerText(), ...await charger.locator(".metric strong").allTextContents()]).toEqual(freshStatusAndValues);
  expect(chargerText).not.toContain("Senast rapporterat");
  expect(chargerText).not.toContain("Inaktuell");
  expect(chargerText).not.toContain("2026-12-30");
  const overviewText = await overview.evaluate((node) => node.shadowRoot.textContent);
  expect(overviewText).not.toContain("Källkvalitet");
  expect(overviewText).not.toContain("2026-12-30");
  const diagnosticsText = await diagnostics.evaluate((node) => node.shadowRoot.textContent);
  expect(diagnosticsText).toContain("Inaktuell");
  expect(diagnosticsText).toContain("HA-observation");
  expect(diagnosticsText).toContain("2026");
  expect(diagnosticsText).toContain("data_quality");

  await page.evaluate((config) => window.updateHass({
    [config.charger_power]: { ...window.hass.states[config.charger_power], state: "unavailable", attributes: {} },
    [config.charger_status]: { ...window.hass.states[config.charger_status], state: "unknown", attributes: { data_quality: "missing" } },
  }), config);
  chargerText = await charger.evaluate((node) => node.shadowRoot.textContent);
  expect(chargerText).toContain("Okänd");
  expect(chargerText).toContain("Status okänd");
  expect(chargerText).not.toContain("Senast rapporterat");
});

test("explains Easee connection transitions only in Diagnostics", async ({ page }) => {
  const diagnostics = page.locator("wattnav-diagnostics-card");
  const charger = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate(() => {
    const entity = "sensor.fixture_connection_diagnosis";
    const state = {
      entity_id: entity,
      state: "unknown",
      attributes: {
        reason: "source_unavailable",
        charger_status: null,
        source_entities: { status: "sensor.easee_test_status", pilot: "sensor.easee_test_pilot" },
        source_reasons: { status: "source_unavailable", pilot: "observed" },
        source_observed_at: { status: "2027-03-27T23:40:00Z", pilot: "2027-03-27T23:41:00Z" },
        last_known_connection: "connected",
        last_known_connection_observed_at: {
          status: "2027-03-27T23:40:00Z", pilot: "2027-03-27T23:41:00Z",
        },
        last_transition: {
          from_state: "connected", to_state: "unknown", reason: "source_unavailable",
          changed_at: "2027-03-27T23:42:00Z", previous_status: "awaiting_start", current_status: null,
        },
        retention: "runtime_only",
      },
    };
    const connected = window.chargerConfig[3].connected;
    window.updateHass({
      [connected]: { ...window.hass.states[connected], state: "unknown",
        attributes: { ...window.hass.states[connected].attributes, last_known_connection: "connected" } },
    });
    const card = document.querySelector("wattnav-diagnostics-card");
    card.setConfig({ ...card._config, items: [...card._config.items,
      { entity, name: "Laddbox · Anslutningsdiagnostik", group: "boxes" }] });
    window.hass = { ...window.hass, states: { ...window.hass.states, [entity]: state },
      entities: { ...window.hass.entities, [entity]: { platform: "wattnav" } } };
    card.hass = window.hass;
    card.shadowRoot.querySelectorAll("details").forEach((details) => { details.open = true; });
  });
  await expect(diagnostics).toContainText("Anslutningsdiagnostik");
  await expect(diagnostics).toContainText("HA-källan rapporterar okänt eller otillgängligt tillstånd.");
  await expect(diagnostics).toContainText("sensor.easee_test_status");
  await expect(diagnostics).toContainText("pilot: Källan har en aktuell HA-observation.");
  await expect(diagnostics).not.toContainText("pilot: Orsaken kan inte fastställas från aktuella källor.");
  await expect(diagnostics).toContainText("Inkopplad");
  await expect(diagnostics).toContainText("Senast kända anslutning");
  await expect(charger).toContainText("Anslutning: Senast inkopplad");
  await expect(diagnostics).toContainText("Senaste övergång");
  await expect(diagnostics).toContainText("Endast under aktuell HA-körning");
  await expect(charger).not.toContainText("HA-källan rapporterar");
});

test("keeps two connected chargers readable when only their Easee status and pilot age", async ({ page }) => {
  const configs = await page.evaluate(() => [window.chargerConfig[3], window.chargerConfig[5]]);
  const cards = page.locator("wattnav-charger-card");
  await page.evaluate((configs) => {
    const updates = {};
    for (const config of configs) {
      updates[config.connected] = { ...window.hass.states[config.connected], state: "on" };
      updates[config.charger_status] = { ...window.hass.states[config.charger_status], state: "unavailable" };
      updates[config.charger_power] = { ...window.hass.states[config.charger_power], state: "unavailable" };
    }
    window.updateHass(updates);
  }, configs);
  // This is the regression reproduction: connection assessment is still valid,
  // but an aged-out status currently renders as a red unavailable error.
  await expect(cards.nth(3).locator(".pill.bad")).toContainText("Fel / otillgänglig");
  await expect(cards.nth(5).locator(".pill.bad")).toContainText("Fel / otillgänglig");

  const confirmationsBefore = await page.evaluate(() => window.serviceEvents.filter((event) => event.service === "press").length);
  await page.evaluate((configs) => {
    const updates = {};
    for (const config of configs) {
      const old = "2027-03-27T21:45:00Z";
      updates[config.charger_status] = { ...window.hass.states[config.charger_status],
        state: "awaiting_authorization", last_updated: old, last_reported: old,
        attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "stale", observed_at: old } };
      updates[config.pilot] = { ...window.hass.states[config.pilot], state: "b", last_updated: old, last_reported: old };
      updates[config.online] = { ...window.hass.states[config.online], state: "on",
        last_updated: "2027-03-28T00:00:00Z", last_reported: "2027-03-28T00:00:00Z" };
    }
    window.updateHass(updates);
  }, configs);
  for (const index of [3, 5]) {
    await expect(cards.nth(index)).toContainText("Anslutning: Inkopplad");
    await expect(cards.nth(index)).toContainText("Väntar på behörighet");
    await expect(cards.nth(index)).not.toContainText("Senast rapporterat");
    await expect(cards.nth(index).locator(".pill.bad")).toHaveCount(0);
    await expect(cards.nth(index).locator(".metric").first()).toContainText("Okänd");
  }

  await page.evaluate((config) => window.updateHass({ [config.charger_status]: {
    ...window.hass.states[config.charger_status], state: "charging",
    last_updated: "2027-03-28T00:01:00Z", last_reported: "2027-03-28T00:01:00Z",
    attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "observed" },
  } }), configs[0]);
  await expect(cards.nth(3)).toContainText("Aktiv laddning");
  await expect(cards.nth(3)).not.toContainText("Senast rapporterat");
  await expect(cards.nth(5)).toContainText("Väntar på behörighet");
  await expect(cards.nth(5)).not.toContainText("Senast rapporterat");

  await page.evaluate((config) => window.updateHass({ [config.charger_status]: {
    ...window.hass.states[config.charger_status], state: "awaiting_scheduled_start",
    last_updated: "2027-03-28T00:02:00Z", last_reported: "2027-03-28T00:02:00Z",
    attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "observed" },
  } }), configs[1]);
  await expect(cards.nth(5)).toContainText("Väntar på schemalagd laddning");
  expect(await page.evaluate(() => window.serviceEvents.filter((event) => event.service === "press").length)).toBe(confirmationsBefore);
});

test("distinguishes unknown status, explicit faults, offline, source loss and unplugged", async ({ page }) => {
  const config = await page.evaluate(() => window.chargerConfig[3]);
  const card = page.locator("wattnav-charger-card").nth(3);
  const setStatus = async (value, quality, connection = "on") => page.evaluate(({ config, value, quality, connection }) => {
    window.updateHass({
      [config.connected]: { ...window.hass.states[config.connected], state: connection },
      [config.charger_status]: { ...window.hass.states[config.charger_status], state: value,
        attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: quality } },
    });
  }, { config, value, quality, connection });

  await setStatus("unknown", "missing");
  await expect(card).toContainText("Status okänd");
  await expect(card.locator(".pill.bad")).toHaveCount(0);

  await setStatus("error_overcurrent", "stale");
  await expect(card).toContainText("Fel / otillgänglig");
  await expect(card).not.toContainText("Senast rapporterat");
  await setStatus("offline", "offline", "unavailable");
  await expect(card.locator(".pill.bad")).toContainText("Fel / otillgänglig");
  await setStatus("unavailable", "unavailable");
  await expect(card.locator(".pill.bad")).toContainText("Fel / otillgänglig");

  await setStatus("awaiting_authorization", "stale", "off");
  await expect(card).toContainText("Urkopplad");
  await expect(card.locator(".pill.bad")).toHaveCount(0);

  for (const status of ["awaiting_authorization", "charging", "disconnected"]) {
    await setStatus(status, "stale", "unavailable");
    await expect(card).not.toContainText("Senast rapporterat");
    await expect(card.locator(".pill.bad")).toHaveCount(0);
  }

  await setStatus("error_overcurrent", "stale", "unavailable");
  await expect(card).toContainText("Fel / otillgänglig");

  await setStatus("awaiting_authorization", "stale", "on");
  await expect(card).toContainText("Väntar på behörighet");
  await expect(card).not.toContainText("Senast rapporterat");
});

test("keeps missing Easee status source distinct from an existing source reporting unknown", async ({ page }) => {
  const config = await page.evaluate(() => window.chargerConfig[3]);
  const card = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate((config) => window.updateHass({
    [config.connected]: { ...window.hass.states[config.connected], state: "on" },
    [config.charger_status]: { ...window.hass.states[config.charger_status], state: "unknown",
      attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "missing" } },
  }), config);
  await expect(card).toContainText("Status okänd");
  await expect(card.locator(".pill.bad")).toHaveCount(0);

  for (const state of ["unavailable", undefined]) {
    await page.evaluate(({ config, state }) => {
      const updates = { [config.connected]: { ...window.hass.states[config.connected], state: "on" } };
      if (state === undefined) delete window.hass.states[config.charger_status];
      else updates[config.charger_status] = { ...window.hass.states[config.charger_status], state, attributes: {} };
      window.updateHass(updates);
    }, { config, state });
    await expect(card.locator(".pill.bad")).toContainText("Fel / otillgänglig");
  }
});

test("shows offline as an error even when the previous Easee status was normal", async ({ page }) => {
  const config = await page.evaluate(() => window.chargerConfig[3]);
  const card = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate((config) => window.updateHass({
    [config.online]: { ...window.hass.states[config.online], state: "on" },
    [config.connected]: { ...window.hass.states[config.connected], state: "on" },
    [config.charger_status]: { ...window.hass.states[config.charger_status], state: "awaiting_authorization",
      attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "observed" } },
  }), config);
  await expect(card).toContainText("Anslutning: Inkopplad");
  await expect(card).toContainText("Väntar på behörighet");

  await page.evaluate((config) => window.updateHass({
    [config.online]: { ...window.hass.states[config.online], state: "off" },
    [config.charger_status]: { ...window.hass.states[config.charger_status], state: "offline",
      attributes: { ...window.hass.states[config.charger_status].attributes, data_quality: "offline" } },
  }), config);
  await expect(card.locator(".pill.bad")).toContainText("Fel / otillgänglig");

  await page.evaluate((config) => window.updateHass({
    [config.connected]: { ...window.hass.states[config.connected], state: "off" },
  }), config);
  await expect(card).toContainText("Urkopplad");
});

test("uses the matching backend connection assessment independently of power and planned quarters", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  const planId = await page.evaluate(() => window.chargerConfig[3].plan);
  const powerId = await page.evaluate(() => window.chargerConfig[3].charger_power);
  await page.evaluate(({ planId, powerId }) => {
    const plan = window.hass.states[planId];
    plan.attributes.goals = plan.attributes.goals.map((goal) => goal.charger_id === window.chargerConfig[3].charger_id
      ? { ...goal, connection_state: "connected" } : goal);
    plan.attributes.goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === window.chargerConfig[3].charger_id
      ? { ...goal, connection_state: "connected", planned_kwh: null, plan_outcome: "no_allocation" } : goal);
    const power = window.hass.states[powerId];
    const connectedId = window.chargerConfig[3].connected;
    window.updateHass({ [powerId]: { ...power, state: "unavailable" } });
    window.updateHass({ [connectedId]: { ...window.hass.states[connectedId], state: "on" } });
    window.updateHass({ [planId]: { ...plan, attributes: { ...plan.attributes } } });
  }, { planId, powerId });
  await expect(card).toContainText("Anslutning: Inkopplad");
  await expect(card.locator(".metric").first()).toContainText("Okänd");

  await page.evaluate(({ powerId }) => {
    const connectedId = window.chargerConfig[3].connected;
    window.updateHass({
      [connectedId]: { ...window.hass.states[connectedId], state: "off" },
    });
  }, { powerId });
  await expect(card).toContainText("Anslutning: Urkopplad");
  await page.evaluate(({ planId, powerId }) => {
    const plan = window.hass.states[planId];
    const connectedId = window.chargerConfig[3].connected;
    window.updateHass({
      [connectedId]: { ...window.hass.states[connectedId], state: "unavailable" },
      [powerId]: { ...window.hass.states[powerId], state: "unavailable" },
      [planId]: { ...plan, attributes: { ...plan.attributes,
        goals: plan.attributes.goals.map((goal) => goal.charger_id === window.chargerConfig[3].charger_id
          ? { ...goal, connection_state: "connected" } : goal),
        goal_summary: plan.attributes.goal_summary.map((goal) => goal.charger_id === window.chargerConfig[3].charger_id
          ? { ...goal, connection_state: "connected", planned_kwh: 0, plan_outcome: "no_allocation" } : goal),
      } },
    });
  }, { planId, powerId });
  await expect(card).toContainText("Anslutning: Okänd");
  await expect(card.locator(".metric").first()).toContainText("Okänd");

  const assignmentId = await page.evaluate(() => window.chargerConfig[3].assignment);
  await page.evaluate(({ planId, assignmentId }) => {
    const plan = window.hass.states[planId];
    const goal = plan.attributes.goals.find((item) => item.charger_id === window.chargerConfig[3].charger_id);
    const staleId = goal.assignment_id === "old-vehicle" ? "older-vehicle" : "old-vehicle";
    window.updateHass({ [assignmentId]: { ...window.hass.states[assignmentId], attributes: {
      ...window.hass.states[assignmentId].attributes, wattnav_assignment_id: staleId,
    } } });
  }, { planId, assignmentId });
  await expect(card).toContainText("Anslutning: Okänd");


});

test("blocks the prior plan connection while a real vehicle reassignment is pending", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  const assignment = card.locator("select.assignment");
  const config = await page.evaluate(() => window.chargerConfig[3]);
  await page.evaluate(({ connected, status }) => {
    window.updateHass({
      [connected]: { ...window.hass.states[connected], state: "unavailable" },
      [status]: { ...window.hass.states[status], state: "unavailable" },
    });
  }, { connected: config.connected, status: config.charger_status });
  await expect(card).toContainText("Anslutning: Okänd");

  await page.evaluate(() => { window.serviceDelay = 2000; });
  const pendingWrite = assignment.selectOption("Third vehicle");
  await expect(card).toContainText("Byter fordon");
  await expect(card).toContainText("Anslutning: Okänd");

  await page.evaluate((connected) => {
    window.updateHass({ [connected]: { ...window.hass.states[connected], state: "off" } });
  }, config.connected);
  await expect(card).toContainText("Byter fordon");
  await expect(card).toContainText("Anslutning: Urkopplad");
  await pendingWrite;
});

test("keeps vehicle data visible after a hard reload when the strategy does not need a deadline", async ({ page }) => {
  await page.goto(`${page.url()}?unavailable-deadlines`);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
  await page.reload();

  const cards = page.locator("wattnav-charger-card");
  const economic = cards.filter({ hasText: "Garage D" });
  const asap = cards.filter({ hasText: "Garage F" });
  const finishBy = cards.filter({ hasText: "Garage C" });
  await expect(economic).toContainText("65 %");
  await expect(asap).toContainText("88 %");
  await expect(economic).not.toContainText("Byter fordon");
  await expect(asap).not.toContainText("Byter fordon");
  await expect(finishBy).not.toContainText("Byter fordon");
  await expect(finishBy.locator(".battery")).toHaveCount(0);
});

test("renders negative prices and unknown-price gaps with local quarter interval table", async ({ page }) => {
  const planner = page.locator("wattnav-planner-card");
  const chart = page.locator("wattnav-planner-card svg.chart");
  await expect(chart).toBeVisible();
  await expect(chart).toHaveAttribute("aria-describedby", "chart-description");
  const legend = planner.locator('[role="group"][aria-label="Teckenförklaring"]');
  await expect(legend).toContainText("Stapelhöjd = pris per 15 min (öre/kWh)");
  await expect(legend).toContainText("Fordonsrader = simulerade laddkvartar");
  await expect(legend).toContainText("Streck = pris saknas");
  const description = planner.locator("#chart-description");
  await expect(description).toContainText("inte faktisk laddeffekt");
  await expect(description).toContainText("Lastvaktens lediga kapacitet");
  await expect(description).toContainText("Europe/Stockholm");
  expect(await chart.locator("line.slot-gap").count()).toBe(2);
  const zero = Number(await chart.locator("line.axis").getAttribute("y1"));
  expect(await chart.locator("text.chart-label").allTextContents()).toContain("0");
  expect((await chart.locator("text.chart-label").allTextContents()).join(" ")).toContain("29/3");
  const xTickBoxes = await chart.evaluate((node) => Array.from(node.querySelectorAll("text.chart-label"))
    .filter((label) => label.querySelector("title"))
    .map((label) => { const box = label.getBBox(); return { left: box.x, right: box.x + box.width }; }));
  for (let index = 1; index < xTickBoxes.length; index += 1) {
    expect(xTickBoxes[index - 1].right).toBeLessThanOrEqual(xTickBoxes[index].left + 1);
  }
  const bars = chart.locator("rect.price-bar");
  const negative = bars.nth(6);
  expect(Number(await negative.getAttribute("y")) + Number(await negative.getAttribute("height"))).toBeGreaterThan(zero);
  await expect(planner).toContainText("Spotpris");
  await expect(planner.locator("table")).toContainText("15,00 öre/kWh");
  await planner.locator("summary").click();
  await expect(planner.locator("table")).toContainText("–");
  await expect(planner.locator("table")).toContainText("CET");
  await expect(planner.locator("table")).toContainText("2027-03-28 01:45 CET – 2027-03-28 03:00 CEST");
});

test("localizes the chart legend and accessible explanation in English", async ({ page }) => {
  await page.evaluate(() => {
    window.hass = { ...window.hass, locale: { language: "en" } };
    window.renderCards();
  });
  const planner = page.locator("wattnav-planner-card");
  const chart = planner.locator("svg.chart");
  await expect(planner.locator('[role="group"][aria-label="Chart legend"]')).toContainText("Bar height = price per 15 min (öre/kWh)");
  await expect(planner.locator('[role="group"][aria-label="Chart legend"]')).toContainText("Vehicle lanes = simulated charging quarters");
  await expect(planner.locator('[role="group"][aria-label="Chart legend"]')).toContainText("Dashed line = price missing");
  await expect(planner.locator("#chart-description")).toContainText("not actual charging power");
  await expect(planner.locator("#chart-description")).toContainText("Europe/Stockholm");
  await expect(chart).toHaveAttribute("aria-describedby", "chart-description");
});

test("uses the generated Home Assistant layout contract for planner and diagnostic breadth", async ({ page }) => {
  const generated = await page.evaluate(() => window.generatedLayout);
  const planner = generated.views.find((view) => view.path === "wattnav-ev-quarters");
  const overview = generated.views.find((view) => view.path === "wattnav-ev");
  const diagnostics = generated.views.find((view) => view.path === "wattnav-ev-diagnostics");
  expect(planner.max_columns).toBe(3);
  expect(planner.sections[0].column_span).toBe(3);
  expect(planner.sections[0].cards[0].grid_options).toEqual({ columns: "full", rows: "auto" });
  expect(overview.sections[0].column_span).toBe(3);
  expect(overview.sections.filter((section) => section.cards[0].type === "custom:wattnav-charger-card")
    .map((section) => section.cards[0].charger_id)).toHaveLength(3);
  expect(diagnostics.sections[0].column_span).toBe(3);
  expect(diagnostics.sections[0].cards[0].grid_options).toEqual({ columns: "full", rows: "auto" });
  const diagnosticItems = diagnostics.sections[0].cards[0].items;
  expect(new Set(diagnosticItems.map((item) => item.entity)).size).toBe(diagnosticItems.length);
  expect(diagnosticItems.find((item) => item.entity === "sensor.fixture_equalizer_quality").group).toBe("load");
  const widths = await page.evaluate(() => ({
    chart: document.querySelector("wattnav-planner-card").getBoundingClientRect().width,
    planner: document.querySelector("#planner").getBoundingClientRect().width,
  }));
  expect(widths.chart / widths.planner).toBeGreaterThan(0.9);
});

test("shows 131 of 192 quarter prices without implying a complete plan", async ({ page }) => {
  const start = Date.parse("2027-03-27T23:00:00Z");
  const timeline = Array.from({ length: 192 }, (_, index) => ({
    start_utc: new Date(start + index * 15 * 60 * 1000).toISOString(),
    price_sek_kwh: index < 131 ? 0.1 : null,
    energy_kwh_by_ev: {},
  }));
  await page.evaluate((rows) => {
    const entity = "sensor.wattnav_plan";
    const state = window.hass.states[entity];
    window.updateHass({ [entity]: { ...state, state: "no_goals", attributes: { ...state.attributes, timeline: rows } } });
  }, timeline);
  const planner = page.locator("wattnav-planner-card");
  await expect(planner).toContainText("131/192 Kvart");
  await expect(planner).toContainText("Inga planmål");
  expect(await planner.locator("line.slot-gap").count()).toBe(61);
});

test("keeps controls keyboard-focusable and local WattNav actions only", async ({ page }) => {
  const assignment = page.locator("wattnav-charger-card").nth(2).locator("select.assignment");
  await assignment.focus();
  const focusOutline = await assignment.evaluate((node) => getComputedStyle(node).outlineStyle);
  expect(focusOutline).not.toBe("none");
  await assignment.selectOption({ label: "Second vehicle" });
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0])).toMatchObject({ domain: "select", service: "select_option" });

  const externalEntity = "button.external_test";
  await page.evaluate((entity) => {
    window.hass.entities[entity] = { platform: "easee" };
    window.hass.states[entity] = { entity_id: entity, state: "unknown", attributes: {} };
    const card = document.querySelectorAll("wattnav-charger-card")[3];
    card._config.remove_goal = entity;
    card.render();
  }, externalEntity);
  await page.locator("wattnav-charger-card").nth(3).locator('[data-action="remove"]').click();
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(1);
  const localTarget = page.locator("wattnav-charger-card").nth(2).locator('select[data-number="number.wattnav_garage_c_target"]');
  await localTarget.selectOption("80");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(2);
  expect(await page.evaluate(() => window.serviceEvents[1])).toMatchObject({
    domain: "wattnav", service: "apply_ev_control",
      data: { entity_id: "number.wattnav_garage_c_target", action: "set_value", value: 80, assignment_id: "vehicle-2", assignment_generation: 2 },
  });
});

test("offers discrete accessible targets while preserving a legacy target until deliberate change", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const targetId = "number.wattnav_garage_c_target";
  await page.evaluate((id) => window.updateHass({ [id]: { ...window.hass.states[id], state: "87" } }), targetId);
  const target = card.locator(`select[data-number="${targetId}"]`);
  await expect(target.locator("option")).toHaveText(["87% · befintligt mål", "60%", "70%", "80%", "90%", "100%"]);
  await expect(target).toHaveValue("87");
  await expect(target).toHaveAttribute("aria-label", "Laddmål i procent");
  await target.selectOption("90");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0])).toMatchObject({
    domain: "wattnav", service: "apply_ev_control",
    data: { entity_id: targetId, action: "set_value", value: 90 },
  });
  await expect(card.locator('[data-action="confirm"]')).toBeVisible();
  expect(await page.evaluate(() => window.serviceEvents.filter((event) => event.data?.action === "press").length)).toBe(0);
});

test("keyboard target navigation snaps legacy values in both directions and keeps bounds", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const targetId = "number.wattnav_garage_c_target";
  const battery = card.locator(".battery[role=slider]");
  for (const [legacy, right, left] of [[87, 90, 80], [75, 80, 70]]) {
    await card.evaluate((node, id) => { node._drafts.delete(id); node._draftAssignments.delete(id); }, targetId);
    await page.evaluate(([entity, value]) => window.updateHass({ [entity]: { ...window.hass.states[entity], state: String(value) } }), [targetId, legacy]);
    await battery.focus();
    await battery.press("ArrowRight");
    await expect(battery).toHaveAttribute("aria-valuenow", String(right));
    await battery.press("ArrowLeft");
    await expect(battery).toHaveAttribute("aria-valuenow", String(left));
    await battery.press("ArrowUp");
    await expect(battery).toHaveAttribute("aria-valuenow", String(right));
    await battery.press("ArrowDown");
    await expect(battery).toHaveAttribute("aria-valuenow", String(left));
  }
  await battery.press("Home");
  await expect(battery).toHaveAttribute("aria-valuenow", "60");
  await battery.press("ArrowLeft");
  await expect(battery).toHaveAttribute("aria-valuenow", "60");
  await battery.press("End");
  await expect(battery).toHaveAttribute("aria-valuenow", "100");
  await battery.press("ArrowRight");
  await expect(battery).toHaveAttribute("aria-valuenow", "100");
  expect(await page.evaluate(() => window.serviceEvents.some((event) => [77, 97].includes(event.data?.value)))).toBe(false);
});

test("profile fields stay hidden until each independently updated entity matches assignment provenance", async ({ page }) => {
  const profile = page.locator("wattnav-profile-card");
  const selectorId = "select.wattnav_garage_f_assignment";
  await page.evaluate((id) => window.updateHass({ [id]: { ...window.hass.states[id], state: "Second vehicle",
    attributes: { ...window.hass.states[id].attributes, wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } } }), selectorId);
  await expect(profile.locator('input[data-number="number.wattnav_garage_f_capacity"]')).toHaveCount(0);
  for (const [suffix, value] of [["capacity", "72"], ["max_power", "9"], ["efficiency", "88"], ["manual_soc", "40"]]) {
    const entity = `number.wattnav_garage_f_${suffix}`;
    await page.evaluate(([id, next]) => window.updateHass({ [id]: { ...window.hass.states[id], state: next,
      attributes: { ...window.hass.states[id].attributes, wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } } }), [entity, value]);
    if (suffix !== "manual_soc") await expect(profile.locator('input[data-number="number.wattnav_garage_f_capacity"]')).toHaveCount(0);
  }
  await expect(profile.locator('input[data-number="number.wattnav_garage_f_capacity"]')).toHaveValue("72");
  await expect(profile).toContainText("Spara fordonsprofil");
});

test("vehicle profile has no assignment selector or charger simulation cap and stacks fields", async ({ page }) => {
  const profile = page.locator("wattnav-profile-card");
  await expect(profile.locator("select.assignment")).toHaveCount(0);
  await expect(profile.locator('input[data-number="number.wattnav_garage_f_charger_limit"]')).toHaveCount(0);
  expect(await profile.locator(".form").evaluate((node) => getComputedStyle(node).gridTemplateColumns.split(" ").length)).toBe(1);
});

test("always renders a read-only guest or unknown vehicle profile", async ({ page }) => {
  await page.evaluate(() => {
    const guest = document.createElement("wattnav-profile-card");
    guest.setConfig({ profile_kind: "guest", title: "Gästbil / okänd" });
    document.querySelector("#profiles").append(guest);
    guest.hass = window.hass;
  });
  const guest = page.locator("wattnav-profile-card").last();
  await expect(guest).toContainText("Gästbil / okänd");
  await expect(guest).toContainText("Ingen batterinivå eller kapacitet antas för gästbilen.");
  await expect(guest.locator("select, input, button")).toHaveCount(0);
});

test("explains guest planning without battery capacity and offers remaining energy or time", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  await expect(guest).toContainText("Gästbilens behov");
  await expect(guest).toContainText("Ingen batterikapacitet eller SOC antas");
  const amount = guest.locator('input[data-number="number.wattnav_garage_b_guest_amount"]');
  await expect(amount).toHaveValue("15");
  await expect(amount).toHaveAttribute("max", "250");
  await expect(guest.locator('input[data-number="number.wattnav_garage_b_capacity"]')).toHaveCount(0);
  const mode = guest.locator('select[data-select="select.wattnav_garage_b_guest_mode"]');
  await expect(mode.locator("option")).toHaveText(["Återstående energi", "Återstående tid"]);
  await mode.selectOption("duration");
  await expect(guest).toContainText("Återstående behov (h)");
  await expect(amount).toHaveAttribute("max", "48");
  expect(await page.evaluate(() => window.serviceEvents.filter((event) => event.data?.action === "press").length)).toBe(0);
});

test("guest ASAP needs no amount control and confirms only an open-ended local plan", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  const strategy = guest.locator('select[data-select="select.wattnav_garage_b_strategy"]');
  await strategy.selectOption("asap");
  await expect(guest).toContainText("ASAP simulerar tidigast möjliga laddkvartar");
  await expect(guest.locator('select[data-select="select.wattnav_garage_b_guest_mode"]')).toHaveCount(0);
  await expect(guest.locator('input[data-number="number.wattnav_garage_b_guest_amount"]')).toHaveCount(0);
  await expect(guest.locator('input[data-number="number.wattnav_garage_b_max_power"]')).toBeVisible();
  await guest.locator('[data-action="confirm"]').click();
  await expect.poll(() => page.evaluate(() => window.serviceEvents.filter((event) =>
    event.data?.action === "press").length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents.some((event) =>
    event.data?.entity_id === "number.wattnav_garage_b_guest_amount"))).toBe(false);
});

test("assignment selector has no unassigned option while preserving its legacy empty selection", async ({ page }) => {
  const legacy = page.locator("wattnav-charger-card").nth(0).locator("select.assignment");
  const options = await legacy.locator("option").allTextContents();
  expect(options).not.toContain("Unassigned");
  await expect(legacy).toHaveValue("");
});

test("guest planning does not require the known-vehicle target control to be scoped", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  const target = await page.evaluate(() => window.chargerConfig[1].target);
  await page.evaluate((entity) => {
    const state = window.hass.states[entity];
    window.updateHass({ [entity]: { ...state,
      attributes: { ...state.attributes, wattnav_assignment_id: "old-vehicle", wattnav_assignment_generation: 0 } } });
  }, target);
  await expect(guest.locator('input[data-number="number.wattnav_garage_b_guest_amount"]')).toBeVisible();
  await expect(guest).toContainText("Gästbilens behov");
});

test("known vehicle readiness keeps its existing behavior when target configuration is omitted", async ({ page }) => {
  const known = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate(() => {
    const card = document.querySelectorAll("wattnav-charger-card")[3];
    card._config.target = undefined;
    card.render();
  });
  await expect(known.locator(".battery")).toBeVisible();
});

test("explains a missing guest deadline entity when finish-by is selected", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  await page.evaluate(() => {
    const card = document.querySelectorAll("wattnav-charger-card")[1];
    const strategy = card._config.strategy;
    card._config.deadline = undefined;
    window.updateHass({ [strategy]: { ...window.hass.states[strategy], state: "finish_by" } });
  });
  await expect(guest.locator('[data-action="confirm"]')).toBeDisabled();
  await expect(guest).toContainText("Gästbilens laddkontroller saknas eller är inte tillgängliga.");
});

for (const scenario of ["missing", "mismatched"]) {
  test(`explains ${scenario} guest controls instead of silently hiding goal controls`, async ({ page }) => {
    const guest = page.locator("wattnav-charger-card").nth(1);
    const entity = await page.evaluate(() => window.chargerConfig[1].guest_amount);
    await page.evaluate(({ entity, scenario }) => {
      if (scenario === "missing") {
        const states = { ...window.hass.states };
        delete states[entity];
        window.hass = { ...window.hass, states };
        window.renderCards();
        return;
      }
      const state = window.hass.states[entity];
      window.updateHass({ [entity]: { ...state,
        attributes: { ...state.attributes, wattnav_assignment_generation: Number(state.attributes.wattnav_assignment_generation) + 1 } } });
    }, { entity, scenario });
    await expect(guest.locator('input[data-number="number.wattnav_garage_b_guest_amount"]')).toHaveCount(0);
    await expect(guest.locator('[data-action="confirm"]')).toBeDisabled();
    await expect(guest).toContainText(scenario === "missing"
      ? "Gästbilens laddkontroller saknas eller är inte tillgängliga."
      : "Gästbilens laddkontroller matchar inte den aktuella tilldelningen ännu.");
  });
}

test("guest goal form stays available with unknown connection and requires explicit confirmation", async ({ page }) => {
  const guest = page.locator("wattnav-charger-card").nth(1);
  const connected = "binary_sensor.wattnav_garage_b_plugged";
  const confirm = guest.locator('[data-action="confirm"]');
  await page.evaluate((entity) => window.updateHass({
    [entity]: { ...window.hass.states[entity], state: "off" },
  }), connected);
  await expect(guest.locator('input[data-number="number.wattnav_garage_b_guest_amount"]')).toBeVisible();
  await expect(confirm).toBeEnabled();

  await page.evaluate((entity) => window.updateHass({
    [entity]: { ...window.hass.states[entity], state: "unavailable" },
  }), connected);
  await expect(confirm).toBeEnabled();
  await confirm.click();
  await expect.poll(() => page.evaluate(() => window.serviceEvents.filter((event) => event.data?.action === "press").length)).toBe(1);
  // Rendering and enabling controls does not create or renew a goal by itself.
  expect(await page.evaluate(() => window.serviceEvents.filter((event) => event.data?.action === "press").length)).toBe(1);
});

test("does not show a vehicle-transition note for the guest or unknown charger", async ({ page }) => {
  const guestCharger = page.locator("wattnav-charger-card").nth(1);
  await page.evaluate(() => {
    const card = document.querySelectorAll("wattnav-charger-card")[1];
    card._assignmentPending = true;
    card.render();
  });
  await expect(guestCharger).not.toContainText("Byter fordon");
});

test("dropdown target draft updates marker and accessible value before delayed service acknowledgement", async ({ page }) => {
  await page.evaluate(() => { window.hass.callService = async () => new Promise(() => {}); });
  const card = page.locator("wattnav-charger-card").nth(2);
  const battery = card.locator(".battery[role=slider]");
  const dropdown = card.locator('select[data-number="number.wattnav_garage_c_target"]');
  await dropdown.selectOption("90");
  await expect(battery).toHaveAttribute("aria-valuenow", "90");
  await expect(battery).toHaveAttribute("aria-valuetext", "90% Mål");
  expect(await battery.locator(".battery-target").getAttribute("style")).toContain("90%");
  await expect(card.locator("[data-target-value]")).toContainText("90%");
  await expect(dropdown).toHaveValue("90");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("SOC quality is suppressed with mismatched assignment provenance", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_f_assignment": { ...window.hass.states["select.wattnav_garage_f_assignment"],
      attributes: { ...window.hass.states["select.wattnav_garage_f_assignment"].attributes,
        wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } },
  }));
  await expect(card.locator(".battery")).toHaveCount(0);
  await expect(card).not.toContainText("Byter fordon");
  await expect(card).not.toContainText("Datakvalitet: Aktuell");
});

test("maps stable goal validation codes to localized safe feedback", async ({ page }) => {
  const result = await page.evaluate(() => {
    const card = document.querySelector("wattnav-charger-card");
    const errors = ["missing_assignment", "assignment_changed", "vehicle_not_connected", "connection_unknown",
      "source_unavailable", "missing_capacity", "missing_soc", "invalid_deadline", "permission_denied", "service_failure"];
    const swedish = errors.map((reason) => card.goalError(new Error(`WATTNAV_CONTROL:${reason}`)));
    window.hass = { ...window.hass, locale: { language: "en" } };
    card.hass = window.hass;
    const english = errors.map((reason) => card.goalError(new Error(`WATTNAV_CONTROL:${reason}`)));
    return { swedish, english, unknown: card.goalError(new Error("private traceback")) };
  });
  expect(result.swedish).toContain("Anslut bilen innan du bekräftar laddmålet.");
  expect(result.swedish).toContain("Ange användbar batterikapacitet i fordonsprofilen.");
  expect(result.swedish).toContain("Behörighet för åtgärden saknas.");
  expect(result.english).toContain("Connect the vehicle before confirming the charging target.");
  expect(result.english).toContain("Permission for this action is missing.");
  expect(result.unknown).toBe("Home Assistant could not confirm the WattNav action.");
});

test("renders structured Home Assistant service rejection in Swedish and English", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate(() => {
    window.hass.callService = async () => { throw new Error("WATTNAV_CONTROL:missing_capacity"); };
  });
  await card.locator('[data-action="edit"]').click();
  await card.locator('[data-action="confirm"]').click();
  await expect(card.getByRole("alert")).toContainText("Ange användbar batterikapacitet i fordonsprofilen.");
  await page.evaluate(() => { window.hass = { ...window.hass, locale: { language: "en" } }; window.renderCards(); });
  await card.locator('[data-action="confirm"]').click();
  await expect(card.getByRole("alert")).toContainText("Enter usable battery capacity in the vehicle profile.");
});

test("supports pointer and keyboard target selection on the battery marker without confirming the goal", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const battery = card.locator(".battery[role=slider]");
  await expect(battery).toHaveAttribute("aria-valuemin", "60");
  const bounds = await battery.boundingBox();
  await page.mouse.move(bounds.x + bounds.width * 0.9, bounds.y + bounds.height / 2);
  await page.mouse.down();
  await page.mouse.move(bounds.x + bounds.width * 0.9, bounds.y + bounds.height / 2);
  await page.mouse.up();
  const targetId = "number.wattnav_garage_c_target";
  await expect(card.locator(`select[data-number="${targetId}"]`)).toHaveValue("90");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0].data)).toMatchObject({ entity_id: targetId, action: "set_value", value: 90 });
  await battery.focus();
  await battery.press("ArrowLeft");
  await expect(battery).toHaveAttribute("aria-valuenow", "80");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(2);
  expect(await page.evaluate(() => window.serviceEvents[1].data.value)).toBe(80);
  expect(await page.evaluate(() => window.serviceEvents.some((event) => event.data?.action === "press"))).toBe(false);
});

test("pointer cancellation restores the prior target without writing or confirming", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const battery = card.locator(".battery[role=slider]");
  const targetId = "number.wattnav_garage_c_target";
  const bounds = await battery.boundingBox();
  await page.mouse.move(bounds.x + bounds.width * 0.5, bounds.y + bounds.height / 2);
  await page.mouse.down();
  await page.mouse.move(bounds.x + bounds.width * 0.9, bounds.y + bounds.height / 2);
  await battery.evaluate((node) => node.dispatchEvent(new PointerEvent("pointercancel", { pointerId: 1, bubbles: true })));
  await page.mouse.up();
  await expect(card.locator(`select[data-number="${targetId}"]`)).toHaveValue("75");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("shows a pending assignment transition and suppresses old vehicle data until confirmation", async ({ page }) => {
  await page.evaluate(() => { window.serviceDelay = 200; });
  const card = page.locator("wattnav-charger-card").nth(2);
  const assignment = card.locator("select.assignment");
  const pendingWrite = assignment.selectOption({ label: "Second vehicle" });
  await expect(card).toContainText("Byter fordon");
  await expect(card.locator(".battery")).toHaveCount(0);
  await expect(assignment).toHaveAttribute("aria-busy", "true");
  await expect(assignment).toBeFocused();
  await pendingWrite;
  await expect(card).not.toContainText("Byter fordon");
  await expect(card.locator(".battery")).toBeVisible();
  await expect(card.locator("[data-feedback]")).toHaveCount(0);
});

test("ignores a conflicting rapid reassignment while the authoritative transition is pending", async ({ page }) => {
  await page.evaluate(() => { window.serviceDelay = 120; });
  const card = page.locator("wattnav-charger-card").nth(2);
  const assignment = card.locator("select.assignment");
  const firstWrite = assignment.selectOption("Second vehicle");
  await expect(card).toContainText("Byter fordon");
  await assignment.selectOption("Third vehicle");
  await expect(assignment).toHaveValue("Second vehicle");
  await firstWrite;
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0].data.option)).toBe("Second vehicle");
});

test("failed and timed-out assignments recover without stale vehicle fields while charger observations remain visible", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const selector = card.locator("select.assignment");
  await page.evaluate(() => { window.failNextService = true; });
  await selector.selectOption("Second vehicle");
  await expect(selector).toHaveValue("Vehicle — exceptionally long registered name for readability checks");
  await expect(card.locator(".battery")).toBeVisible();
  await expect(card.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await page.evaluate(() => { window.hass.callService = async () => new Promise((resolve) => { window.resolveLateAssignment = resolve; }); });
  const pending = selector.selectOption("Third vehicle");
  await expect(card.locator(".battery")).toHaveCount(0);
  await expect(card).toContainText("Väntar på schemalagd laddning");
  await expect(card.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await page.clock.fastForward(15000);
  await expect(card.locator(".battery")).toBeVisible();
  await expect(selector).toHaveValue("Vehicle — exceptionally long registered name for readability checks");
  expect(await card.evaluate((node) => node._pending.size)).toBe(0);
  await page.evaluate(() => { window.resolveLateAssignment(); });
  await page.clock.runFor(0);
  expect(await card.evaluate((node) => node._pending.size)).toBe(0);
  await page.evaluate(() => {
    window.hass.callService = async (domain, service, data) => {
      window.serviceEvents.push({ domain, service, data });
      return new Promise((resolve) => { window.resolveNextAssignment = resolve; });
    };
  });
  await selector.selectOption("Third vehicle");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await card.evaluate((node) => node._pending.size)).toBe(1);
  await page.evaluate(() => { window.resolveLateAssignment(); });
  await page.clock.runFor(0);
  expect(await card.evaluate((node) => node._pending.size)).toBe(1);
  await page.evaluate(() => { window.resolveNextAssignment(); });
  await page.clock.runFor(0);
  expect(await card.evaluate((node) => node._pending.size)).toBe(0);
  await expect(card).toContainText("Byter fordon");
  await expect(card.locator(".battery")).toHaveCount(0);
  void pending;
});

test("hides vehicle data on both boxes of an externally reported assignment swap", async ({ page }) => {
  const first = page.locator("wattnav-charger-card").nth(2);
  const second = page.locator("wattnav-charger-card").nth(4);
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_c_assignment": { ...window.hass.states["select.wattnav_garage_c_assignment"], state: "Third vehicle", attributes: { ...window.hass.states["select.wattnav_garage_c_assignment"].attributes, wattnav_assignment_id: "vehicle-4", wattnav_assignment_generation: 2 } },
    "select.wattnav_garage_e_assignment": { ...window.hass.states["select.wattnav_garage_e_assignment"], state: "Vehicle — exceptionally long registered name for readability checks", attributes: { ...window.hass.states["select.wattnav_garage_e_assignment"].attributes, wattnav_assignment_id: "vehicle-2", wattnav_assignment_generation: 2 } },
  }));
  await expect(first.locator(".battery")).toHaveCount(0);
  await expect(second.locator(".battery")).toHaveCount(0);
  await expect(first.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await expect(second.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
});

test("groups diagnostics, localizes technical states, and keeps quarter details out of diagnostics", async ({ page }) => {
  await page.evaluate(() => {
    window.hass = { ...window.hass, locale: { language: "en" } };
    const state = window.hass.states["sensor.wattnav_plan"];
    window.updateHass({ [state.entity_id]: { ...state, state: "no_goals" } });
  });
  const diagnostics = page.locator("wattnav-diagnostics-card");
  await expect(diagnostics).toContainText("Planning and electricity prices");
  await expect(diagnostics).toContainText("Load monitor");
  await expect(diagnostics).toContainText("Charging boxes");
  await expect(diagnostics).toContainText("Assigned vehicles and SOC");
  await expect(diagnostics).toContainText("no goals");
  await expect(diagnostics).not.toContainText("no_goals");
  await expect(diagnostics).not.toContainText("Quarter table");
  await expect(diagnostics).not.toContainText("energy_kwh_by_ev");
});

test("keeps phase bars on a fixed 25 A scale when phase values or reported limits change", async ({ page }) => {
  const overview = page.locator("wattnav-overview-card");
  expect(await overview.locator(".phase .track i").first().evaluate((node) => node.style.width)).toBe("65.2%");
  await page.evaluate(() => window.updateHass({
    "sensor.wattnav_load_limit": { entity_id: "sensor.wattnav_load_limit", state: "unavailable", attributes: { unit_of_measurement: "A" } },
    "sensor.wattnav_load_l1": { entity_id: "sensor.wattnav_load_l1", state: "1.3", attributes: { unit_of_measurement: "A" } },
    "sensor.wattnav_load_l2": { entity_id: "sensor.wattnav_load_l2", state: "3.4", attributes: { unit_of_measurement: "A" } },
    "sensor.wattnav_load_l3": { entity_id: "sensor.wattnav_load_l3", state: "1.7", attributes: { unit_of_measurement: "A" } },
  }));
  expect(await overview.locator(".phase .track i").nth(0).evaluate((node) => node.style.width)).toBe("5.2%");
  expect(await overview.locator(".phase .track i").nth(1).evaluate((node) => node.style.width)).toBe("13.6%");
  expect(await overview.locator(".phase .track i").nth(2).evaluate((node) => node.style.width)).toBe("6.8%");
  await expect(overview.locator(".phase .track").nth(0)).toHaveAttribute("aria-label", "L1: 1,3 A / 25 A");
  await page.evaluate(() => window.updateHass({
    "sensor.wattnav_load_l3": { entity_id: "sensor.wattnav_load_l3", state: "5.7", attributes: { unit_of_measurement: "A" } },
    "sensor.wattnav_load_limit": { entity_id: "sensor.wattnav_load_limit", state: "32", attributes: { unit_of_measurement: "A" } },
  }));
  expect(await overview.locator(".phase .track i").nth(0).evaluate((node) => node.style.width)).toBe("5.2%");
  expect(await overview.locator(".phase .track i").nth(1).evaluate((node) => node.style.width)).toBe("13.6%");
  expect(await overview.locator(".phase .track i").nth(2).evaluate((node) => node.style.width)).toBe("22.8%");
  await page.evaluate(() => window.updateHass({
    "sensor.wattnav_load_l2": { entity_id: "sensor.wattnav_load_l2", state: "unavailable", attributes: { unit_of_measurement: "A" } },
  }));
  await expect(overview.locator(".phase").nth(1)).toContainText("Okänd");
  expect(await overview.locator(".phase .track i").nth(1).evaluate((node) => node.style.width)).toBe("0%");
  await expect(overview.locator(".phase .track").nth(1)).toHaveAttribute("aria-label", "L2: Okänd / 25 A");
});

test("keeps Lastvakt labels and readings visible without freshness or source-quality annotations", async ({ page }) => {
  const overview = page.locator("wattnav-overview-card");
  await expect(overview.locator(".metrics .metric-label")).toHaveText([
    "Nätimport", "Faktisk total laddeffekt", "Pristäckning", "Simulerad effektgräns", "Planeringshorisont", "Planstatus",
  ]);
  await expect(overview.locator(".phase-label")).toHaveText(["L1", "L2", "L3"]);
  await expect(overview.locator(".phase .track").first()).toHaveCSS("height", "20px");
  await expect(overview.locator(".phase .track").first()).toHaveAttribute("aria-label", "L1: 16,3 A / 25 A");
  await expect(overview).not.toContainText("Källkvalitet");
  await expect(overview).not.toContainText("Observerad");
  await expect(overview).not.toContainText("Senast rapporterat");
  await expect(overview.locator(".phase-heading .help")).toHaveAttribute("data-help", /fast 25 A-skala/);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  for (const width of [390, 768, 1280, 1920]) {
    await page.setViewportSize({ width, height: 1000 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }

  await page.evaluate(() => window.updateHass({
    "sensor.wattnav_load_l1": {
      ...window.hass.states["sensor.wattnav_load_l1"], state: "1.3",
      attributes: { ...window.hass.states["sensor.wattnav_load_l1"].attributes, ha_observed_at: "2027-03-28T00:02:00Z" },
    },
  }));
  await expect(overview.locator(".phase").nth(0)).toContainText("1,3 A");
  await expect(overview).not.toContainText("01:02");
  expect(await overview.locator(".phase .track i").nth(0).evaluate((node) => node.style.width)).toBe("5.2%");
  await expect(overview.locator(".phase").nth(1)).toContainText("12,6 A");
  expect(await overview.locator(".phase .track i").nth(1).evaluate((node) => node.style.width)).toBe("50.4%");

  await page.evaluate(() => window.updateHass({
    "sensor.wattnav_load_import": {
      ...window.hass.states["sensor.wattnav_load_import"], state: "2.03",
      attributes: { ...window.hass.states["sensor.wattnav_load_import"].attributes, ha_observed_at: "2027-03-28T00:03:00Z" },
    },
  }));
  await expect(overview.locator(".load-metric").first()).toContainText("2,03 kW");
  await expect(overview).not.toContainText("01:03");
  await expect(overview.locator(".phase").nth(0)).toContainText("1,3 A");
});

test("shows labeled charger observations and keeps guest explanations available without showing them persistently", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await expect(card.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await expect(card.locator(".metric-label").nth(1)).toContainText("Sessionsenergi");
  await expect(card.locator(".metric strong").first()).toHaveText("6,72 kW");
  const powerHelp = card.locator('.help[aria-describedby="charger-power-description"]');
  await expect(powerHelp).toHaveAttribute("data-help", /inte ett laddmål/);
  await expect(card.locator("#charger-power-description")).toBeHidden();

  const guest = page.locator("wattnav-charger-card").nth(1);
  await expect(guest.locator(".metric-label").first()).toContainText("Faktisk laddeffekt");
  await expect(guest.locator(".metric strong").first()).toHaveText("0 kW");
  await expect(guest.locator('.help[aria-describedby="charger-power-description"]')).toHaveAccessibleDescription(/inte ett laddmål/);
});

test("keeps the dedicated Lastvakt card free of observation details", async ({ page }) => {
  await page.evaluate(() => {
    const card = document.createElement("wattnav-lastvakt-card");
    card.dataset.testLastvakt = "true";
    card.setConfig(document.querySelector("wattnav-overview-card")._config.lastvakt);
    card.hass = window.hass;
    document.body.append(card);
  });
  const load = page.locator('wattnav-lastvakt-card[data-test-lastvakt="true"]');
  await expect(load.locator(".phase-label")).toHaveText(["L1", "L2", "L3"]);
  await expect(load.locator(".phase .track").first()).toHaveAttribute("aria-label", "L1: 16,3 A / 25 A");
  await expect(load.locator(".phase-heading .help").first()).toHaveAttribute("data-help", /fast 25 A-skala/);
  await expect(load.locator(".metric-label").first()).toContainText("Import");
  await expect(load.locator(".metric .help")).toHaveCount(0);
  await expect(load).not.toContainText("Källkvalitet");
  await expect(load).not.toContainText("23:54");
});

test("renders the custom compass geometry and transparent bolt at 16, 24 and 48 px", async ({ page }) => {
  const icons = page.locator("#icons svg");
  await expect(icons).toHaveCount(3);
  expect(await icons.evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().width))).toEqual([16, 24, 48]);
  const samples = await page.evaluate(async () => {
    const icon = await window.customIconsets.wattnav("compass");
    const results = [];
    for (const size of [16, 24, 48]) {
      const canvas = document.createElement("canvas"); canvas.width = canvas.height = size;
      const context = canvas.getContext("2d"); context.fillStyle = "#16827f";
      context.scale(size / 256, size / 256);
      const path = new Path2D(icon.path);
      context.fill(path, "nonzero");
      const sample = (x, y) => [...context.getImageData(Math.round(x / 256 * size), Math.round(y / 256 * size), 1, 1).data];
      const boltClearPixels = [];
      for (let y = 100; y <= 148; y += 8) for (let x = 108; x <= 148; x += 8) if (sample(x, y)[3] === 0) boltClearPixels.push([x, y]);
      results.push({ size, body: sample(185, 128), boltClearPixels, wind: [context.isPointInPath(path, 140 / 256 * size, 128 / 256 * size, "nonzero"), context.isPointInPath(path, 140 / 256 * size, 128 / 256 * size, "evenodd")], center: sample(128, 128), north: sample(128, 35), south: sample(128, 220), west: sample(35, 128), east: sample(220, 128), northJoin: sample(128, 49), southJoin: sample(128, 207), westJoin: sample(49, 128), eastJoin: sample(207, 128), corner: sample(8, 8) });
    }
    return results;
  });
  for (const result of samples) {
    expect(result.body[3], `${result.size}px compass body: ${JSON.stringify(result)}`).toBeGreaterThan(200);
    expect(result.center[3], `${result.size}px center dot`).toBeGreaterThan(10);
    if (result.size >= 24) expect(result.boltClearPixels.length, `${result.size}px bolt negative space; ${JSON.stringify(result)}`).toBeGreaterThan(2);
    for (const direction of ["north", "south", "west", "east"]) expect(result[direction][3], `${result.size}px ${direction} marker`).toBeGreaterThan(result.size === 48 ? 100 : 0);
    for (const direction of ["northJoin", "southJoin", "westJoin", "eastJoin"]) expect(result[direction][3], `${result.size}px ${direction} marker/body join`).toBeGreaterThan(result.size === 16 ? 40 : 180);
    expect(result.corner[3], `${result.size}px transparent area`).toBe(0);
  }
});

test("keeps confirmed plan identity tied to the current assignment and generation", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await expect(card).toContainText("8,60 kWh");
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_d_assignment": { entity_id: "select.wattnav_garage_d_assignment", state: "Second vehicle", attributes: { options: ["Second vehicle"], wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } },
  }));
  await expect(card).not.toContainText("Byter fordon … fordonsdata visas när tilldelningen har bekräftats.");
  await expect(card).not.toContainText("8,60 kWh");
  const planner = page.locator("wattnav-planner-card");
  await expect(planner).toContainText("Biltilldelningen har ändrats. Laddmålet behöver bekräftas på nytt.");
  expect(await planner.locator("svg.chart text title").allTextContents()).not.toContain("EV 1");
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_d_assignment": { entity_id: "select.wattnav_garage_d_assignment", state: "Vehicle — exceptionally long registered name for readability checks", attributes: { options: ["Vehicle — exceptionally long registered name for readability checks"], wattnav_assignment_id: "vehicle-3", wattnav_assignment_generation: 3 } },
  }));
  await expect(card).not.toContainText("8,60 kWh");
});

test("does not continue confirmation after an in-flight draft write crosses an assignment update", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await card.locator('[data-action="edit"]').click();
  await page.evaluate(() => { window.serviceDelay = 80; });
  const target = card.locator('select[data-number="number.wattnav_garage_d_target"]');
  await target.selectOption("80");
  const finish = card.locator('[data-action="confirm"]');
  await finish.click();
  await page.waitForTimeout(15);
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_d_assignment": { entity_id: "select.wattnav_garage_d_assignment", state: "Second vehicle", attributes: { options: ["Second vehicle"], wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } },
  }));
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents.map((event) => [event.domain, event.service, event.data.entity_id, event.data.assignment_id, event.data.assignment_generation]))).toEqual([
    ["wattnav", "apply_ev_control", "number.wattnav_garage_d_target", "vehicle-3", 1],
  ]);
});

test("does not send profile save after the assignment changes during a profile write", async ({ page }) => {
  const profile = page.locator("wattnav-profile-card");
  await page.evaluate(() => { window.serviceDelay = 80; });
  const capacity = profile.locator('input[data-number="number.wattnav_garage_f_capacity"]');
  await capacity.fill("72");
  await profile.locator('[data-action="save"]').click();
  await page.waitForTimeout(15);
  await page.evaluate(() => window.updateHass({
    "select.wattnav_garage_f_assignment": { entity_id: "select.wattnav_garage_f_assignment", state: "Third vehicle", attributes: { options: ["Third vehicle"], wattnav_assignment_id: "vehicle-next", wattnav_assignment_generation: 2 } },
  }));
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents.map((event) => [event.domain, event.service, event.data.entity_id, event.data.assignment_id, event.data.assignment_generation]))).toEqual([
    ["wattnav", "apply_ev_control", "number.wattnav_garage_f_capacity", "vehicle-5", 1],
  ]);
});

test("distinguishes measured, manual, stale and guest already-satisfied goals", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "manual_estimate", confirmation_basis: "manual_estimate" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, confirmation_basis: "manual_estimate" } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).toContainText("Inget ytterligare beräknat laddbehov");
  await expect(card).not.toContainText("Målet uppnått");
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "measured", confirmation_basis: "measured" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, confirmation_basis: "measured" } : goal);
    window.updateHass({
      "sensor.wattnav_garage_f_soc": { entity_id: "sensor.wattnav_garage_f_soc", state: "88", attributes: { data_quality: "stale" } },
      "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } },
    });
  });
  await expect(card).toContainText("Ingen ytterligare beräknad laddning behövs – ej verifierat");
  const guest = page.locator("wattnav-charger-card").nth(1);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = [...plan.attributes.goals, { charger_id: "entry-guest", assignment_id: "guest", assignment_generation: 1, alias: "EV guest", status: "guest", strategy: "economic", confirmation_basis: "guest_need", target_pct: null }];
    const goal_summary = [...plan.attributes.goal_summary, { charger_id: "entry-guest", assignment_id: "guest", assignment_generation: 1, alias: "EV guest", plan_outcome: "already_satisfied", strategy: "economic", confirmation_basis: "guest_need", planned_kwh: 0, unmet_kwh: 0, estimated_cost_sek: 0 }];
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(guest).toContainText("Gästbilens energimål uppnått i simuleringen");
});

test("follows the current SOC basis after a manually confirmed goal is recalculated", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "manual_estimate", confirmation_basis: "manual_estimate" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, confirmation_basis: "manual_estimate", soc_basis: "manual_estimate",
        plan_outcome: "already_satisfied", planned_kwh: 0, unmet_kwh: 0 } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).not.toContainText("Planen använder manuellt uppskattad SOC");
  await expect(card).toContainText("Inget ytterligare beräknat laddbehov");

  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "measured", confirmation_basis: "manual_estimate" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, confirmation_basis: "manual_estimate", soc_basis: "measured", soc_quality: "fresh",
        soc_measured_at: "2027-03-27T23:59:00Z", plan_outcome: "already_satisfied",
        planned_kwh: 0, unmet_kwh: 0 } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).not.toContainText("Planen använder");
  await expect(card).toContainText("Målet uppnått");
  await expect(card).not.toContainText("manuellt angiven SOC");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("latest reported SOC can yield zero planned energy without claiming verified achievement", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "reported_soc", confirmation_basis: "reported_soc" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "reported_soc", soc_basis: "reported_soc",
        soc_quality: "unknown_timestamp", soc_measured_at: null,
        plan_outcome: "already_satisfied", planned_kwh: 0, unmet_kwh: 0 } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).not.toContainText("senast rapporterad SOC");
  await expect(card).toContainText("Inget ytterligare beräknat laddbehov");
  await expect(card).toContainText("ej verifierat");
  await expect(card).not.toContainText("Målet uppnått");
  await expect(card.locator(".stack > .pill").first()).not.toHaveClass(/good/);
});

test("does not claim verified achievement when the plan rejects future-dated SOC", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "soc_unconfirmed", confirmation_basis: null } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, plan_outcome: "unavailable", soc_basis: null, soc_quality: "future_timestamp",
        soc_measured_at: "2027-03-28T00:01:00Z", planned_kwh: null, unmet_kwh: null } : goal);
    const soc = window.hass.states["sensor.wattnav_garage_f_soc"];
    window.updateHass({
      "sensor.wattnav_garage_f_soc": { ...soc, state: "88", attributes: { ...soc.attributes,
        data_quality: "fresh", measured_at: "2027-03-28T00:01:00Z", observed_at: "2027-03-28T00:00:00Z",
      } },
      "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } },
    });
  });
  await expect(card).toContainText("Ingen genomförbar plan: SOC saknas eller är otillgänglig");
  await expect(card).not.toContainText("Målet uppnått");

  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "measured", confirmation_basis: "measured" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, plan_outcome: "already_satisfied", soc_basis: "measured", soc_quality: "fresh",
        soc_measured_at: "2027-03-27T23:59:00Z", planned_kwh: 0, unmet_kwh: 0 } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).toContainText("Målet uppnått");
});

test("shows that an aged Easee connection pauses but retains the confirmed goal", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "connection_paused", confirmation_basis: "measured" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "connection_paused", plan_outcome: "unavailable",
        planned_kwh: null, unmet_kwh: null } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan,
      attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).toContainText("Ingen genomförbar plan: Laddmålet finns kvar och väntar på aktuella Easee-värden");
  await expect(card).not.toContainText("Målet uppnått");
});

test("omits the repeated reconfirmation note from the charger summary", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(5);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "reconfirm_connection", confirmation_basis: "measured" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-achieved"
      ? { ...goal, status: "reconfirm_connection", plan_outcome: "unavailable", planned_kwh: null, unmet_kwh: null } : goal);
    window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } } });
  });
  await expect(card).not.toContainText("Ingen genomförbar plan");
  await expect(card).not.toContainText("Anslutningen behöver bekräftas igen");
});

test("compares a confirmed UTC deadline with the equivalent HA-local deadline", async ({ page }) => {
  await page.clock.install({ time: new Date("2027-03-28T04:00:00Z") });
  const card = page.locator("wattnav-charger-card").nth(3);
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const goals = plan.attributes.goals.map((goal) => goal.charger_id === "entry-charging"
      ? { ...goal, status: "measured", strategy: "finish_by", departure: "2027-03-28T05:30:00+00:00" } : goal);
    const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-charging"
      ? { ...goal, strategy: "finish_by" } : goal);
    window.updateHass({
      "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } },
      "select.wattnav_garage_d_strategy": { entity_id: "select.wattnav_garage_d_strategy", state: "finish_by", attributes: { options: ["economic", "finish_by", "asap"], wattnav_assignment_id: "vehicle-3", wattnav_assignment_generation: 1 } },
      "datetime.wattnav_garage_d_deadline": { entity_id: "datetime.wattnav_garage_d_deadline", state: "2027-03-28T07:30:00+02:00", attributes: { wattnav_assignment_id: "vehicle-3", wattnav_assignment_generation: 1 } },
    });
  });
  await expect(card).not.toContainText("Ändringar är ännu inte bekräftade");
  await card.locator('[data-action="edit"]').click();
  await expect(card).not.toContainText("Ändringar är ännu inte bekräftade");
  const deadline = card.locator('[data-action="open-deadline-picker"]');
  await expect(deadline).toContainText("07:30");
  await deadline.click();
  const picker = card.locator("[data-deadline-picker]");
  await picker.locator("[data-deadline-hour-next]").click();
  await picker.locator("[data-deadline-minute]").selectOption("15");
  await picker.locator("[data-deadline-confirm]").click();
  await expect(picker).not.toBeVisible();
  await page.evaluate(() => window.updateHass({
    "datetime.wattnav_garage_d_deadline": { entity_id: "datetime.wattnav_garage_d_deadline", state: "2027-03-28T08:15:00+02:00", attributes: { wattnav_assignment_id: "vehicle-3", wattnav_assignment_generation: 1 } },
  }));
  await card.locator('[data-action="close"]').click();
  await expect(card).toContainText("Ändringar är ännu inte bekräftade");
  for (const strategy of ["economic", "asap"]) {
    await page.evaluate((value) => {
      const plan = window.hass.states["sensor.wattnav_plan"];
      const goals = plan.attributes.goals.map((goal) => {
        if (goal.charger_id !== "entry-charging") return goal;
        const next = { ...goal, strategy: value };
        delete next.departure;
        return next;
      });
      const goal_summary = plan.attributes.goal_summary.map((goal) => goal.charger_id === "entry-charging" ? { ...goal, strategy: value } : goal);
      window.updateHass({
        "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, goals, goal_summary } },
        "select.wattnav_garage_d_strategy": { entity_id: "select.wattnav_garage_d_strategy", state: value, attributes: { options: ["economic", "finish_by", "asap"] } },
      });
    }, strategy);
    await expect(card).not.toContainText("Ändringar är ännu inte bekräftade");
  }
});

test("resizes the planner SVG after layout and keeps 24/48-hour timelines proportional", async ({ page }) => {
  const planner = page.locator("wattnav-planner-card");
  const chart = planner.locator("svg.chart");
  for (const width of [390, 768, 1280, 1920, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(() => chart.evaluate((node) => Math.abs(node.getBoundingClientRect().width - node.viewBox.baseVal.width) / Math.max(node.getBoundingClientRect().width, 1))).toBeLessThan(0.02);
    await expect.poll(() => chart.evaluate((node) => node.getBoundingClientRect().height)).toBeGreaterThan(220);
    const dimensions = await chart.evaluate((node) => ({ width: node.getBoundingClientRect().width, height: node.getBoundingClientRect().height, font: Number(node.querySelector(".chart-label").getAttribute("font-size")) }));
    expect(dimensions.height).toBeLessThan(330);
    expect(dimensions.font).toBeLessThanOrEqual(13);
  }
  await page.evaluate(() => {
    const plan = window.hass.states["sensor.wattnav_plan"];
    const start = Date.parse("2027-03-27T23:00:00Z");
    for (const count of [96, 192]) {
      const timeline = Array.from({ length: count }, (_, index) => ({
        start_utc: new Date(start + index * 900000).toISOString(),
        price_sek_kwh: index === 4 ? -0.2 : index === 5 ? null : 0.1,
        energy_kwh_by_ev: { "EV 1": index % 20 < 4 ? 0.7 : 0 },
      }));
      window.updateHass({ "sensor.wattnav_plan": { ...plan, attributes: { ...plan.attributes, timeline } } });
      const node = document.querySelector("wattnav-planner-card").shadowRoot.querySelector("svg.chart");
      if (node.querySelectorAll("rect.price-bar").length !== count - 1) throw new Error(`expected ${count - 1} known prices`);
      if (node.querySelectorAll("line.slot-gap").length !== 1) throw new Error("unknown price interval was filled");
    }
  });
});

test("keeps active charger input and DOM identity through unrelated HA updates", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await card.locator('[data-action="edit"]').click();
  const input = card.locator('select[data-number="number.wattnav_garage_d_target"]');
  await input.focus();
  await input.evaluate((node) => { node.value = "80"; node.dispatchEvent(new Event("input", { bubbles: true })); });
  const identity = await input.elementHandle();
  await page.evaluate(() => window.updateHass({ "sensor.wattnav_network_import": { entity_id: "sensor.wattnav_network_import", state: "2.03", attributes: { unit_of_measurement: "kW" } } }));
  const replacement = card.locator('select[data-number="number.wattnav_garage_d_target"]');
  await expect(replacement).toHaveValue("80");
  expect(await replacement.evaluate((node, original) => node === original, identity)).toBe(true);
  await expect(replacement).toBeFocused();
});

test("preserves pending drafts across dependent updates and drops them on assignment swap", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await card.locator('[data-action="edit"]').click();
  const target = card.locator('select[data-number="number.wattnav_garage_d_target"]');
  await target.evaluate((node) => { node.value = "80"; node.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.evaluate(() => window.updateHass({ "sensor.wattnav_garage_d_soc": { entity_id: "sensor.wattnav_garage_d_soc", state: "66", attributes: { data_quality: "fresh" } } }));
  await expect(card.locator('select[data-number="number.wattnav_garage_d_target"]')).toHaveValue("80");
  await page.evaluate(() => {
    const target = document.querySelectorAll("wattnav-charger-card")[3].shadowRoot.querySelector('select[data-number="number.wattnav_garage_d_target"]');
    target.dispatchEvent(new Event("change", { bubbles: true }));
    window.updateHass({
      "select.wattnav_garage_d_assignment": { entity_id: "select.wattnav_garage_d_assignment", state: "Second vehicle", attributes: { options: ["Guest / unknown", "Vehicle — exceptionally long registered name for readability checks", "Second vehicle", "Third vehicle"], wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } },
    });
  });
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
  await expect(card.locator('select[data-number="number.wattnav_garage_d_target"]')).toHaveCount(0);
  await expect(card).not.toContainText("Byter fordon");
  await card.locator("select.assignment").selectOption("Third vehicle");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0].data.entity_id)).toBe("select.wattnav_garage_d_assignment");
});

test("reports failed target actions without turning an absent target into a zero write", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const target = card.locator('select[data-number="number.wattnav_garage_c_target"]');
  await page.evaluate(() => { window.failNextService = true; });
  await target.selectOption("90");
  await expect(card).toContainText("Home Assistant kunde inte bekräfta WattNav-åtgärden.");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("deduplicates rapid edits and keeps quarter table expanded during updates", async ({ page }) => {
  const planner = page.locator("wattnav-planner-card");
  const table = planner.locator("details");
  await table.locator("summary").click();
  await page.evaluate(() => { window.serviceDelay = 100; });
  await planner.locator('input[data-number="number.wattnav_budget"]').fill("12");
  const input = planner.locator('input[data-number="number.wattnav_budget"]');
  await input.dispatchEvent("change");
  await input.dispatchEvent("change");
  await input.fill("13");
  await input.dispatchEvent("change");
  await page.evaluate(() => window.updateHass({ "sensor.wattnav_actual_ev_power": { entity_id: "sensor.wattnav_actual_ev_power", state: "7.11", attributes: { unit_of_measurement: "kW" } } }));
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(2);
  expect(await page.evaluate(() => window.serviceEvents.map((event) => event.data.value))).toEqual([12, 13]);
  await expect(planner.locator("details")).toHaveAttribute("open", "");
});

test("renders a three-box overview with readable synthetic vehicle assignments", async ({ page }) => {
  await page.evaluate(() => window.showThreeChargerView());
  await expect(page.locator("wattnav-charger-card")).toHaveCount(3);
  await expect(page.locator("wattnav-charger-card").nth(0)).toContainText("Volkswagen ID.4");
  await expect(page.locator("wattnav-charger-card").nth(1)).toContainText("Peugeot e-2008");
  await expect(page.locator("wattnav-charger-card").nth(2)).toContainText("Guest / unknown");
  await page.setViewportSize({ width: 390, height: 1000 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("opens an accessible date-free mobile deadline picker and confirms the selected time", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  const card = page.locator("wattnav-charger-card").nth(2);
  const deadline = card.locator('[data-action="open-deadline-picker"]');
  await expect(deadline).toBeVisible();
  await expect(deadline).toHaveAccessibleName("Öppna tidsväljaren: 07:30");
  await expect(deadline).toHaveAccessibleDescription("Europe/Stockholm · inom 24 timmar");
  await expect(card.locator('input[type="time"]')).toHaveCount(0);
  await expect(card.locator('input[type="date"]')).toHaveCount(0);
  await expect(deadline).toContainText("07:30");
  const bounds = await deadline.boundingBox();
  expect(bounds.width).toBeGreaterThan(300);
  expect(await deadline.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
  await deadline.scrollIntoViewIfNeeded();
  await mkdir(screenshotDir, { recursive: true });
  await card.screenshot({ path: `${screenshotDir}/charger-deadline-390.png`, animations: "disabled", caret: "hide" });
  await page.screenshot({ path: `${screenshotDir}/charger-deadline-390-viewport.png`, animations: "disabled", caret: "hide" });
  await expect(page).toHaveScreenshot("charger-deadline-390-viewport.png", { animations: "disabled", caret: "hide", maxDiffPixelRatio: 0.02, threshold: 0.18 });
  await deadline.focus();
  await deadline.press("Enter");
  const picker = card.locator("[data-deadline-picker]");
  await expect(picker).toBeVisible();
  expect(await picker.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await expect(deadline).toHaveAttribute("aria-expanded", "true");
  await expect(picker.locator("[data-deadline-hour]")).toHaveText("07");
  await expect(picker.locator("[data-deadline-minute] option")).toHaveText(["00", "15", "30", "45"]);
  await picker.locator("[data-deadline-hour-next]").click();
  await picker.locator("[data-deadline-minute]").selectOption("15");
  await picker.locator("[data-deadline-confirm]").click();
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0])).toMatchObject({
    domain: "wattnav", service: "apply_ev_control",
    data: { entity_id: "datetime.wattnav_garage_c_deadline", action: "set_value", time: "08:15", assignment_id: "vehicle-2", assignment_generation: 1 },
  });
});

test("reselecting a stale deadline clock time is sent as a new local-time request", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  await page.evaluate(() => window.updateHass({
    "datetime.wattnav_garage_c_deadline": { entity_id: "datetime.wattnav_garage_c_deadline", state: "2000-03-28T07:30:00+02:00", attributes: { wattnav_assignment_id: "vehicle-2", wattnav_assignment_generation: 1 } },
  }));
  const deadline = card.locator('[data-action="open-deadline-picker"]');
  await expect(deadline).toContainText("07:30");
  await deadline.click();
  await card.locator("[data-deadline-confirm]").click();
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0].data)).toMatchObject({
    entity_id: "datetime.wattnav_garage_c_deadline", action: "set_value", time: "07:30",
    assignment_id: "vehicle-2", assignment_generation: 1,
  });
});

test("supports keyboard navigation and cancels the deadline picker without submitting", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const deadline = card.locator('[data-action="open-deadline-picker"]');
  await deadline.focus();
  await deadline.press("Enter");
  const picker = card.locator("[data-deadline-picker]");
  const hour = picker.locator("[data-deadline-hour]");
  await expect(hour).toBeFocused();
  await hour.press("ArrowUp");
  await expect(hour).toHaveText("08");
  await hour.press("ArrowDown");
  await expect(hour).toHaveText("07");
  await picker.locator("[data-deadline-cancel]").click();
  await expect(picker).not.toBeVisible();
  await expect(deadline).toBeFocused();
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("wraps deadline hours in both directions and keeps the picker inline", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  await page.evaluate(() => window.updateHass({
    "datetime.wattnav_garage_c_deadline": { entity_id: "datetime.wattnav_garage_c_deadline", state: "2027-03-28T23:30:00+02:00", attributes: { wattnav_assignment_id: "vehicle-2", wattnav_assignment_generation: 1 } },
  }));
  await card.locator('[data-action="open-deadline-picker"]').click();
  const picker = card.locator("[data-deadline-picker]");
  const hour = picker.locator("[data-deadline-hour]");
  await expect(hour).toHaveText("23");
  await picker.locator("[data-deadline-hour-next]").click();
  await expect(hour).toHaveText("00");
  await picker.locator("[data-deadline-hour-previous]").click();
  await expect(hour).toHaveText("23");
  await hour.focus();
  await hour.press("ArrowUp");
  await expect(hour).toHaveText("00");
  await hour.press("ArrowDown");
  await expect(hour).toHaveText("23");
  await expect(card.locator("dialog")).toHaveCount(0);
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});

test("rounds an off-grid stored deadline to the nearest quarter only in the open picker", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  await page.evaluate(() => window.updateHass({
    "datetime.wattnav_garage_c_deadline": { entity_id: "datetime.wattnav_garage_c_deadline", state: "2027-03-28T23:56:00+02:00", attributes: { wattnav_assignment_id: "vehicle-2", wattnav_assignment_generation: 1 } },
  }));
  await card.locator('[data-action="open-deadline-picker"]').click();
  const picker = card.locator("[data-deadline-picker]");
  await expect(picker.locator("[data-deadline-hour]")).toHaveText("00");
  await expect(picker.locator("[data-deadline-minute]")).toHaveValue("00");
  await expect(card.locator('[data-action="open-deadline-picker"]')).toContainText("23:56");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
});
