// Pure renderers and helpers for the Consensus page (G2 look).
// Mirrors ios/WeatherConsensus/Screens/ConsensusScreen.swift, SourceWaves.swift,
// ConsensusParts.swift, TrackRecordViews.swift, TrackRecordText.swift and TestedCard.swift.

import { brandCirclesSvg, uiIcon } from "../icons/weather-icons.js";
import { sourceColor, fixPillColors } from "./sky.js";
import { unitsFromSettings } from "./settings.js";
import { localDateOf, localDateAddDays, upcomingDaysFor } from "./decode.js";
import {
  renderSkyIllustration,
  renderForecastHigh,
  renderSourceWeights,
} from "./waves.js";
import {
  NBSP,
  MISSING,
  MINUS,
  roundHalfAway,
  certaintyBand,
  formatPercent,
  formatShare,
  formatDateShort,
  formatWeekday,
  formatFullWeekday,
  formatDayMonth,
  formatDayMonthYear,
  formatNarrowWeekday,
  formatPlaceDateTime,
  filledDots,
  sourceDisplayName,
} from "./format.js";
import {
  esc,
  renderCertaintyRing,
  renderCreditsFooter,
} from "./render.js";

export { sourceDisplayName };

const CHIP_ORDER = [
  "gem_seamless",
  "ecmwf_ifs",
  "ecmwf_aifs025_single",
  "ukmo_seamless",
  "icon_seamless",
  "gfs_seamless",
  "jma_seamless",
  "cma_grapes_global",
  "meteofrance_seamless",
];

const CONSENSUS_BAR_GRADIENT =
  "linear-gradient(90deg, #FF5A5F, #4C8DFF, #3DD68C, #FFC531, #9B7BFF, #2EC4B6)";

function tierVarCss(tier) {
  if (tier === "High") return "var(--g2-ring-high)";
  if (tier === "Medium") return "var(--g2-ring-medium)";
  if (tier === "Low") return "var(--g2-ring-low)";
  return "var(--g2-ink)";
}

export function orderedModels(forecast) {
  const inFile = forecast.sources.filter((s) => s.id !== "normal");
  const known = CHIP_ORDER.map((id) => inFile.find((s) => s.id === id)).filter(Boolean);
  const rest = inFile.filter((s) => !CHIP_ORDER.includes(s.id));
  return [...known, ...rest];
}

export function dayShares(day) {
  const weighted = (day?.weights ?? []).filter((w) => w.weight > 0);
  const total = weighted.reduce((sum, w) => sum + w.weight, 0);
  if (total <= 0) return [];
  return weighted.map((w) => ({ id: w.id, share: w.weight / total }));
}

// MARK: Track record formatting (mirrors TrackRecordText.swift)

function tempDiff(celsius, tempUnit) {
  return tempUnit === "fahrenheit" ? (celsius * 9) / 5 : celsius;
}

function oneDecimal(value) {
  const tenths = roundHalfAway(value * 10) / 10;
  const v = tenths === 0 ? 0 : tenths;
  return v.toFixed(1).replace(/-/g, MINUS);
}

export function trackMissValue(miss, variable, units) {
  if (miss == null || !Number.isFinite(miss)) return MISSING;
  if (variable === "high" || variable === "low") {
    return oneDecimal(tempDiff(miss, units.temperature));
  }
  if (units.rain === "inches") {
    const h = roundHalfAway((miss / 25.4) * 100) / 100;
    return h.toFixed(2);
  }
  return oneDecimal(miss);
}

export function trackUnitSymbol(variable, units) {
  if (variable === "high" || variable === "low") {
    return units.temperature === "fahrenheit" ? "°F" : "°C";
  }
  return units.rain === "inches" ? "in" : "mm";
}

export function trackFixDirection(bias, tempUnit) {
  if (bias == null || !Number.isFinite(bias)) return "none";
  const fix = roundHalfAway(-tempDiff(bias, tempUnit) * 10) / 10;
  if (fix > 0) return "up";
  if (fix < 0) return "down";
  return "none";
}

export function trackFixPill(bias, tempUnit) {
  if (bias == null || !Number.isFinite(bias)) return MISSING;
  const fix = roundHalfAway(-tempDiff(bias, tempUnit) * 10) / 10;
  const text = oneDecimal(Math.abs(fix));
  if (fix > 0) return `+${text}°`;
  if (fix < 0) return `${MINUS}${text}°`;
  return `${text}°`;
}

export function trackHabitSentence(bias, variable, tempUnit) {
  if (bias == null || !Number.isFinite(bias)) {
    return variable === "high" ? "Highs: too few days for a habit fix" : "Lows: too few days for a habit fix";
  }
  const diff = tempDiff(bias, tempUnit);
  const rounded = roundHalfAway(diff * 10) / 10;
  const sym = tempUnit === "fahrenheit" ? "°F" : "°C";
  const amount = `${oneDecimal(Math.abs(diff))}${NBSP}${sym}`;
  const prefix = variable === "high" ? "Highs" : "Lows";
  if (rounded > 0) return `${prefix} run ${amount} warm here`;
  if (rounded < 0) return `${prefix} run ${amount} cold here`;
  return `${prefix} right on average here`;
}

