import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_SETTINGS, loadSettings, regionalSettings, saveSettings, unitsFromSettings } from "../../web/js/settings.js";

const METRIC = { temperature: "celsius", rain: "millimetres", wind: "kilometresPerHour", pressure: "kilopascals" };
const US = { temperature: "fahrenheit", rain: "inches", wind: "milesPerHour", pressure: "inchesOfMercury" };
const UK = { ...METRIC, wind: "milesPerHour" };

function memory(values = {}) {
  const store = new Map(Object.entries(values));
  return { store, getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
}

test("units start in the units of the visitor's region", () => {
  for (const [zone, units] of [
    ["America/New_York", US], ["America/Phoenix", US], ["Pacific/Honolulu", US], ["America/Indiana/Knox", US],
    ["Europe/London", UK], ["Europe/Belfast", UK],
    ["America/Vancouver", METRIC], ["America/Toronto", METRIC], ["Europe/Dublin", METRIC], ["Europe/Paris", METRIC],
    ["UTC", METRIC], [null, METRIC],
  ]) {
    assert.deepEqual(unitsFromSettings(loadSettings(memory(), zone)), units, String(zone));
  }
  assert.equal(regionalSettings("America/New_York").livingSky, DEFAULT_SETTINGS.livingSky);
});

test("a saved choice always wins over the region", () => {
  const storage = memory();
  saveSettings({ ...loadSettings(storage, "America/New_York"), temperatureUnit: "celsius" }, storage);
  const reopened = loadSettings(storage, "America/New_York");
  assert.equal(reopened.temperatureUnit, "celsius");
  assert.equal(reopened.windUnit, "milesPerHour");
  // The same choice after moving country.
  assert.deepEqual(unitsFromSettings(loadSettings(storage, "Europe/Paris")), { ...US, temperature: "celsius" });
});

test("settings saved before this change are kept as they are", () => {
  const old = JSON.stringify({ temperatureUnit: "celsius", rainUnit: "millimetres", windUnit: "kilometresPerHour", pressureUnit: "kilopascals", livingSky: false });
  const storage = memory({ wxc_settings_v1: old });
  assert.deepEqual(unitsFromSettings(loadSettings(storage, "America/New_York")), METRIC);
  assert.equal(storage.getItem("wxc_settings_v1"), old);
});

test("reading the settings never writes a choice the visitor did not make", () => {
  const storage = memory();
  loadSettings(storage, "America/New_York");
  assert.equal(storage.store.size, 0);
});

test("storage that cannot be read still gives the region's units", () => {
  const broken = { getItem() { throw new Error("blocked"); } };
  assert.deepEqual(unitsFromSettings(loadSettings(broken, "America/Chicago")), US);
  assert.deepEqual(unitsFromSettings(loadSettings(null, "America/Chicago")), US);
});
