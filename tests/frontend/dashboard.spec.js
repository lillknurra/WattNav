import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

const matrix = [390, 768, 1280, 1920].flatMap((width) => ["light", "dark"].map((theme) => ({ width, theme })));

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
    expect(await page.locator("wattnav-charger-card").count()).toBe(3);
    const surface = await page.locator("wattnav-overview-card .card").evaluate((node) => getComputedStyle(node).backgroundColor);
    expect(surface).toBe(theme === "light" ? "rgb(255, 255, 255)" : "rgb(29, 40, 36)");
    await mkdir("test-results/screenshots", { recursive: true });
    await page.screenshot({ path: `test-results/screenshots/${width}-${theme}.png`, fullPage: true, animations: "disabled", caret: "hide" });
    await page.screenshot({ path: `test-results/screenshots/${width}-${theme}-viewport.png`, animations: "disabled", caret: "hide" });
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
  await expect(cards.nth(1)).toContainText("Energi");
  await expect(cards.nth(2)).toContainText("Väntar på schemalagd laddning");
  await expect(cards.nth(3)).toContainText("Aktiv laddning");
  await expect(cards.nth(3)).toContainText("Faktisk laddeffekt");
  await expect(cards.nth(3)).toContainText("6,72 kW");
  await expect(cards.nth(3)).toContainText("65 %");
  await expect(cards.nth(3)).toContainText("Planerad AC-energi");
  await expect(cards.nth(4)).toContainText("Pausad");
  await expect(cards.nth(4)).toContainText("Ingen genomförbar plan");
  await expect(cards.nth(5)).toContainText("Målet uppnått enligt tillförlitlig SOC");
  await expect(cards.nth(6)).toContainText("Fel / otillgänglig");
  await expect(cards.nth(0).locator("input[data-number]")).toHaveCount(0);
  const marker = cards.nth(3).locator(".battery-target");
  expect(await marker.evaluate((node) => getComputedStyle(node).left)).not.toBe("0px");
  const assignment = cards.nth(2).locator("select.assignment");
  await expect(assignment).toContainText("Vehicle — exceptionally long registered name for readability checks");
  await expect(page.locator("wattnav-profile-card")).toContainText("100 kW är en simuleringsgräns");
  await mkdir("test-results/screenshots", { recursive: true });
  await page.screenshot({ path: "test-results/screenshots/states-1280-light.png", fullPage: true, animations: "disabled", caret: "hide" });
  await page.screenshot({ path: "test-results/screenshots/states-1280-light-viewport.png", animations: "disabled", caret: "hide" });
  await expect(page).toHaveScreenshot("states-1280-light-viewport.png", { animations: "disabled", caret: "hide", maxDiffPixelRatio: 0.02, threshold: 0.18 });
});

test("renders negative prices and unknown-price gaps with local quarter interval table", async ({ page }) => {
  const chart = page.locator("wattnav-planner-card svg.chart");
  await expect(chart).toBeVisible();
  expect(await chart.locator("line.slot-gap").count()).toBe(2);
  const zero = Number(await chart.locator("line.axis").getAttribute("y1"));
  expect(await chart.locator("text.chart-label").allTextContents()).toContain("0");
  expect((await chart.locator("text.chart-label").allTextContents()).join(" ")).toContain("29/3");
  const xTickBoxes = await chart.evaluate((node) => Array.from(node.querySelectorAll("text"))
    .filter((label) => label.querySelector("title"))
    .map((label) => { const box = label.getBBox(); return { left: box.x, right: box.x + box.width }; }));
  for (let index = 1; index < xTickBoxes.length; index += 1) {
    expect(xTickBoxes[index - 1].right).toBeLessThanOrEqual(xTickBoxes[index].left + 1);
  }
  const bars = chart.locator("rect.price-bar");
  const negative = bars.nth(6);
  expect(Number(await negative.getAttribute("y")) + Number(await negative.getAttribute("height"))).toBeGreaterThan(zero);
  await expect(page.locator("wattnav-planner-card")).toContainText("Spotpris");
  await expect(page.locator("wattnav-planner-card table")).toContainText("15,00 öre/kWh");
  await page.locator("wattnav-planner-card summary").click();
  await expect(page.locator("wattnav-planner-card table")).toContainText("–");
  await expect(page.locator("wattnav-planner-card table")).toContainText("CET");
  await expect(page.locator("wattnav-planner-card table")).toContainText("2027-03-28 01:45 CET – 2027-03-28 03:00 CEST");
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
  const localTarget = page.locator("wattnav-charger-card").nth(2).locator('input[data-number="number.wattnav_garage_c_target"]');
  await localTarget.fill("76");
  await localTarget.press("Tab");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(2);
  expect(await page.evaluate(() => window.serviceEvents[1])).toMatchObject({ domain: "number", service: "set_value" });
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
      results.push({ size, body: sample(185, 128), boltClearPixels, wind: [context.isPointInPath(path, 140 / 256 * size, 128 / 256 * size, "nonzero"), context.isPointInPath(path, 140 / 256 * size, 128 / 256 * size, "evenodd")], center: sample(128, 128), north: sample(128, 35), south: sample(128, 220), west: sample(35, 128), east: sample(220, 128), corner: sample(8, 8) });
    }
    return results;
  });
  for (const result of samples) {
    expect(result.body[3], `${result.size}px compass body: ${JSON.stringify(result)}`).toBeGreaterThan(200);
    expect(result.center[3], `${result.size}px center dot`).toBeGreaterThan(10);
    if (result.size >= 24) expect(result.boltClearPixels.length, `${result.size}px bolt negative space; ${JSON.stringify(result)}`).toBeGreaterThan(2);
    for (const direction of ["north", "south", "west", "east"]) expect(result[direction][3], `${result.size}px ${direction} marker`).toBeGreaterThan(result.size === 48 ? 100 : 0);
    expect(result.corner[3], `${result.size}px transparent area`).toBe(0);
  }
});