function usualDays(rows) {
  const counts = new Map();
  for (const r of rows) {
    if (r.days != null) counts.set(r.days, (counts.get(r.days) ?? 0) + 1);
  }
  let bestKey = null;
  let bestCount = -1;
  for (const [k, v] of counts) {
    if (v > bestCount || (v === bestCount && k > bestKey)) {
      bestKey = k;
      bestCount = v;
    }
  }
  return bestKey;
}

function daysShort(days) {
  return days === 1 ? "1 day" : `${days} days`;
}

function trackRows(forecast, variable, lead, basis) {
  const record = forecast.trackRecord;
  if (!record) return [];
  const placeName = forecast.place.name;
  let consensus;
  let sources;

  if (basis === "archive") {
    if (!record.archive) return [];
    const c = record.archive.consensus.find((x) => x.lead === lead)?.[variable] ?? null;
    consensus = { id: "consensus", name: "Consensus", miss: c?.miss ?? null, days: c?.days ?? null, weight: null, isConsensus: true };
    sources = record.archive.sources
      .filter((s) => s.lead === lead && s[variable])
      .map((s) => ({
        id: s.id,
        name: sourceDisplayName(s.id, forecast.sources, placeName),
        miss: s[variable].miss,
        days: s[variable].days,
        weight: s[variable].weight,
        isConsensus: false,
      }));
  } else {
    if (!record.live) return [];
    const c = record.live.consensus?.find((x) => x.lead === lead)?.[variable] ?? null;
    consensus = { id: "consensus", name: "Consensus", miss: c?.miss ?? null, days: c?.days ?? null, weight: null, isConsensus: true };
    sources = record.live.sources
      .filter((s) => s.lead === lead && s[variable])
      .map((s) => ({
        id: s.id,
        name: sourceDisplayName(s.id, forecast.sources, placeName),
        miss: s[variable].miss,
        days: s[variable].days,
        weight: null,
        isConsensus: false,
      }));
  }

  sources.sort((a, b) => {
    if (a.miss != null && b.miss != null) return a.miss === b.miss ? a.name.localeCompare(b.name) : a.miss - b.miss;
    if (a.miss != null) return -1;
    if (b.miss != null) return 1;
    return a.name.localeCompare(b.name);
  });
  return [consensus, ...sources];
}

// MARK: Shared Consensus pieces

function renderSourceBar(weights, sizeClass = "small") {
  const shown = (weights ?? []).filter((w) => w.weight > 0);
  const total = shown.reduce((s, w) => s + w.weight, 0);
  if (!shown.length || total <= 0) {
    return `<div class="cons-source-bar is-${sizeClass} is-empty" aria-hidden="true"></div>`;
  }
  return `<div class="cons-source-bar is-${sizeClass}" aria-hidden="true">
    ${shown
      .map(
        (w) =>
          `<span class="cons-bar-seg" style="flex:${w.weight};background:${sourceColor(w.id)}"></span>`
      )
      .join("")}
  </div>`;
}

function renderBigCertaintyRing(day, size, fontSize, noStation) {
  const empty = noStation || !day.highScored || day.certainty == null;
  const stroke = (8 * size) / 72;
  const text = empty ? MISSING : formatPercent(day.certainty);
  return `<div class="cons-big-ring" style="width:${size}px;height:${size}px">
    ${renderCertaintyRing(day.certainty, day.certaintyTier, size, stroke, empty)}
    <span class="cons-big-ring-text${empty ? " is-empty" : ""}" style="font-size:${fontSize}px">${esc(text)}</span>
  </div>`;
}

function renderSourceChip(id, name) {
  return `<span class="cons-chip">
    <span class="cons-chip-dot" style="background:${sourceColor(id)}"></span>
    <span>${esc(name)}</span>
  </span>`;
}

function renderChoiceSegments(action, dataKey, options, selected) {
  return `<div class="choice-segments" role="group">
    ${options
      .map((opt) => {
        const active = String(opt.value) === String(selected);
        return `<button type="button" class="choice-seg-btn${active ? " is-active" : ""}" data-action="${action}" data-${dataKey}="${esc(opt.value)}" aria-pressed="${active ? "true" : "false"}">${esc(opt.label)}</button>`;
      })
      .join("")}
  </div>`;
}

function registerInfo(infoStore, key, title, body) {
  infoStore[key] = { title, body };
  return `<button type="button" class="info-icon-btn" data-action="open-consensus-info" data-info-key="${esc(key)}" aria-label="${esc(title)}">
    ${uiIcon("info", 15)}
  </button>`;
}

