// Web settings store and unit definitions.
// Mirrors ios/ForecastShared/Data/AppSettings.swift.
// Stored only in this browser's localStorage; never sent anywhere.
import { isUS } from "./region.js";

export const STORAGE_SETTINGS = "wxc_settings_v1";

export const TEMPERATURE_UNITS = ["celsius", "fahrenheit"];
export const RAIN_UNITS = ["millimetres", "inches"];
export const WIND_UNITS = ["kilometresPerHour", "milesPerHour"];
export const PRESSURE_UNITS = ["kilopascals", "inchesOfMercury"];

export const DEFAULT_UNITS = Object.freeze({
  temperature: "celsius",
  rain: "millimetres",
  wind: "kilometresPerHour",
  pressure: "kilopascals",
});

export const DEFAULT_SETTINGS = Object.freeze({
  temperatureUnit: "celsius",
  rainUnit: "millimetres",
  windUnit: "kilometresPerHour",
  pressureUnit: "kilopascals",
  livingSky: true,
  expandedPlaces: true,
});

const UK_ZONES = new Set(["Europe/London", "Europe/Belfast", "Europe/Jersey", "Europe/Guernsey", "Europe/Isle_of_Man", "GB", "GB-Eire"]);
const deviceTimeZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

/**
 * What the settings start as, before any choice: US units in the US, miles per hour with °C in the UK, else metric.
 * The region comes from the device's time zone. The browser's language cannot say: en-US is common everywhere.
 */
export function regionalSettings(timeZone) {
  if (isUS(timeZone)) {
    return { ...DEFAULT_SETTINGS, temperatureUnit: "fahrenheit", rainUnit: "inches", windUnit: "milesPerHour", pressureUnit: "inchesOfMercury" };
  }
  return UK_ZONES.has(timeZone) ? { ...DEFAULT_SETTINGS, windUnit: "milesPerHour" } : { ...DEFAULT_SETTINGS };
}

export function normalizeSettings(raw, defaults = DEFAULT_SETTINGS) {
  const src = raw && typeof raw === "object" ? raw : {};
  return {
    temperatureUnit: TEMPERATURE_UNITS.includes(src.temperatureUnit)
      ? src.temperatureUnit
      : defaults.temperatureUnit,
    rainUnit: RAIN_UNITS.includes(src.rainUnit)
      ? src.rainUnit
      : defaults.rainUnit,
    windUnit: WIND_UNITS.includes(src.windUnit)
      ? src.windUnit
      : defaults.windUnit,
    pressureUnit: PRESSURE_UNITS.includes(src.pressureUnit)
      ? src.pressureUnit
      : defaults.pressureUnit,
    expandedPlaces: src.expandedPlaces !== false,
    livingSky: typeof src.livingSky === "boolean" ? src.livingSky : defaults.livingSky,
  };
}

export function unitsFromSettings(settings) {
  const s = normalizeSettings(settings);
  return {
    temperature: s.temperatureUnit,
    rain: s.rainUnit,
    wind: s.windUnit,
    pressure: s.pressureUnit,
  };
}

/** What the visitor saved. Anything not saved yet starts as the region's default, and is not written. */
export function loadSettings(storage = globalThis.localStorage, timeZone = deviceTimeZone()) {
  const defaults = regionalSettings(timeZone);
  try {
    if (!storage) return defaults;
    const raw = storage.getItem(STORAGE_SETTINGS);
    if (!raw) return defaults;
    return normalizeSettings(JSON.parse(raw), defaults);
  } catch {
    return defaults;
  }
}

export function saveSettings(settings, storage = globalThis.localStorage) {
  const clean = normalizeSettings(settings);
  try {
    if (storage) {
      storage.setItem(STORAGE_SETTINGS, JSON.stringify(clean));
    }
  } catch {
    // Ignore storage errors in private browsing modes.
  }
  return clean;
}
