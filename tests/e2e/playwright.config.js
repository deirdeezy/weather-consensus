import { defineConfig } from "@playwright/test";

const port = 41739;
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.js",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  timeout: 20_000,
  reporter: [["list"], ["html", { open: "never" }]],
  webServer: { command: "node server.js", url: `${origin}/app/`, env: { PORT: String(port) }, reuseExistingServer: false },
  use: {
    baseURL: origin,
    browserName: "chromium",
    locale: "en-CA",
    timezoneId: "America/Vancouver",
    serviceWorkers: "block",
    screenshot: "only-on-failure",
    // A second lock behind the one in site.js: no name can be looked up, so nothing outside can be reached.
    launchOptions: { args: ["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"] },
  },
  projects: [
    { name: "phone", grepInvert: /@desktop/, use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 1 } },
    { name: "desktop", use: { viewport: { width: 1440, height: 900 } } },
  ],
});