function renderStepCard(number, title, bodyText, innerHtml, infoStore) {
  const infoBtn = registerInfo(infoStore, `step-${number}`, title, bodyText);
  return `<section class="g2-section cons-step-card">
    <div class="cons-step-head">
      <span class="cons-step-num" aria-hidden="true">${number}</span>
      <h2>${esc(title)}</h2>
      ${infoBtn}
    </div>
    ${innerHtml}
  </section>`;
}

// MARK: Cards

function renderHeroCard(forecast, infoStore) {
  const place = forecast.place;
  const noStation = place.consensusOnly;
  const firstDay = forecast.days[0];
  const heroTitle = "Many forecasts in. One consensus out.";
  const heroBody = noStation
    ? `We bring in several leading models. ${place.name} has no station record we can check against, so every model counts the same.`
    : `Adaptive Consensus checks each model against station records used for ${place.name}. Models that have done better get more weight, and Certainty shows how sure we are.`;

  const infoBtn = registerInfo(infoStore, "hero", heroTitle, heroBody);

  let diagramHtml = "";
  if (firstDay) {
    const shares = dayShares(firstDay);
    diagramHtml = `<div class="cons-hero-diagram">
      <div class="cons-dot-grid" aria-hidden="true">
        ${shares.map((s) => `<span class="cons-dot-ball" style="background:${sourceColor(s.id)}"></span>`).join("")}
      </div>
      <span class="cons-diagram-arrow" aria-hidden="true">${uiIcon("arrow-right", 16)}</span>
      <div class="cons-diagram-bar-col">
        ${
          noStation
            ? `<div class="cons-source-bar is-small is-plain" aria-hidden="true"></div>`
            : renderSourceBar(firstDay.weights, "small")
        }
        <span class="cons-diagram-word">${noStation ? "plain average" : "consensus"}</span>
      </div>
      <span class="cons-diagram-arrow" aria-hidden="true">${uiIcon("arrow-right", 16)}</span>
      ${renderBigCertaintyRing(firstDay, 62, 16, noStation)}
    </div>`;
  }

  return `<section class="g2-section cons-hero-card">
    <div class="cons-caps">CEDAR SKY</div>
    <div class="cons-hero-head">
      <h2 class="cons-hero-title">Many forecasts in.<br>One consensus out.</h2>
      ${infoBtn}
    </div>
    ${diagramHtml}
  </section>`;
}

function renderGatherStep(forecast, infoStore) {
  const models = orderedModels(forecast);
  const normal = forecast.sources.find((s) => s.id === "normal");
  const placeName = forecast.place.name;
  const text = normal
    ? `We check each source for new forecast runs and pull them as they come out. Further out, ${placeName}'s 1991 to 2020 normal joins in as one more source.`
    : "We check each source for new forecast runs and pull them as they come out.";
  const modelsHead = (models.length === 1 ? "1 forecast model" : `${models.length} forecast models`).toUpperCase();

  return renderStepCard(
    1,
    "We gather",
    text,
    `<div class="cons-caps">${esc(modelsHead)}</div>
    <div class="cons-chip-flow">
      ${models.map((m) => renderSourceChip(m.id, sourceDisplayName(m.id, forecast.sources, placeName))).join("")}
    </div>
    ${
      normal
        ? `<div class="cons-caps">PLUS THE NORMAL</div>
          <div class="cons-chip-flow">${renderSourceChip(normal.id, sourceDisplayName(normal.id, forecast.sources, placeName))}</div>`
        : ""
    }`,
    infoStore
  );
}

