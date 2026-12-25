// Which country's rules a place uses, from its time zone (a time zone belongs to one country).
// Mirrors backend/wxc/region.py and PlaceRegion.swift; tests/fixtures/region/zones.json keeps them equal.
const US_ZONES = new Set(("America/Adak America/Anchorage America/Atka America/Boise America/Chicago America/Denver "
  + "America/Detroit America/Fort_Wayne America/Indianapolis America/Juneau America/Knox_IN America/Los_Angeles "
  + "America/Louisville America/Menominee America/Metlakatla America/New_York America/Nome America/Phoenix "
  + "America/Puerto_Rico America/Shiprock America/Sitka America/St_Thomas America/Virgin America/Yakutat Navajo "
  + "Pacific/Guam Pacific/Honolulu Pacific/Johnston Pacific/Midway Pacific/Pago_Pago Pacific/Saipan "
  + "Pacific/Samoa Pacific/Wake").split(" "));
const US_PREFIXES = ["America/Indiana/", "America/Kentucky/", "America/North_Dakota/", "US/"];

const BC_ZONES = new Set(["America/Creston", "America/Dawson_Creek", "America/Fort_Nelson", "America/Vancouver", "Canada/Pacific"]);

/** True in British Columbia, apart from the south east corner on Alberta's time. */
export const isBC = timeZone => BC_ZONES.has(timeZone);

/** True in the United States and its territories, where the National Weather Service issues forecasts. */
export function isUS(timeZone) {
  return typeof timeZone === "string" && (US_ZONES.has(timeZone) || US_PREFIXES.some(p => timeZone.startsWith(p)));
}