test("keeps active charger input and DOM identity through unrelated HA updates", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await card.locator('[data-action="edit"]').click();
  const input = card.locator('input[data-number="number.wattnav_garage_d_target"]');
  await input.focus();
  await input.fill("76");
  const identity = await input.elementHandle();
  await page.evaluate(() => window.updateHass({ "sensor.wattnav_network_import": { entity_id: "sensor.wattnav_network_import", state: "2.03", attributes: { unit_of_measurement: "kW" } } }));
  const replacement = card.locator('input[data-number="number.wattnav_garage_d_target"]');
  await expect(replacement).toHaveValue("76");
  expect(await replacement.evaluate((node, original) => node === original, identity)).toBe(true);
  await expect(replacement).toBeFocused();
});

test("preserves pending drafts across dependent updates and drops them on assignment swap", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(3);
  await card.locator('[data-action="edit"]').click();
  const target = card.locator('input[data-number="number.wattnav_garage_d_target"]');
  await target.evaluate((node) => { node.value = "76"; node.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.evaluate(() => window.updateHass({ "sensor.wattnav_garage_d_soc": { entity_id: "sensor.wattnav_garage_d_soc", state: "66", attributes: { data_quality: "fresh" } } }));
  await expect(card.locator('input[data-number="number.wattnav_garage_d_target"]')).toHaveValue("76");
  await page.evaluate(() => {
    const target = document.querySelectorAll("wattnav-charger-card")[3].shadowRoot.querySelector('input[data-number="number.wattnav_garage_d_target"]');
    target.dispatchEvent(new Event("change", { bubbles: true }));
    window.updateHass({
      "select.wattnav_garage_d_assignment": { entity_id: "select.wattnav_garage_d_assignment", state: "Second vehicle", attributes: { options: ["Unassigned", "Guest / unknown", "Vehicle — exceptionally long registered name for readability checks", "Second vehicle", "Third vehicle"], wattnav_assignment_id: "vehicle-new", wattnav_assignment_generation: 2 } },
    });
  });
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
  await expect(card.locator('input[data-number="number.wattnav_garage_d_target"]')).toHaveCount(0);
  await card.locator("select.assignment").selectOption("Third vehicle");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0].data.entity_id)).toBe("select.wattnav_garage_d_assignment");
});

test("does not turn blank input into zero and reports failed actions", async ({ page }) => {
  const card = page.locator("wattnav-charger-card").nth(2);
  const target = card.locator('input[data-number="number.wattnav_garage_c_target"]');
  await target.fill("");
  await target.dispatchEvent("change");
  await expect(card).toContainText("Värdet är tomt eller utanför entitetens tillåtna intervall.");
  expect(await page.evaluate(() => window.serviceEvents.length)).toBe(0);
  await target.evaluate((node) => { node.value = "76"; node.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.evaluate(() => { window.failNextService = true; });
  await target.dispatchEvent("change");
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
  await expect(page.locator("wattnav-charger-card").nth(2)).toContainText("Unassigned");
  await page.setViewportSize({ width: 390, height: 1000 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("keeps mobile deadline control fully visible and accessible", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  const card = page.locator("wattnav-charger-card").nth(2);
  const deadline = card.locator('input[data-datetime="datetime.wattnav_garage_c_deadline"]');
  await expect(deadline).toBeVisible();
  await expect(deadline).toHaveAccessibleName("Klar senast, lokal tid ÅÅÅÅ-MM-DD TT:MM");
  await expect(deadline).toHaveValue("2027-03-28 07:30");
  const bounds = await deadline.boundingBox();
  expect(bounds.width).toBeGreaterThan(300);
  expect(await deadline.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
  await deadline.scrollIntoViewIfNeeded();
  await mkdir("test-results/screenshots", { recursive: true });
  await card.screenshot({ path: "test-results/screenshots/charger-deadline-390.png", animations: "disabled", caret: "hide" });
  await page.screenshot({ path: "test-results/screenshots/charger-deadline-390-viewport.png", animations: "disabled", caret: "hide" });
  await expect(page).toHaveScreenshot("charger-deadline-390-viewport.png", { animations: "disabled", caret: "hide", maxDiffPixelRatio: 0.02, threshold: 0.18 });
  await deadline.fill("2027-03-28 08:15");
  await deadline.dispatchEvent("change");
  await expect.poll(() => page.evaluate(() => window.serviceEvents.length)).toBe(1);
  expect(await page.evaluate(() => window.serviceEvents[0])).toMatchObject({ domain: "datetime", service: "set_value", data: { datetime: "2027-03-28T08:15" } });
});