function renderTrackRecordChart(forecast, stationName, state, units) {
  const record = forecast.trackRecord;
  if (!record || !record.archive || !record.archive.sources.length) {
    return `<p class="cons-note">Each source's track record is not in this forecast file yet.</p>`;
  }

  const leads = record.leads.filter((l) => record.archive.sources.some((s) => s.lead === l));
  const variable = state.trackVar || "high";
  const lead = leads.includes(state.trackLead) ? state.trackLead : (leads[0] ?? 1);
  const liveDaysEntry = record.live?.days.find((d) => d.lead === lead);
  const liveDays = liveDaysEntry?.days ?? 0;
  const liveMin = record.live?.minDays ?? 20;
  const liveRows = trackRows(forecast, variable, lead, "live");
  const liveReady = Boolean(record.live && liveDays >= liveMin && liveRows.some((r) => !r.isConsensus && r.miss != null));
  const shownBasis = liveReady && state.trackBasis === "live" ? "live" : "archive";

  const rows = shownBasis === "live" ? liveRows : trackRows(forecast, variable, lead, "archive");
  const longest = Math.max(0, ...rows.map((r) => r.miss ?? 0));
  const usual = usualDays(rows.filter((r) => !r.isConsensus));

  const varWord = variable === "high" ? "highs" : variable === "low" ? "lows" : "rain";
  const missHead = `AVERAGE MISS, DAY ${lead} ${varWord.toUpperCase()}, ${trackUnitSymbol(variable, units).toUpperCase()}`;

  const rowsHtml = rows
    .map((r) => {
      const val = trackMissValue(r.miss, variable, units);
      let caption = null;
      if (r.miss == null) {
        caption =
          r.isConsensus && shownBasis === "live" && r.days == null
            ? "Not recorded yet"
            : `Too few days (${r.days ?? 0})`;
      } else if (r.days != null && r.days !== usual && !r.isConsensus) {
        caption = daysShort(r.days);
      }
      const weightText =
        shownBasis === "archive" && !r.isConsensus
          ? r.weight != null
            ? formatShare(r.weight)
            : MISSING
          : "";
      const pct = r.miss != null && longest > 0 ? Math.max(4, Math.min(100, (r.miss / longest) * 100)) : 0;
      const barBg = r.isConsensus ? CONSENSUS_BAR_GRADIENT : sourceColor(r.id);

      return `<div class="miss-row${r.isConsensus ? " is-consensus" : ""}">
        <div class="miss-name">
          <div>${esc(r.name)}</div>
          ${caption ? `<div class="miss-caption">${esc(caption)}</div>` : ""}
        </div>
        <div class="miss-bar-track" aria-hidden="true">
          ${r.miss != null ? `<div class="miss-bar-fill" style="width:${pct.toFixed(1)}%;background:${barBg}"></div>` : ""}
        </div>
        <div class="miss-val">${esc(val)}</div>
        ${shownBasis === "archive" ? `<div class="miss-weight">${esc(weightText)}</div>` : ""}
      </div>`;
    })
    .join("");

  let sourceNote;
  if (shownBasis === "archive") {
    const w = record.archive.missWindow;
    const st = stationName || "the station";
    if (w) {
      sourceNote = `From each source's archived forecasts, scored against ${st} for the ${w.days} days ${formatDayMonth(w.from)} to ${formatDayMonth(w.to)}. Not our own record.`;
      if (record.stationThrough && record.stationThrough.raw < w.to.raw) {
        sourceNote += ` Station data through ${formatDayMonth(record.stationThrough)}.`;
      }
    } else {
      sourceNote = "From each source's archived forecasts, scored against the station. Not our own record.";
    }
  } else {
    const st = stationName || "the station";
    const days = record.live?.window?.days ?? 60;
    sourceNote = `From our own saved forecasts and the consensus we issued, scored against ${st} over the last ${days} days. Not the archive.`;
  }

  const weightNote =
    shownBasis === "archive"
      ? `Weight is each source's share of today's consensus for ${varWord}, day ${lead}. It comes from the miss left after the habit fix (step 3), so a source with a steady habit can miss by more and still count. A dash: not used today.`
      : null;

  let liveNoteHtml = "";
  if (!liveReady && record.live) {
    const liveMsg = record.live.since
      ? `Our own record started ${formatDayMonth(record.live.since)}: ${liveDays} of the ${liveMin} days needed for day ${lead} so far. Too few to score, so none of it is shown yet.`
      : "Our own record has not started here yet.";
    liveNoteHtml = `<div class="live-note-box">
      <div class="cons-caps">OUR OWN RECORD</div>
      <p>${esc(liveMsg)}</p>
    </div>`;
  }

  return `<div class="track-chart-wrap">
    ${renderChoiceSegments(
      "set-track-var",
      "val",
      [
        { value: "high", label: "Highs" },
        { value: "low", label: "Lows" },
        { value: "rain", label: "Rain" },
      ],
      variable
    )}
    ${
      leads.length > 1
        ? renderChoiceSegments(
            "set-track-lead",
            "val",
            leads.map((l) => ({ value: l, label: `Day ${l}` })),
            lead
          )
        : ""
    }
    ${
      liveReady
        ? renderChoiceSegments(
            "set-track-basis",
            "val",
            [
              { value: "archive", label: "Archived runs" },
              { value: "live", label: "Our record" },
            ],
            shownBasis
          )
        : ""
    }
    <div class="miss-chart">
      <div class="miss-head-row">
        <span class="cons-caps">${esc(missHead)}</span>
        ${shownBasis === "archive" ? `<span class="cons-caps miss-weight-head">WEIGHT</span>` : ""}
      </div>
      ${rowsHtml}
      ${usual != null ? `<p class="cons-note">Each row covers ${esc(daysShort(usual))} unless it says otherwise.</p>` : ""}
    </div>
    <p class="cons-note">${esc(sourceNote)}</p>
    ${weightNote ? `<p class="cons-note">${esc(weightNote)}</p>` : ""}
    ${liveNoteHtml}
  </div>`;
}

