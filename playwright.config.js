import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/frontend",
  testMatch: "dashboard.spec.js",
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  outputDir: "test-results",
  use: { browserName: "chromium", headless: true },
  webServer: {
    command: "node tests/frontend/server.js",
    url: "http://127.0.0.1:4173/",
    reuseExistingServer: !process.env.CI,
    env: { OPENSSL_CONF: "/dev/null" },
  },
});
