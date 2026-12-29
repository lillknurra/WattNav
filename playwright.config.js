import { defineConfig } from "@playwright/test";

const snapshotPlatform = process.platform === "darwin" ? "macos" : process.platform;

export default defineConfig({
  testDir: "./tests/frontend",
  testMatch: "dashboard.spec.js",
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  outputDir: "test-results",
  snapshotPathTemplate: `docs/images/wattnav-v0.3.6/comparison-${snapshotPlatform}/{arg}{ext}`,
  use: { browserName: "chromium", headless: true, locale: "sv-SE", timezoneId: "Europe/Stockholm", colorScheme: "light", reducedMotion: "reduce" },
  webServer: {
    command: "node tests/frontend/server.js",
    url: "http://127.0.0.1:4173/",
    reuseExistingServer: !process.env.CI,
    env: { OPENSSL_CONF: "/dev/null" },
  },
});
