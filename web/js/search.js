import { cell, inLocality } from "./location.js";

export function searchState(query, choices, towns = [], note = null) {
  const term = query.trim().toLocaleLowerCase();
  const matches = choices.filter(p => p.name.toLocaleLowerCase().includes(term));
  return {matches, canSearch: !!term, noLocalMatches: !!term && !matches.length && !towns.length && !note};
}

export async function searchTowns(query, catalogue, language, fetcher = fetch, signal) {
  const name = query.trim();
  if (!name) return {towns: [], note: null};
  try {
    const params = new URLSearchParams({name, language, count: "8"});
    const response = await fetcher("https://geocoding-api.open-meteo.com/v1/search?" + params,
      {credentials: "omit", referrerPolicy: "no-referrer", signal});
    if (!response.ok) throw Error("Search failed");
    const {results = []} = await response.json();
    const towns = new Map();
    for (const row of results) {
      if (!row.name || (row.feature_code && !row.feature_code.startsWith("PPL"))) continue;
      const label = [...new Set([row.name, row.admin1, row.country].filter(Boolean))].join(", ");
      const point = cell(label, row.latitude, row.longitude, row.timezone);
      if (!point) continue;
      const match = catalogue.find(p => p.name.toLocaleLowerCase() === row.name.toLocaleLowerCase() && inLocality(point, p));
      const choice = match ?? point;
      if (!towns.has(choice.id)) towns.set(choice.id, choice);
    }
    return {towns: [...towns.values()], note: towns.size ? null : "No towns found."};
  } catch {
    return {towns: [], note: "Open-Meteo search is unavailable. Try again."};
  }
}
