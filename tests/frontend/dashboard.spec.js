import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";

const matrix = [390, 768, 1280, 1920].flatMap((width) => ["light", "dark"].map((theme) => ({ width, theme })));

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1000 });
  await page.goto("http://127.0.0.1:4173/tests/frontend/fixtures/dashboard.html");
  await page.locator("wattnav-diagnostics-card").waitFor();
});

for (const { width, theme } of matrix) {
  test(`renders ${width}px ${theme} without overflow and records screenshot`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.evaluate((value) => { document.body.dataset.theme = value; }, theme);
    await page.waitForTimeout(100);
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
    expect(await page.locator("wattnav-charger-card").count()).toBe(7);
    const surface = await page.locator("wattnav-overview-card .card").evaluate((node) => getComputedStyle(node).backgroundColor);
    expect(surface).toBe(theme === "light" ? "rgb(255, 255, 255)" : "rgb(29, 40, 36)");
    await mkdir("test-results/screenshots", { recursive: true });
    await page.screenshot({ path: `test-results/screenshots/${width}-${theme}.png`, fullPage: true });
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
});

test("renders negative prices and unknown-price gaps with local quarter interval table", async ({ page }) => {
  const chart = page.locator("wattnav-planner-card svg.chart");
  await expect(chart).toBeVisible();
  expect(await chart.locator("line.slot-gap").count()).toBe(2);
  const zero = Number(await chart.locator("line.axis").getAttribute("y1"));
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
  await assignment.selectOption({ label: "Vehicle — exceptionally long registered name for readability checks" });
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

test("renders the custom compass at 16, 24 and 48 px", async ({ page }) => {
  const icons = page.locator("#icons svg");
  await expect(icons).toHaveCount(3);
  expect(await icons.evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().width))).toEqual([16, 24, 48]);
  await expect(icons.nth(1).locator("path")).toHaveAttribute("d", /M128 45/);
});
