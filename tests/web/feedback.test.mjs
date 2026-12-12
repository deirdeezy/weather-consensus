import test from "node:test";
import assert from "node:assert/strict";
import { renderSidebar, renderFeedbackButton } from "../../web/js/render.js";
import { buildFeedbackBody, feedbackSteps, renderFeedback, sendFeedback } from "../../web/js/feedback.js";

const context = {
  placeName: "Kitimat", placeId: "kitimat", page: "weather", issuedAt: "2026-12-12T10:00:00Z",
  units: "temperature=C", viewport: "390x844", pixelRatio: 3, browser: "Test browser",
  localTime: "10:00 America/Vancouver", build: "test",
};
const answers = {
  name: "A", topics: ["Forecast accuracy", "Finding my way around", "Something broken", "An idea"],
  accuracy: "A bit off", off: ["Temperature", "Wind"], happened: "Colder & windy",
  ease: "4", confusing: "Units", best: "Sky", change: "More towns", broken: "Blank", app: "Weather",
};

test("all ten form entries and the exact Details preview", () => {
  const body = buildFeedbackBody(answers, context);
  const details = body.get("entry.743693432");
  for (const value of Object.values(context)) assert.ok(details.includes(value), value);
  assert.deepEqual(Object.fromEntries(body), {
    "entry.612381824": "A", "entry.1967734093": "Kitimat (kitimat)",
    "entry.1538180007": "A bit off | topics: Forecast accuracy, Finding my way around, Something broken, An idea",
    "entry.1130034004": "Off: Temperature, Wind. Colder & windy", "entry.699804064": "4 | Units",
    "entry.1889003658": "Sky", "entry.1875668975": "More towns", "entry.1087965425": "Blank",
    "entry.2031188280": "Weather", "entry.743693432": details,
  });
  assert.ok(renderFeedback({answers, context, step: 5}).includes(details));
});

test("changing topics excludes stale answers and recalculates progress", () => {
  const topics = ["An idea"];
  assert.deepEqual(feedbackSteps(topics), ["topics", "general", "send"]);
  assert.deepEqual(feedbackSteps(["Just my overall thoughts"]), ["topics", "ease", "general", "send"]);
  const body = buildFeedbackBody({...answers, topics}, context);
  assert.equal(body.get("entry.1538180007"), "topics: An idea");
  for (const id of [1130034004, 699804064, 1087965425]) assert.ok(!body.get("entry." + id));
  assert.match(renderFeedback({answers: {}, context, step: 0}), /data-action="feedback-next" disabled/);
});

test("feedback remains available with Places collapsed and on phones", () => {
  for (const expandedPlaces of [true, false]) {
    const html = renderSidebar({places: [], savedIds: [], searchQuery: "", settings: {expandedPlaces}});
    assert.match(html, /data-action="open-feedback"[\s\S]*Feedback[\s\S]*class="sidebar-footer"/);
  }
  assert.match(renderFeedbackButton(true), /data-action="open-feedback" aria-label="Feedback"/);
});

test("opaque POST succeeds and a network failure can be retried", async () => {
  const draft = {answers, context};
  await assert.rejects(sendFeedback(draft, async () => { throw Error("offline"); }), /offline/);
  await sendFeedback(draft, async (url, options) => {
    const req = new Request(url, options);
    assert.equal(req.method, "POST");
    assert.equal(req.mode, "no-cors");
    assert.equal(req.credentials, "omit");
    assert.match(req.headers.get("content-type"), /^application\/x-www-form-urlencoded/);
    assert.equal(await req.text(), buildFeedbackBody(answers, context).toString());
    return {type: "opaque", ok: false};
  });
});

test("app keeps answers through Back and offline retry, then discards them on close", async t => {
  const events = {}, posts = [], writes = [];
  const checked = [{value: "Forecast accuracy"}];
  const modal = {
    querySelector: () => ({focus() {}}),
    querySelectorAll: selector => selector.includes(":checked") ? checked : [],
  };
  const nodes = {"modal-root": modal, "sky-backdrop": {style: {}, dataset: {}}, app: {querySelectorAll: () => []}};
  const localStorage = {getItem: () => null, setItem: (...args) => writes.push(args)};
  const globals = {
    window: {location: {search: "?now=2026-12-12T00:00:00Z"}, localStorage, addEventListener() {},
      innerWidth: 390, innerHeight: 844, devicePixelRatio: 3},
    document: {documentElement: {style: {setProperty() {}}}, getElementById: id => nodes[id],
      addEventListener: (type, handler) => { events[type] = handler; }},
    navigator: {userAgent: "Test browser"}, localStorage,
    fetch: async (url, options) => {
      if (options.method !== "POST") throw Error("No forecast available");
      posts.push(options.body);
      if (posts.length === 1) throw Error("Offline");
      return {type: "opaque"};
    },
  };
  for (const [key, value] of Object.entries(globals)) {
    const old = Object.getOwnPropertyDescriptor(globalThis, key);
    t.after(() => old ? Object.defineProperty(globalThis, key, old) : delete globalThis[key]);
    Object.defineProperty(globalThis, key, {value, configurable: true});
  }
  const click = action => events.click({target: {closest: () => ({dataset: {action}})}});
  const input = (name, value, type = "text") => events.input({target: {name, value, type}});
  await import("../../web/js/app.js?feedback");
  await new Promise(setImmediate);
  writes.length = 0;
  click("open-feedback");
  input("topics", "", "checkbox");
  click("feedback-next");
  assert.match(modal.innerHTML, /How close was the forecast/);
  input("accuracy", "Close", "radio");
  checked[0].value = "Wind";
  input("off", "", "checkbox");
  click("feedback-next");
  input("best", "<sky>");
  click("feedback-next");
  click("feedback-back");
  assert.match(modal.innerHTML, /&lt;sky&gt;/);
  click("feedback-next");
  input("name", "A");
  assert.equal(posts.length, 0);
  click("feedback-send");
  await new Promise(setImmediate);
  assert.match(modal.innerHTML, /Couldn't send/);
  assert.match(modal.innerHTML, /value="A"/);
  click("feedback-send");
  await new Promise(setImmediate);
  assert.equal(posts.length, 2);
  assert.equal(posts[1].toString(), posts[0].toString());
  assert.equal(posts[1].get("entry.1130034004"), "Off: Wind.");
  assert.match(modal.innerHTML, /Thanks!/);
  events.keydown({key: "Escape"});
  assert.equal(modal.innerHTML, "");
  click("open-feedback");
  assert.match(modal.innerHTML, /data-action="feedback-next" disabled/);
  assert.deepEqual(writes, []);
});