function renderHomeworkStep(forecast, state, units, infoStore) {
  const place = forecast.place;
  const noStation = place.consensusOnly || !place.truthStation;
  const text = noStation
    ? `${place.name} has no weather station of its own, so the models' forecasts can't be checked against local readings here.`
    : `We score each source's recent forecasts against what really happened at the ${place.truthStation.name} weather station.`;

  if (noStation) {
    return renderStepCard(
      2,
      "We check their homework",
      text,
      `<div class="cons-facts-row">
        <div class="fact-tile">
          <div class="fact-label">Checked against</div>
          <div class="fact-value">No station here</div>
        </div>
      </div>`,
      infoStore
    );
  }

  const st = place.truthStation;
  return renderStepCard(
    2,
    "We check their homework",
    text,
    `<div class="cons-facts-row">
      <div class="fact-tile">
        <div class="fact-label">Checked against</div>
        <div class="fact-value">${esc(`${st.name} (${st.network})`)}</div>
      </div>
      ${
        forecast.weightsAsOf
          ? `<div class="fact-tile">
              <div class="fact-label">Latest scores</div>
              <div class="fact-value">${esc(formatDateShort(forecast.weightsAsOf))}</div>
            </div>`
          : ""
      }
    </div>
    ${renderTrackRecordChart(forecast, st.name, state, units)}`,
    infoStore
  );
}

function renderHabitsStep(forecast, state, units, infoStore) {
  const noStation = forecast.place.consensusOnly;
  const placeName = forecast.place.name;
  const text = noStation
    ? `Habit fixes need a local station's readings, so none are made in ${placeName}. Each model's forecast is used as it comes.`
    : `Every source has quirks in ${placeName}. We correct them before they count, using the last 30 days of results.`;

  if (noStation) {
    return renderStepCard(3, "We fix their habits", text, "", infoStore);
  }

  const record = forecast.trackRecord;
  if (!record || !record.archive || !record.archive.sources.length) {
    return renderStepCard(
      3,
      "We fix their habits",
      text,
      `<p class="cons-note">Each source's habit fix is not in this forecast file yet.</p>`,
      infoStore
    );
  }

  const habitVar = state.habitVar === "low" ? "low" : "high";
  const habits = record.archive.sources
    .filter((s) => s.lead === 1 && s[habitVar])
    .map((s) => ({
      id: s.id,
      name: sourceDisplayName(s.id, forecast.sources, placeName),
      bias: s[habitVar].bias,
      days: s[habitVar].biasDays,
    }))
    .sort((a, b) => {
      if (a.bias != null && b.bias != null) {
        const diff = Math.abs(b.bias) - Math.abs(a.bias);
        return diff !== 0 ? diff : a.name.localeCompare(b.name);
      }
      if (a.bias != null) return -1;
      if (b.bias != null) return 1;
      return a.name.localeCompare(b.name);
    });

  const w = record.archive.biasWindow;
  const note = w
    ? `Averaged over the ${w.days} days ${formatDayMonth(w.from)} to ${formatDayMonth(w.to)}, from the same archived forecasts as step 2. Each model's rain amount is used as it is. Where our own totals have run high against the rain gauge, we trim ordinary rain days up to 5 days ahead.`
    : "Each model's rain amount is used as it is. Where our own totals have run high against the rain gauge, we trim ordinary rain days up to 5 days ahead.";

  return renderStepCard(
    3,
    "We fix their habits",
    text,
    `<div class="habit-list-wrap">
      ${renderChoiceSegments(
        "set-habit-var",
        "val",
        [
          { value: "high", label: "Highs" },
          { value: "low", label: "Lows" },
        ],
        habitVar
      )}
      <div class="cons-caps">DAY 1 HABITS</div>
      <div class="habit-rows">
        ${habits
          .map((h) => {
            const dir = trackFixDirection(h.bias, units.temperature);
            const tint = fixPillColors(dir);
            return `<div class="habit-row">
              <div class="habit-row-left">
                <span class="habit-swatch" style="background:${sourceColor(h.id)}"></span>
                <div>
                  <div class="habit-name">${esc(h.name)}</div>
                  <div class="habit-sent">${esc(trackHabitSentence(h.bias, habitVar, units.temperature))}</div>
                </div>
              </div>
              <span class="habit-pill" style="background:${tint.fill};color:${tint.ink}">${esc(trackFixPill(h.bias, units.temperature))}</span>
            </div>`;
          })
          .join("")}
      </div>
      <p class="cons-note">${esc(note)}</p>
    </div>`,
    infoStore
  );
}

