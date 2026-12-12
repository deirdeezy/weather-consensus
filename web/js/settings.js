// Web settings store and unit definitions.
// Mirrors ios/ForecastShared/Data/AppSettings.swift.
// Stored only in this browser's localStorage; never sent anywhere.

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

export function normalizeSettings(raw) {
  const src = raw && typeof raw === "object" ? raw : {};
  return {
    temperatureUnit: TEMPERATURE_UNITS.includes(src.temperatureUnit)
      ? src.temperatureUnit
      : DEFAULT_SETTINGS.temperatureUnit,
    rainUnit: RAIN_UNITS.includes(src.rainUnit)
      ? src.rainUnit
      : DEFAULT_SETTINGS.rainUnit,
    windUnit: WIND_UNITS.includes(src.windUnit)
      ? src.windUnit
      : DEFAULT_SETTINGS.windUnit,
    pressureUnit: PRESSURE_UNITS.includes(src.pressureUnit)
      ? src.pressureUnit
      : DEFAULT_SETTINGS.pressureUnit,
    expandedPlaces: src.expandedPlaces !== false,
    livingSky: typeof src.livingSky === "boolean" ? src.livingSky : DEFAULT_SETTINGS.livingSky,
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

export function loadSettings(storage = globalThis.localStorage) {
  try {
    if (!storage) return { ...DEFAULT_SETTINGS };
    const raw = storage.getItem(STORAGE_SETTINGS);
    if (!raw) return { ...DEFAULT_SETTINGS };
    return normalizeSettings(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_SETTINGS };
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
