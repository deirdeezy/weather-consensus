// Test data: the app's saved fixtures, read in place, plus made-up variants built in code. SAMPLE, never downloaded.
import { readFileSync } from "node:fs";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const fixtures = new URL("../../ios/WeatherConsensusTests/Fixtures/", import.meta.url);
const read = (name) => JSON.parse(readFileSync(new URL(name, fixtures), "utf8"));

/** The frozen time of every test: 9 minutes after the saved Kitimat file was issued. */
export const NOW = Date.parse("2026-11-30T17:20:00Z");
export const at = (minutes) => new Date(NOW + minutes * MINUTE).toISOString().replace(".000Z", "Z");

/** SAMPLE warning. Times are minutes from NOW. */
export const warning = (description, { issued = -30, expires = 24 * 60, ...more } = {}) => ({
  type: "warning",
  colour: "orange",
  description: `SAMPLE ${description}`,
  issued_at: at(issued),
  expires_at: at(expires),
  url: "https://weather.gc.ca/",
  ...more,
});

/** SAMPLE alerts block: checked in full `checked` minutes from NOW. */
export const alerts = (events = [], { checked = -5, ...more } = {}) => ({
  site_name: "SAMPLE",
  page_url: "https://weather.gc.ca/",
  checked_at: at(checked),
  file_sent_at: at(checked),
  stale_after_minutes: 90,
  stale: false,
  check_verified: true,
  check_problem: null,
  events,
  ...more,
});

const saved = read("fixture-kitimat-current-sample.json");

/**
 * The saved Kitimat file, with changes. `issued` is in minutes from NOW; `temp` is the reading on the page.
 * Pass `alerts: undefined` for a file without the field.
 */
export function forecast({ id = "kitimat", name = "Kitimat", issued = -9, temp = 2, ...more } = {}) {
  const doc = structuredClone(saved);
  Object.assign(doc.place, { id, name });
  doc.issued_at = doc.fresh_data_at = at(issued);
  doc.now.temp = temp;
  doc.alerts = alerts();
  return Object.assign(doc, more);
}

/** SAMPLE marine warning. */
export const marineWarning = (name) => ({ name: `SAMPLE ${name}`, location: "Douglas Channel", status: "IN EFFECT" });

const savedMarine = read("fixture-marine-douglas-channel.json");
const MARINE_SHIFT = 77 * 3600; // the saved marine file is from 3 December: move it back to 57 minutes before NOW

/** The saved Douglas Channel file moved to NOW. `later` is in minutes; `official` changes the ECCC block. */
export function marine({ later = 0, official = {} } = {}) {
  const doc = structuredClone(savedMarine);
  const move = (item, ...keys) => keys.forEach((key) => { item[key] -= MARINE_SHIFT; });
  move(doc, "published");
  move(doc.official, "updated", "checked");
  move(doc.buoy, "observed");
  doc.official.products.forEach((product) => move(product, "issued"));
  doc.model.grids.forEach((grid) => move(grid, "run"));
  doc.model.hours.forEach((hour) => move(hour, "time"));
  doc.published += later * 60;
  doc.official.checked += later * 60;
  Object.assign(doc.official, official);
  return doc;
}

/** SAMPLE place list. */
export const catalogue = {
  places: [
    { id: "kitimat", name: "Kitimat", lat: 54.0536, lon: -128.6336 },
    { id: "terrace", name: "Terrace", lat: 54.5217, lon: -128.6075 },
    { id: "lakelse-lake", name: "Lakelse Lake", lat: 54.3958, lon: -128.5236 },
  ].map((place) => ({ ...place, timezone: "America/Vancouver", station_checked: true })),
};

/** What the server gives when a test does not say otherwise, by the path it has in production. */
export const files = {
  "/places.json": catalogue,
  "/kitimat.json": forecast(),
  "/terrace.json": forecast({ id: "terrace", name: "Terrace", temp: 14 }),
  "/lakelse-lake.json": forecast({ id: "lakelse-lake", name: "Lakelse Lake", temp: 21 }),
  "/marine/douglas-channel.json": marine(),
  "/backtest/kitimat.json": read("fixture-backtest-kitimat.json"),
  "/stations/bc.json": { version: 1, stations: [{ id: "0", name: "SAMPLE", lat: 54, lon: -128 }] },
};

/** SAMPLE town search reply: one town in Alberta, so no BC station is asked for. */
export const townSearch = {
  results: [
    { name: "Sampleville", admin1: "Alberta", country: "Canada", latitude: 53.5, longitude: -113.5, timezone: "America/Edmonton", feature_code: "PPL" },
  ],
};

/** SAMPLE Open-Meteo forecast for whatever the page asked: 7 degrees and dry, every hour, from every model. */
export function townForecast(url) {
  const query = new URL(url).searchParams;
  const time = [];
  const end = Date.parse(query.get("end_hour") + "Z");
  for (let t = Date.parse(query.get("start_hour") + "Z"); t <= end; t += HOUR) time.push(new Date(t).toISOString().slice(0, 16));
  const hourly = { time };
  for (const name of query.get("hourly").split(",")) {
    for (const model of query.get("models").split(",")) hourly[`${name}_${model}`] = time.map(() => (name === "temperature_2m" ? 7 : 0));
  }
  return { elevation: 600, hourly };
}
