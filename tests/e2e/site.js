// The page under test: frozen clock, no outside network, and data files a test can swap, break or stall.
import { test as base, expect } from "@playwright/test";
import { files, NOW } from "./data.js";

export { expect };
export const DOWN = Symbol("the download fails");
export const STALLED = Symbol("the download never answers");
export const MARINE = "/marine/douglas-channel.json";

class Site {
  files = {}; // changes to the served files for this test only, by path
  outside = []; // expected outside requests: [host, (url) => made-up JSON reply]
  problems = [];
  asked = [];
  #broken = new Set();
  #offline = false;

  constructor(page, origin) {
    this.page = page;
    this.origin = origin;
    this.sheet = page.getByRole("dialog");
    this.alerts = page.getByRole("region", { name: "Weather alerts" });
    this.marineWarnings = page.getByRole("region", { name: "Marine warnings" });
  }

  async start() {
    const { page } = this;
    const context = page.context();
    await context.route("**/*", (route) => this.#answer(route));
    context.on("weberror", (error) => this.problems.push(`Page error: ${error.error().message}`));
    context.on("console", (message) => {
      if (message.type() !== "error") return;
      const url = message.location().url;
      // Chromium itself logs a failed download. That is fine only for one this test broke.
      const expected = message.text().startsWith("Failed to load resource") && (this.#offline || this.#broken.has(url.replace(this.origin, "")));
      if (!expected) this.problems.push(`Console error: ${message.text()} ${url}`);
    });
    await page.clock.install({ time: NOW - 1000 });
    await page.clock.pauseAt(NOW);
  }

  #answer(route) {
    const url = new URL(route.request().url());
    if (url.origin !== this.origin) {
      const reply = this.outside.find(([host]) => host === url.host)?.[1];
      if (reply) return route.fulfill({ json: reply(url.href), headers: { "Access-Control-Allow-Origin": "*" } });
      this.problems.push(`Outside request: ${url.href}`);
      return route.abort("blockedbyclient");
    }
    this.asked.push(url.pathname);
    if (!Object.hasOwn(this.files, url.pathname)) return route.continue();
    const content = this.files[url.pathname];
    if (content === STALLED) return undefined;
    if (content !== DOWN) return route.fulfill({ json: content });
    this.#broken.add(url.pathname);
    return route.abort("connectionfailed");
  }

  open(query = "") {
    return this.page.goto(`/app/${query}`);
  }

  /** Opens a page by its button: the tab bar on a phone, the sidebar on a desktop. */
  show(page) {
    return this.page.locator(`[data-action="select-page"][data-page="${page}"]`).filter({ visible: true }).click();
  }

  /**
   * Opens Marine from Weather and waits for its file. Before the file is asked for, the page already says
   * "Marine data unavailable", so a test that did not wait could pass too early.
   */
  async openMarine() {
    await this.open();
    await expect(this.heading("Kitimat")).toBeVisible();
    await this.show("marine");
    await expect.poll(() => this.asked).toContain(MARINE);
    await expect(this.page.getByText("Loading marine data")).toHaveCount(0);
  }

  /** The list is in the sidebar on a desktop and has its own page on a phone. */
  async showPlaces() {
    if (this.page.viewportSize().width < 768) await this.show("places");
  }

  async choose(name) {
    await this.showPlaces();
    await this.page.getByRole("button", { name, exact: true }).click();
  }

  timesAsked(path) {
    return this.asked.filter((asked) => asked === path).length;
  }

  heading(name) {
    return this.page.getByRole("heading", { level: 1, name, exact: true });
  }

  /** The big number on Weather, by the label a screen reader gets: "2°C". */
  reading(text) {
    return this.page.getByLabel(`Temperature ${text}`, { exact: true });
  }

  card(name) {
    return this.page.locator("section").filter({ has: this.page.getByRole("heading", { name, exact: true }) });
  }

  /** Moves the clock on. The page's once-a-minute timer runs once, however far it goes. */
  minutes(count) {
    return this.page.clock.fastForward(count * 60_000);
  }

  /** Puts a new file on the server and waits until the open page has asked for it and has it. */
  async publish(path, content) {
    this.files[path] = content;
    await this.#untilAnswered(path, () => this.minutes(10));
  }

  /**
   * Reloads and waits for the file itself. The saved forecast shows sooner, and moving the clock then would
   * test the saved copy, not the new file.
   */
  reload(path) {
    return this.#untilAnswered(path, () => this.page.reload());
  }

  async #untilAnswered(path, action) {
    const answer = this.page.waitForResponse((response) => response.url() === this.origin + path);
    await action();
    await (await answer).finished();
  }

  /** Moves the clock a second at a time, so the page can use up its quiet retries, until `locator` shows. */
  async retryUntil(locator) {
    await expect
      .poll(async () => {
        await this.page.clock.fastForward(1000);
        return locator.isVisible();
      }, { intervals: [20] })
      .toBe(true);
  }

  /** Cuts or restores the connection. The browser tells the page, as in real life. */
  async offline(value) {
    if (value) this.#offline = true;
    await this.page.context().setOffline(value);
  }
}

export const test = base.extend({
  site: [
    async ({ page, baseURL }, use) => {
      const site = new Site(page, baseURL);
      await site.start();
      await use(site);
      expect(site.problems, "page errors, console errors and outside requests").toEqual([]);
    },
    { auto: true },
  ],
});