function renderWeightStep(forecast, infoStore) {
  const noStation = forecast.place.consensusOnly;
  const placeName = forecast.place.name;
  const text = noStation
    ? "Weights come from each model's local track record. With no station here, every model counts the same, so there are no weights to show."
    : "Sources that have been closer lately count for more. Weights update as new scores come in, so the consensus leans toward whoever is doing best right now. Shares shown are for the high.";

  if (noStation) {
    const models = orderedModels(forecast);
    const head = (models.length === 1 ? "1 model, each counting the same" : `${models.length} models, each counting the same`).toUpperCase();
    return renderStepCard(
      4,
      "We weight by track record",
      text,
      `<div class="cons-caps">${esc(head)}</div>
      <div class="cons-chip-flow">
        ${models.map((m) => renderSourceChip(m.id, sourceDisplayName(m.id, forecast.sources, placeName))).join("")}
      </div>`,
      infoStore
    );
  }

  const firstDay = forecast.days[0];
  const shiftDays = [1, 7, 13]
    .map((lead) => forecast.days.find((d) => d.day === lead))
    .filter(Boolean);

  let day1Html = "";
  if (firstDay) {
    const shares = dayShares(firstDay);
    day1Html = `<div class="cons-caps">${esc(`${formatFullWeekday(firstDay.date)}'s consensus`.toUpperCase())}</div>
      ${renderSourceBar(firstDay.weights, "large")}
      <div class="cons-legend-grid">
        ${shares
          .map(
            (s) => `<div class="cons-legend-item">
              <span class="cons-legend-swatch" style="background:${sourceColor(s.id)}"></span>
              <span class="cons-legend-name">${esc(sourceDisplayName(s.id, forecast.sources, placeName))}</span>
              <span class="cons-legend-share">${esc(formatShare(s.share))}</span>
            </div>`
          )
          .join("")}
      </div>`;
  }

  let shiftHtml = "";
  if (shiftDays.length) {
    const last = shiftDays[shiftDays.length - 1];
    const normalShare = dayShares(last).find((s) => s.id === "normal");
    let shiftText =
      "Not every model runs two weeks ahead, and each one's track record changes with the range, so the tuning changes from day to day.";
    if (normalShare) {
      const normalName = sourceDisplayName("normal", forecast.sources, placeName);
      shiftText += ` On day ${last.day}, the ${normalName} is ${formatShare(normalShare.share)} of the high.`;
    }
    shiftHtml = `<div class="cons-caps cons-caps-spaced">FURTHER OUT, THE CONSENSUS SHIFTS</div>
      <div class="cons-shift-list">
        ${shiftDays
          .map(
            (d) => `<div class="cons-shift-row">
              <span class="cons-shift-day">Day ${d.day}</span>
              ${renderSourceBar(d.weights, "small")}
            </div>`
          )
          .join("")}
      </div>
      <p class="cons-note shift-note">${esc(shiftText)}</p>`;
  }

  return renderStepCard(4, "We weight by track record", text, `${day1Html}${shiftHtml}`, infoStore);
}

function renderSureStep(forecast, units, infoStore) {
  const noStation = forecast.place.consensusOnly;
  const band = certaintyBand(units.temperature);
  const text = noStation
    ? `Certainty is the odds a day's high lands within ${band} of our number. It's measured against a local weather station, so here each day's ring stays empty, with a dash.`
    : `The ring on every day is the odds its high lands within ${band} of our number. Think of it as days out of 10.`;

  let examplesHtml = "";
  if (noStation && forecast.days[0]) {
    examplesHtml = `<div class="cons-example-row">
      ${renderBigCertaintyRing(forecast.days[0], 50, 13, true)}
      <div>
        <div class="cons-example-title">Certainty not measured</div>
        <div class="cons-example-note">No weather station here to check against</div>
      </div>
    </div>`;
  } else {
    const examples = ["High", "Medium", "Low"]
      .map((tier) => forecast.days.find((d) => d.certainty != null && d.certaintyTier === tier))
      .filter(Boolean);
    examplesHtml = examples
      .map((day) => {
        const dots = filledDots(day.certainty);
        return `<div class="cons-example-row">
          ${renderBigCertaintyRing(day, 50, 13, false)}
          <div class="cons-example-copy">
            <div class="cons-example-title">${esc(`${formatDateShort(day.date)} · ${day.certaintyTier}`)}</div>
            <div class="cert-dots" aria-hidden="true">
              ${Array.from({ length: 10 }, (_, i) => `<span class="cert-dot${i < dots ? " is-filled" : ""}" style="${i < dots ? `background:${tierVarCss(day.certaintyTier)}` : ""}"></span>`).join("")}
            </div>
            <div class="cons-example-note">About ${dots} of 10 days like this land within ${esc(band)}.</div>
          </div>
        </div>`;
      })
      .join("");
  }

  const chartHtml = `<div class="cons-caps cons-caps-spaced">HOW SURE WE ARE, DAY BY DAY</div>
    <div class="cert-day-chart" aria-label="Certainty by day">
      ${forecast.days
        .map((d) => {
          const pct = noStation || !d.highScored || d.certainty == null ? 0 : Math.max(0, Math.min(100, d.certainty));
          return `<div class="cert-day-col">
            <div class="cert-day-bar-slot${noStation || !d.highScored ? " is-empty" : ""}">
              ${pct > 0 ? `<div class="cert-day-bar" style="height:${pct}%;background:${tierVarCss(d.certaintyTier)}"></div>` : ""}
            </div>
            <div class="cert-day-wd">${esc(formatNarrowWeekday(d.date))}</div>
          </div>`;
        })
        .join("")}
    </div>`;

  return renderStepCard(
    5,
    "We tell you how sure we are",
    text,
    `<div class="cons-examples-list">${examplesHtml}</div>${chartHtml}`,
    infoStore
  );
}

// MARK: Tested on real weather card (mirrors TestedCard.swift)

export function renderTestedCard(backtest, placeName, sources, units) {
  if (!backtest) return "";
  const daysSpan = (backtest.scoredTo.utcMidnight.getTime() - backtest.scoredFrom.utcMidnight.getTime()) / 86_400_000 + 1;
  const months = roundHalfAway(daysSpan / (365.25 / 12));
  const heading = (
    months === 12
      ? `Tested on a year of real ${placeName} weather`
      : `Tested on ${months} months of real ${placeName} weather`
  ).toUpperCase();

  const d1 = backtest.leads.find((l) => l.lead === 1);
  const baseName = sourceDisplayName(backtest.baseline, sources, placeName);
  const cVal = d1?.high?.consensus != null ? `${trackMissValue(d1.high.consensus, "high", units)}°` : MISSING;
  const bVal = d1?.high?.baseline != null ? `${trackMissValue(d1.high.baseline, "high", units)}°` : MISSING;

  const closer = (t) => (t?.consensus != null && t?.baseline > 0 ? roundHalfAway((1 - t.consensus / t.baseline) * 100) : null);
  const hiCloser = closer(d1?.high);
  const loCloser = closer(d1?.low);
  let sent1 = null;
  if (hiCloser != null && loCloser != null) {
    sent1 =
      hiCloser > 0 && loCloser > 0
        ? `${hiCloser}% closer than ${baseName} alone on day 1 highs, and ${loCloser}% on lows.`
        : `Day 1 highs: ${hiCloser}% against ${baseName} alone; lows: ${loCloser}%.`;
  }

  const maxLead = Math.max(0, ...backtest.leads.map((l) => l.lead));
  let through = 0;
  for (let lead = 1; lead <= maxLead; lead++) {
    const l = backtest.leads.find((x) => x.lead === lead);
    const highs = l?.high?.sources ?? [];
    const lows = l?.low?.sources ?? [];
    if (!highs.length || !lows.length) break;
    if ([...highs, ...lows].every((s) => s.consensusCloser)) through = lead;
    else break;
  }
  let sent2 = null;
  if (through === 1) {
    sent2 = `Closer than every single source on highs and lows on day${NBSP}1.`;
  } else if (through === maxLead && through > 1) {
    sent2 = `Closer than every single source on highs and lows, at every range from 1 to ${maxLead} days.`;
  } else if (through > 1) {
    sent2 = `Closer than every single source on highs and lows at days 1 to ${through}.`;
  }
  const sentence = [sent1, sent2].filter(Boolean).join(" ");

  const station = backtest.station?.name || "the station";
  const d1Days = d1?.high?.days ?? 0;
  const how = backtest.method?.pastDataOnly
    ? `A backtest: each day was rebuilt from archived forecasts using only data from before it, then checked against ${station}.`
    : `A backtest on archived forecasts, checked against ${station}.`;
  const when = `Scored ${formatDayMonthYear(backtest.scoredFrom)} to ${formatDayMonthYear(backtest.scoredTo)}, ${d1Days} days for day 1 highs. Not our own live record.`;

  return `<section class="g2-section tested-card">
    <div class="cons-caps">${esc(heading)}</div>
    <div class="tested-tiles">
      <div class="tested-tile is-ours">
        <div class="tested-tile-label">Cedar Sky</div>
        <div class="tested-tile-val">${esc(cVal)}</div>
        <div class="tested-tile-cap">average miss, day${NBSP}1 highs</div>
      </div>
      <div class="tested-tile is-baseline">
        <div class="tested-tile-label">${esc(`One model alone (${baseName})`)}</div>
        <div class="tested-tile-val">${esc(bVal)}</div>
        <div class="tested-tile-cap">average miss, day${NBSP}1 highs</div>
      </div>
    </div>
    ${sentence ? `<p class="cons-body-text">${esc(sentence)}</p>` : ""}
    <p class="cons-note">${esc(`${how} ${when}`)}</p>
  </section>`;
}

// MARK: Consensus Explorer (mirrors ConsensusScreen.swift explorer)

function renderConsensusExplorer(forecast, state, sky, units) {
  const now = state.now || new Date();
  const place = forecast.place;
  const painted = Boolean(sky?.paintingUrl);
  const localTime = formatPlaceDateTime(now, place.timeZone);
  const days = upcomingDaysFor(forecast, now);
  const choice = days.find((d) => d.date.raw === state.consensusSelectedDate) ?? days[0] ?? null;

  let infoBtn = "";
  if (place.consensusOnly) {
    infoBtn = `<button type="button" class="place-info-btn is-no-station" data-action="open-no-station-info" aria-label="No local weather station">${uiIcon("info-filled", 22)}</button>`;
  } else if (place.isTownBlend) {
    infoBtn = `<button type="button" class="place-info-btn is-town-blend" data-action="open-town-blend-info" aria-label="How ${esc(place.name)} is checked">${uiIcon("info-filled", 22)}</button>`;
  }

  const localNow = localDateOf(now, place.timeZone);
  const tomorrowDate = localNow ? localDateAddDays(localNow, 1) : null;

  let dayBlock = "";
  if (choice) {
    const isTomorrow = tomorrowDate && choice.date.raw === tomorrowDate.raw;
    const title = isTomorrow ? "Tomorrow’s high" : `Day ${choice.day} high`;

    const pickerHtml = `<div class="consensus-day-picker" role="tablist" aria-label="Choose a forecast day">
      ${days
        .map((item, idx) => {
          const active = item.date.raw === choice.date.raw;
          return `<button type="button" role="tab" aria-selected="${active ? "true" : "false"}" class="consensus-day-tab${active ? " is-active" : ""}" data-action="select-consensus-day" data-date="${esc(item.date.raw)}">
            <span class="consensus-day-wd">${esc(formatWeekday(item.date))}</span>
            ${idx >= 7 ? `<span class="consensus-day-dm">${esc(formatDayMonth(item.date))}</span>` : ""}
          </button>`;
        })
        .join("")}
    </div>`;

    dayBlock = `
      ${renderForecastHigh(choice, {
        title,
        noStation: place.consensusOnly,
        large: true,
        besideReading: false,
        sky,
        forecast,
        units,
        infoDay: choice.day,
      })}
      ${pickerHtml}
      ${renderSourceWeights(choice, {
        sources: forecast.sources,
        placeName: place.name,
        units,
        collapsible: true,
        expanded: Boolean(state.consensusSourcesExpanded),
        toggleAction: "toggle-consensus-sources",
      })}
    `;
  }

  return `<div class="consensus-explorer">
    <div class="consensus-header-band${painted ? " has-wave-painting" : ""}">
      ${renderSkyIllustration(sky, { wave: true })}
      <div class="consensus-header-copy sky-scrim-label">
        <header class="place-header">
          <div class="place-title-block">
            <h1>${esc(place.name)}</h1>
            <div class="place-local-time">${esc(localTime)}</div>
          </div>
          ${infoBtn}
        </header>
        <div class="consensus-page-title">Consensus</div>
      </div>
    </div>
    ${dayBlock}
  </div>`;
}

// MARK: Full Consensus Page

export function renderConsensusPage(state, sky) {
  const forecast = state.forecast;
  const units = unitsFromSettings(state.settings);

  if (state.loading && !forecast) {
    return `<div class="empty-state-wrap">
      <div class="loader-box">
        <div class="loader-circles">${brandCirclesSvg(40)}</div>
        <div class="loader-caption">Loading forecast</div>
      </div>
    </div>`;
  }

  if (!forecast) {
    return `<div class="empty-state-wrap">
      <section class="card empty-card">
        ${brandCirclesSvg(48)}
        <h2>No forecast yet</h2>
        <p>${esc(state.error || "Could not load the forecast.")}</p>
        <button type="button" class="retry-btn" data-action="retry-load">Try again</button>
      </section>
    </div>`;
  }

  const infoStore = {};
  state.consensusInfos = infoStore;

  return `<div class="consensus-page">
    ${renderConsensusExplorer(forecast, state, sky, units)}
    <div class="consensus-columns">
      <div class="consensus-col">
        ${renderHeroCard(forecast, infoStore)}
        ${renderGatherStep(forecast, infoStore)}
        ${renderHomeworkStep(forecast, state, units, infoStore)}
        ${renderHabitsStep(forecast, state, units, infoStore)}
      </div>
      <div class="consensus-col">
        ${renderWeightStep(forecast, infoStore)}
        ${renderSureStep(forecast, units, infoStore)}
        ${state.backtest ? renderTestedCard(state.backtest, forecast.place.name, forecast.sources, units) : ""}
        ${renderCreditsFooter(forecast)}
        <div class="brand-signoff">${uiIcon("mountain", 40)} <span>Made in Kitimat, BC</span></div>
      </div>
    </div>
  </div>`;
}
