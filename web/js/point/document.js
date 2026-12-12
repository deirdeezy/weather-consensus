import { HOUR, issueDate, iso, loadSources } from "./core.js";
import { buildDays } from "./days.js";
import { buildHourly } from "./hourly.js";

function credits(used, now) {
  const open = {text: "Weather data by Open-Meteo.com", licence: "CC BY 4.0", url: "https://open-meteo.com/",
    licence_url: "https://creativecommons.org/licenses/by/4.0/"};
  const result = [open];
  if (now) {
    const url = "https://eccc-msc.github.io/open-data/licence/readme_en/";
    result.push({text: "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.",
      licence: "ECCC Data Servers End-use Licence", url, licence_url: url});
  }
  const summary = "Point forecasts average Open-Meteo model data in this app.";
  result.push(used.has("ukmo_seamless") ? {
    text: summary + " Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
    licence: "CC BY-SA 4.0", url: "https://open-meteo.com/en/docs/ukmo-api",
    licence_url: "https://creativecommons.org/licenses/by-sa/4.0/"} : {...open, text: summary});
  return result;
}

export function buildDocument(split, point, elevation, runs, issued, {skyK, now, fetched = issued} = {}) {
  if (elevation != null && !Number.isFinite(elevation)) throw Error("Invalid forecast elevation");
  issued = Math.floor(issued / 1000) * 1000;
  fetched = Math.floor(fetched / 1000) * 1000;
  const active = loadSources(split, runs, issued);
  const days = buildDays(active, issued, point, skyK);
  if (!days.sources.length) throw Error("No model values available");
  const km = now?.station.distance_km;
  const hourly = buildHourly(active, issued, km != null && km <= 10 ? now : null);
  const used = new Set([...days.sources.map(s => s.id), ...Object.keys(hourly.hourly.by_source), ...Object.keys(hourly.blocks.by_source)]);
  const unverified = ["days.condition", "days.snow_share", "days.sky_breaks", "today", "hourly", "blocks"];
  if (now) unverified.push("now.condition");
  return {schema_version: 1, place: {id: point.id, name: point.name, lat: point.lat, lon: point.lon,
    elevation_m: elevation ?? null, timezone: point.timeZone, truth_station: null, consensus_only: true,
    verification_note: "local track record unavailable"},
    issued_at: iso(issued), issue_date: issueDate(issued), fresh_data_at: iso(fetched), stale: issued-fetched > 6*HOUR,
    stale_after_hours: 6, weights_as_of: null, scores_computed_at: null,
    units: {temperature: "degC", precipitation: "mm", chance: "percent"}, ...days,
    credits: credits(used, now), ...(now && {now}), ...hourly,
    verification: {verified: [], unverified, conditions_verified: [],
      day_condition_hours: "the climate day, 06 UTC to 06 UTC, the same 24 hours as the day's high, low and precipitation",
      note: "Beta. Not yet checked against station history. No accuracy claim is made for these values (docs/BUILD_PLAN.md)."}};
}
