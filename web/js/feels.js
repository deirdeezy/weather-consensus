// Feels like: each country's own official rule, in its own range. Mirrors wxc.hourly.feels_like (see its
// notes) and FeelsLike.swift; tests/fixtures/feels_like/cases.json keeps the three equal.
// Canada, and places outside the US: Environment and Climate Change Canada's humidex and wind chill.
// US: the National Weather Service heat index and wind chill. The official pages are cited in hourly.py.
// Just past the edge of a range its effect fades out over 5 °C (9 °F): our own rule, so the number never jumps.
const FADE_C = 5;
const CA_CHILL_MAX_C = 10; // owner decision, 30 Nov 2026 (Environment Canada itself stops at 0 °C)
const KMH_PER_MPH = 1.609344;
const fade = past => Math.min(1, Math.max(0, 1 - past / FADE_C));

const windChill = (t, v) => 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16;
const usWindChill = (f, mph) => 35.74 + 0.6215 * f - 35.75 * mph ** 0.16 + 0.4275 * f * mph ** 0.16;
const humidexExcess = dew => 0.5555 * (6.11 * Math.exp(5417.753 * (1 / 273.15 - 1 / (273.15 + dew))) - 10);
const magnus = t => 17.625 * t / (243.04 + t);

function dewPointFrom(t, rh) {
  if (!(rh > 0)) return null;
  const g = Math.log(rh / 100) + magnus(t);
  return 243.04 * g / (17.625 - g);
}

function heatIndex(f, rh) {
  const simple = (0.5 * (f + 61 + (f - 68) * 1.2 + rh * 0.094) + f) / 2;
  if (simple < 80) return simple;
  let hi = -42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 0.00683783 * f * f
    - 0.05481717 * rh * rh + 0.00122874 * f * f * rh + 0.00085282 * f * rh * rh - 0.00000199 * f * f * rh * rh;
  if (rh < 13 && f >= 80 && f <= 112) hi -= (13 - rh) / 4 * Math.sqrt((17 - Math.abs(f - 95)) / 17);
  else if (rh > 85 && f >= 80 && f <= 87) hi += (rh - 85) / 10 * (87 - f) / 5;
  return hi;
}

/** {kind, value}. kind: windChill, humidex or heatIndex when the value is the official one, "eased" just
 *  outside a range, "air" when neither applies. Give the humidity or the dew point. */
export function feels(temp, windKMH, { rh, dewPoint, us = false } = {}) {
  if (!Number.isFinite(temp)) return null;
  const f = temp * 1.8 + 32;
  if (windKMH > 0) {
    const mph = windKMH / KMH_PER_MPH;
    const at = us ? Math.min(f, 50) : Math.min(temp, CA_CHILL_MAX_C);
    const effect = us ? (usWindChill(at, Math.max(mph, 3)) - at) / 1.8 * Math.min(1, mph / 3)
      : windKMH >= 5 ? windChill(at, windKMH) - at : (-1.59 + 0.1345 * at) / 5 * windKMH;
    const colder = Math.min(0, effect) * fade(us ? (f - 50) / 1.8 : temp - CA_CHILL_MAX_C);
    const official = us ? f <= 50 && mph > 3 : temp <= CA_CHILL_MAX_C && windKMH >= 5;
    if (colder < 0) return { kind: official ? "windChill" : "eased", value: temp + colder };
  }
  if (us) {
    const humidity = rh ?? (Number.isFinite(dewPoint) ? 100 * Math.exp(magnus(dewPoint) - magnus(temp)) : null);
    if (!(humidity > 0)) return { kind: "air", value: temp };
    const at = Math.max(f, 80);
    const hotter = Math.max(0, (heatIndex(at, Math.min(humidity, 100)) - at) / 1.8) * fade((80 - f) / 1.8);
    return { kind: hotter > 0 ? (f >= 80 ? "heatIndex" : "eased") : "air", value: temp + hotter };
  }
  const dew = Number.isFinite(dewPoint) ? dewPoint : dewPointFrom(temp, rh);
  if (dew == null) return { kind: "air", value: temp };
  const excess = humidexExcess(dew);
  const hotter = Math.max(0, excess) * fade(20 - temp);
  return { kind: hotter > 0 ? (temp >= 20 && excess >= 1 ? "humidex" : "eased") : "air", value: temp + hotter };
}

/** For the i button on the current conditions. */
export const feelsLikeNote = us => (us
  ? "Feels like uses the US National Weather Service heat index and wind chill formulas."
  : "Feels like uses Environment Canada's humidex and wind chill formulas.")
  + " Wind chill starts at 10 °C (50 °F). Near the edge of each range the effect fades out.";
