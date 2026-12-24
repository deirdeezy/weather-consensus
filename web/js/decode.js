// Lenient decoder for published Cedar Sky JSON (schema version 1)
// and places.json catalogue. Mirrors ios/ForecastShared/Data/PlaceForecast.swift,
// BetaForecast.swift, StationObservation.swift, EcccAlerts.swift and FogForecast.swift.

export const SUPPORTED_SCHEMA_VERSION = 1;
export const KNOWN_CONDITIONS = new Set(["clear", "partly", "cloudy", "rain", "snow", "mixed"]);
export const PRECIP_CONDITIONS = new Set(["rain", "snow", "mixed"]);

export class ForecastDecodeError extends Error {
  constructor(code, message) {
    super(message);
    this.name = "ForecastDecodeError";
    this.code = code;
  }
}

export function capPercent(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  const n = Math.round(value);
  if (n < 0 || n > 100) return null;
  return Math.min(99, n);
}

export function parseDate(value) {
  if (typeof value !== "string" || !value.trim()) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? new Date(ms) : null;
}

export function parseLocalDate(value) {
  if (typeof value !== "string") return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim());
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  const day = Number(m[3]);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  const utcMidnight = new Date(Date.UTC(year, month - 1, day));
  if (
    utcMidnight.getUTCFullYear() !== year ||
    utcMidnight.getUTCMonth() !== month - 1 ||
    utcMidnight.getUTCDate() !== day
  ) {
    return null;
  }
  return { raw: `${m[1]}-${m[2]}-${m[3]}`, year, month, day, utcMidnight };
}

/** The zone if this browser knows it, else the viewer's own, as in the apps. One bad name must not stop the page. */
function knownZone(value) {
  try {
    if (value) return new Intl.DateTimeFormat("en", { timeZone: value }) && value;
  } catch {
    // Not a time zone name.
  }
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

export function localDateOf(date, timeZone) {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: timeZone || "UTC",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const parts = {};
  for (const p of fmt.formatToParts(date)) {
    if (p.type !== "literal") parts[p.type] = p.value;
  }
  return parseLocalDate(`${parts.year}-${parts.month}-${parts.day}`);
}

export function localDateAddDays(localDate, delta) {
  const d = new Date(localDate.utcMidnight.getTime() + delta * 86_400_000);
  const y = String(d.getUTCFullYear()).padStart(4, "0");
  const m = String(d.getUTCMonth() + 1).padStart(2, "0");
  const day = String(d.getUTCDate()).padStart(2, "0");
  return parseLocalDate(`${y}-${m}-${day}`);
}

export function certaintyTierFrom(certainty, rawTier = null) {
  if (rawTier === "High" || rawTier === "Medium" || rawTier === "Low") {
    return rawTier;
  }
  if (typeof certainty !== "number" || !Number.isFinite(certainty)) return null;
  if (certainty >= 75) return "High";
  if (certainty >= 50) return "Medium";
  return "Low";
}

function asNum(v) {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function asInt(v) {
  return typeof v === "number" && Number.isFinite(v) ? Math.round(v) : null;
}

function asStr(v) {
  return typeof v === "string" ? v : null;
}

function asBool(v) {
  return typeof v === "boolean" ? v : null;
}

function asCondition(v) {
  return typeof v === "string" && KNOWN_CONDITIONS.has(v) ? v : null;
}

function decodeNow(raw) {
  if (!raw || typeof raw !== "object") return null;
  const observedAt = parseDate(raw.observed_at);
  if (!observedAt) return null;

  const vfRaw = raw.values_from && typeof raw.values_from === "object" ? raw.values_from : null;
  const valuesFrom = vfRaw
    ? {
        minuteAt: parseDate(vfRaw.minute_at),
        hourlyAt: parseDate(vfRaw.hourly_at),
        temp: asStr(vfRaw.temp),
        dewPoint: asStr(vfRaw.dew_point),
        humidity: asStr(vfRaw.humidity),
        wind: asStr(vfRaw.wind),
        gust: asStr(vfRaw.gust),
      }
    : null;

  const blendRaw = raw.blend && typeof raw.blend === "object" ? raw.blend : null;
  const blend = blendRaw
    ? {
        status: asStr(blendRaw.status),
        stationCount: asInt(blendRaw.station_count),
        oldestAt: parseDate(blendRaw.oldest_at),
        newestAt: parseDate(blendRaw.newest_at),
      }
    : null;
  const isBlended = Boolean(blend && blend.status === "blended" && (blend.stationCount ?? 0) > 0);

  const condRaw = raw.condition && typeof raw.condition === "object" ? raw.condition : null;
  const condition = condRaw
    ? {
        classRaw: asStr(condRaw.class),
        condition: asCondition(condRaw.class),
        falling: asBool(condRaw.falling),
        phase: asStr(condRaw.phase),
        cloudPct: asInt(condRaw.cloud_pct),
      }
    : null;

  const fhRaw = raw.fog_hint && typeof raw.fog_hint === "object" ? raw.fog_hint : null;
  const fogHint =
    fhRaw &&
    asInt(fhRaw.humidity) != null &&
    asNum(fhRaw.spread_c) != null &&
    asNum(fhRaw.wind_kmh) != null
      ? {
          basis: asStr(fhRaw.basis) ?? "station",
          humidity: asInt(fhRaw.humidity),
          spreadC: asNum(fhRaw.spread_c),
          windKMH: asNum(fhRaw.wind_kmh),
          observedAt: parseDate(fhRaw.observed_at),
          rule: asStr(fhRaw.rule),
          whileFalling: asBool(fhRaw.while_falling) === true,
        }
      : null;

  const stationRaw = raw.station && typeof raw.station === "object" ? raw.station : null;
  const station = stationRaw
    ? {
        id: asStr(stationRaw.id),
        name: asStr(stationRaw.name),
        network: asStr(stationRaw.network),
        distanceKM: asNum(stationRaw.distance_km),
      }
    : null;

  const shownAsOf = valuesFrom?.hourlyAt && valuesFrom.hourlyAt < observedAt ? valuesFrom.hourlyAt : observedAt;
  const cardAsOf =
    isBlended && blend?.oldestAt && blend.oldestAt < shownAsOf ? blend.oldestAt : shownAsOf;

  return {
    observedAt,
    fetchedAt: parseDate(raw.fetched_at),
    source: asStr(raw.source),
    station,
    temp: asNum(raw.temp),
    dewPoint: asNum(raw.dew_point),
    humidity: asNum(raw.humidity),
    windKMH: asNum(raw.wind_kmh),
    windDirDeg: asNum(raw.wind_dir_deg),
    gustKMH: asNum(raw.gust_kmh),
    pressureKPA: asNum(raw.pressure_kpa),
    pressureTendency: asStr(raw.pressure_tendency),
    pressureChange3hKPA: asNum(raw.pressure_change_3h_kpa),
    precip1hMM: asNum(raw.precip_1h_mm),
    snow1hCM: asNum(raw.snow_1h_cm),
    snowSoFarCM: asNum(raw.snow_so_far_cm),
    highSoFar: asNum(raw.high_so_far),
    lowSoFar: asNum(raw.low_so_far),
    precipSoFarMM: asNum(raw.precip_so_far_mm),
    soFarSince: parseDate(raw.so_far_since),
    soFarHours: asInt(raw.so_far_hours),
    valuesFrom,
    condition,
    fogHint,
    blend,
    isBlended,
    shownAsOf,
    cardAsOf,
  };
}

function decodeToday(raw) {
  if (!raw || typeof raw !== "object") return null;
  return {
    date: parseLocalDate(raw.date),
    high: asNum(raw.high),
    low: asNum(raw.low),
    highFrom: asStr(raw.high_from),
    lowFrom: asStr(raw.low_from),
    precipSoFarMM: asNum(raw.precip_so_far_mm),
    precipRestMM: asNum(raw.precip_rest_mm),
    precipMM: asNum(raw.precip_mm),
    precipChanceRest: asInt(raw.precip_chance_rest),
    condition: asCondition(raw.condition),
    verified: asBool(raw.verified),
  };
}

function decodeSeries(raw) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.time)) return [];
  const stepH = asInt(raw.step_h) ?? 1;
  const times = raw.time.map(parseDate);
  if (times.some((t) => !t)) return [];

  const condition = Array.isArray(raw.condition) ? raw.condition : [];
  const temp = Array.isArray(raw.temp) ? raw.temp : [];
  const feelsLike = Array.isArray(raw.feels_like) ? raw.feels_like : [];
  const precipChance = Array.isArray(raw.precip_chance) ? raw.precip_chance : [];
  const precipMM = Array.isArray(raw.precip_mm) ? raw.precip_mm : [];
  const windKMH = Array.isArray(raw.wind_kmh) ? raw.wind_kmh : [];
  const windDirDeg = Array.isArray(raw.wind_dir_deg) ? raw.wind_dir_deg : [];
  const snowCM = Array.isArray(raw.snow_cm) ? raw.snow_cm : [];
  const snowShare = Array.isArray(raw.snow_share) ? raw.snow_share : [];
  const cloudPct = Array.isArray(raw.cloud_pct) ? raw.cloud_pct : [];
  const agreement = Array.isArray(raw.agreement) ? raw.agreement : [];
  const bySourceRaw = raw.by_source && typeof raw.by_source === "object" ? raw.by_source : {};

  return times.map((time, i) => {
    const bySource = {};
    for (const [id, series] of Object.entries(bySourceRaw)) {
      if (!series || typeof series !== "object") continue;
      const tVal = Array.isArray(series.temp) ? asNum(series.temp[i]) : null;
      const pVal = Array.isArray(series.precip_mm) ? asNum(series.precip_mm[i]) : null;
      bySource[id] = { temp: tVal, precipMM: pVal };
    }
    const cloudVal = asNum(cloudPct[i]);
    return {
      time,
      hours: stepH,
      condition: asCondition(condition[i]),
      temp: asNum(temp[i]),
      feelsLike: asNum(feelsLike[i]),
      precipChance: asInt(precipChance[i]),
      precipMM: asNum(precipMM[i]),
      snowCM: asNum(snowCM[i]),
      snowShare: asNum(snowShare[i]),
      windKMH: asNum(windKMH[i]),
      windDirDeg: asNum(windDirDeg[i]),
      cloudPct: cloudVal == null ? null : Math.round(cloudVal),
      agreement: capPercent(agreement[i]),
      bySource,
    };
  });
}

function decodeAlerts(raw) {
  if (raw === undefined) return null; // an older file without the block
  // A block that is there but cannot be read says "not checked", never nothing.
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) raw = {};
  const source = asStr(raw.source) ?? "Environment and Climate Change Canada";
  const credit = asStr(raw.credit) ?? "Data Source: Environment and Climate Change Canada";
  let unreadableEvents = 0;
  const events = [];

  if (!Array.isArray(raw.events)) {
    unreadableEvents += 1;
  } else {
    for (const item of raw.events) {
      if (!item || typeof item !== "object") {
        unreadableEvents += 1;
        continue;
      }
      const description = asStr(item.description);
      const type = asStr(item.type);
      const issuedAt = item.issued_at == null ? null : parseDate(item.issued_at);
      const expiresAt = item.expires_at == null ? null : parseDate(item.expires_at);
      const badTime =
        (item.issued_at != null && !issuedAt) || (item.expires_at != null && !expiresAt);
      if (badTime || !description?.trim() || !type?.trim()) {
        unreadableEvents += 1;
      }
      const rawText = asStr(item.text);
      const ev = {
        type,
        priority: asStr(item.priority),
        colour: asStr(item.colour),
        description,
        issuedAt,
        expiresAt,
        url: asStr(item.url),
        text: rawText && rawText.trim() ? rawText : null,
        impact: asStr(item.impact)?.trim() || null,
        confidence: asStr(item.confidence)?.trim() || null,
        area: asStr(item.area)?.trim() || null,
      };
      ev.id = `${ev.description ?? ""}-${ev.issuedAt ? ev.issuedAt.getTime() : 0}-${ev.url ?? ""}`;
      events.push(ev);
    }
  }

  return {
    source,
    credit,
    licenceURL: asStr(raw.licence_url),
    siteName: asStr(raw.site_name),
    pageURL: asStr(raw.page_url),
    checkedAt: parseDate(raw.checked_at),
    fileSentAt: parseDate(raw.file_sent_at),
    staleAfterMinutes: asInt(raw.stale_after_minutes) ?? 90,
    fileStale: raw.stale !== false,
    checkVerified: raw.check_verified === true,
    checkProblem: asStr(raw.check_problem),
    events,
    unreadableEvents,
  };
}

function decodeFog(raw) {
  if (!raw || typeof raw !== "object") return null;
  const issuedAt = parseDate(raw.issued_at);
  if (!issuedAt) return null;
  const mentions = Array.isArray(raw.mentions)
    ? raw.mentions
        .filter((m) => m && typeof m === "object" && typeof m.text === "string")
        .map((m, idx) => ({
          id: `${m.date ?? ""}-${m.period ?? ""}-${idx}`,
          date: parseLocalDate(m.date),
          period: asStr(m.period),
          periodName: asStr(m.period_name),
          kind: asStr(m.kind),
          text: m.text,
          from: parseDate(m.from),
          to: parseDate(m.to),
          parts: Array.isArray(m.parts)
            ? m.parts
                .filter((p) => p && typeof p === "object")
                .map((p) => ({ date: parseLocalDate(p.date), part: asStr(p.part) }))
                .filter((p) => p.date && p.part)
            : [],
        }))
    : [];

  const alerts = Array.isArray(raw.alerts)
    ? raw.alerts
        .filter((a) => a && typeof a === "object" && typeof a.description === "string")
        .map((a, idx) => ({
          id: `${a.description}-${idx}`,
          type: asStr(a.type),
          colour: asStr(a.colour),
          description: a.description,
          issuedAt: parseDate(a.issued_at),
          expiresAt: parseDate(a.expires_at),
          url: asStr(a.url),
        }))
    : [];

  return {
    source: asStr(raw.source) ?? "Environment and Climate Change Canada",
    credit: asStr(raw.credit) ?? "Data Source: Environment and Climate Change Canada",
    licenceURL: asStr(raw.licence_url),
    siteName: asStr(raw.site_name),
    issuedAt,
    mentions,
    alerts,
  };
}

function decodeDay(raw, defaultScored) {
  if (!raw || typeof raw !== "object") return null;
  const dayNum = asInt(raw.day);
  const date = parseLocalDate(raw.date);
  if (dayNum == null || !date) return null;
  const high = asNum(raw.high);
  const certainty = high == null ? null : capPercent(raw.certainty);
  const tier = certainty == null ? null : certaintyTierFrom(certainty, asStr(raw.tier));
  const weights = Array.isArray(raw.weights)
    ? raw.weights
        .filter((w) => w && typeof w === "object" && typeof w.id === "string" && asNum(w.weight) != null)
        .map((w) => ({ id: w.id, weight: asNum(w.weight) }))
    : [];
  const scoredRaw = raw.scored && typeof raw.scored === "object" ? raw.scored : null;
  const highScored = scoredRaw && typeof scoredRaw.high === "boolean" ? scoredRaw.high : defaultScored;
  const normalRaw = raw.normal && typeof raw.normal === "object" ? raw.normal : null;
  const normal =
    normalRaw && (asNum(normalRaw.high) != null || asNum(normalRaw.low) != null)
      ? { high: asNum(normalRaw.high), low: asNum(normalRaw.low) }
      : null;

  const bySource = Array.isArray(raw.by_source)
    ? raw.by_source
        .filter((s) => s && typeof s === "object" && typeof s.id === "string")
        .map((s) => ({
          id: s.id,
          high: asNum(s.high),
          low: asNum(s.low),
          precipMM: asNum(s.precip_mm),
        }))
    : [];

  const highBySource =
    high != null && Array.isArray(raw.high_by_source)
      ? raw.high_by_source
          .filter(
            (s) =>
              s &&
              typeof s === "object" &&
              typeof s.id === "string" &&
              asNum(s.high) != null &&
              asNum(s.weight) != null
          )
          .map((s) => ({
            id: s.id,
            high: asNum(s.high),
            weight: asNum(s.weight),
          }))
      : null;

  return {
    day: dayNum,
    date,
    high,
    low: asNum(raw.low),
    precipMM: asNum(raw.precip_mm),
    precipChance: asInt(raw.precip_chance),
    certainty,
    certaintyTier: tier,
    weights,
    highScored,
    condition: asCondition(raw.condition),
    snowShare: asNum(raw.snow_share),
    snowCM: asNum(raw.snow_cm),
    hasSunnyBreaks: raw.sky_breaks === true,
    normal,
    bySource,
    highBySource,
  };
}

function decodeTrackWindow(raw) {
  if (!raw || typeof raw !== "object") return null;
  const from = parseLocalDate(raw.from);
  const to = parseLocalDate(raw.to);
  const days = asInt(raw.days);
  if (!from || !to || days == null) return null;
  return { from, to, days };
}

function decodeTrackMiss(raw) {
  if (!raw || typeof raw !== "object") return null;
  return {
    miss: asNum(raw.miss),
    days: asInt(raw.days),
  };
}

function decodeTrackScored(raw) {
  if (!raw || typeof raw !== "object") return null;
  return {
    weight: asNum(raw.weight),
    miss: asNum(raw.miss),
    days: asInt(raw.days),
    bias: asNum(raw.bias),
    biasDays: asInt(raw.bias_days),
  };
}

function decodeTrackRecord(raw) {
  if (!raw || typeof raw !== "object") return null;
  const leads = Array.isArray(raw.leads) ? raw.leads.map(asInt).filter((n) => n != null) : [];
  const archRaw = raw.archive && typeof raw.archive === "object" ? raw.archive : null;
  const archive = archRaw
    ? {
        basis: asStr(archRaw.basis) ?? "archive",
        missWindow: decodeTrackWindow(archRaw.miss_window),
        biasWindow: decodeTrackWindow(archRaw.bias_window),
        minDays: asInt(archRaw.min_days) ?? 20,
        consensus: Array.isArray(archRaw.consensus)
          ? archRaw.consensus
              .filter((c) => c && typeof c === "object" && asInt(c.lead) != null)
              .map((c) => ({
                lead: asInt(c.lead),
                high: decodeTrackMiss(c.high),
                low: decodeTrackMiss(c.low),
                rain: decodeTrackMiss(c.rain),
              }))
          : [],
        sources: Array.isArray(archRaw.sources)
          ? archRaw.sources
              .filter((s) => s && typeof s === "object" && typeof s.id === "string" && asInt(s.lead) != null)
              .map((s) => ({
                id: s.id,
                lead: asInt(s.lead),
                high: decodeTrackScored(s.high),
                low: decodeTrackScored(s.low),
                rain: decodeTrackScored(s.rain),
              }))
          : [],
      }
    : null;

  const liveRaw = raw.live && typeof raw.live === "object" ? raw.live : null;
  const live = liveRaw
    ? {
        basis: asStr(liveRaw.basis) ?? "live",
        since: parseLocalDate(liveRaw.since),
        window: decodeTrackWindow(liveRaw.window),
        minDays: asInt(liveRaw.min_days) ?? 20,
        days: Array.isArray(liveRaw.days)
          ? liveRaw.days
              .filter((d) => d && typeof d === "object" && asInt(d.lead) != null)
              .map((d) => ({ lead: asInt(d.lead), days: asInt(d.days) ?? 0 }))
          : [],
        consensus: Array.isArray(liveRaw.consensus)
          ? liveRaw.consensus
              .filter((c) => c && typeof c === "object" && asInt(c.lead) != null)
              .map((c) => ({
                lead: asInt(c.lead),
                high: decodeTrackMiss(c.high),
                low: decodeTrackMiss(c.low),
                rain: decodeTrackMiss(c.rain),
              }))
          : null,
        sources: Array.isArray(liveRaw.sources)
          ? liveRaw.sources
              .filter((s) => s && typeof s === "object" && typeof s.id === "string" && asInt(s.lead) != null)
              .map((s) => ({
                id: s.id,
                lead: asInt(s.lead),
                high: decodeTrackMiss(s.high),
                low: decodeTrackMiss(s.low),
                rain: decodeTrackMiss(s.rain),
              }))
          : [],
      }
    : null;

  return {
    leads,
    scoredOn: parseLocalDate(raw.scored_on),
    stationThrough: parseLocalDate(raw.station_through),
    archive,
    live,
  };
}

function decodeBacktestRef(raw) {
  if (!raw || typeof raw !== "object") return null;
  const p = asStr(raw.path);
  const sha256 = asStr(raw.sha256);
  if (!p || !sha256) return null;
  return { path: p, sha256, bytes: asInt(raw.bytes) };
}

export function decodeBacktest(raw) {
  if (!raw || typeof raw !== "object" || raw.basis !== "backtest") return null;
  const scoredFrom = parseLocalDate(raw.scored_from);
  const scoredTo = parseLocalDate(raw.scored_to);
  const baseline = asStr(raw.baseline);
  if (!scoredFrom || !scoredTo || !baseline) return null;

  const decodeTested = (t) => {
    if (!t || typeof t !== "object") return null;
    const sources = Array.isArray(t.sources)
      ? t.sources
          .filter((s) => s && typeof s === "object" && typeof s.id === "string")
          .map((s) => {
            const miss = asNum(s.miss);
            const consensus = asNum(s.consensus);
            return {
              id: s.id,
              miss,
              consensus,
              days: asInt(s.days),
              consensusCloser: miss != null && consensus != null && consensus < miss,
            };
          })
      : [];
    return {
      consensus: asNum(t.consensus),
      baseline: asNum(t.baseline),
      equalWeights: asNum(t.equal_weights),
      days: asInt(t.days),
      sources,
    };
  };

  const leads = Array.isArray(raw.leads)
    ? raw.leads
        .filter((l) => l && typeof l === "object" && asInt(l.lead) != null)
        .map((l) => ({
          lead: asInt(l.lead),
          high: decodeTested(l.high),
          low: decodeTested(l.low),
          rain: decodeTested(l.rain),
        }))
    : [];

  const stationRaw = raw.station && typeof raw.station === "object" ? raw.station : null;
  const methodRaw = raw.method && typeof raw.method === "object" ? raw.method : null;

  return {
    basis: "backtest",
    baseline,
    scoredFrom,
    scoredTo,
    warmupFrom: parseLocalDate(raw.warmup_from),
    station: stationRaw
      ? { network: asStr(stationRaw.network), id: asStr(stationRaw.id), name: asStr(stationRaw.name) }
      : null,
    method: methodRaw
      ? {
          pastDataOnly: methodRaw.past_data_only === true,
          history: asStr(methodRaw.history),
          habitDays: asInt(methodRaw.habit_days),
          weightDays: asInt(methodRaw.weight_days),
        }
      : null,
    leads,
  };
}

export function decodeMarine(raw, area) {
  if (!raw || typeof raw !== "object") {
    throw new ForecastDecodeError("unreadable", "Marine data is not an object");
  }
  const version = asInt(raw.version);
  if (version !== 1) {
    throw new ForecastDecodeError("unsupportedSchemaVersion", `Unsupported marine version: ${String(raw.version)}`);
  }
  const publishedSec = asNum(raw.published);
  if (publishedSec == null) {
    throw new ForecastDecodeError("unreadable", "Missing marine published timestamp");
  }
  const tidesRaw = raw.tides && typeof raw.tides === "object" ? raw.tides : null;
  if (
    !tidesRaw ||
    raw.area !== area.id ||
    tidesRaw.station !== area.station ||
    tidesRaw.mode !== "linkOnly" ||
    tidesRaw.datum !== "Chart Datum"
  ) {
    throw new ForecastDecodeError("unreadable", "Marine area or tide station validation failed");
  }

  const offRaw = raw.official && typeof raw.official === "object" ? raw.official : null;
  if (offRaw && offRaw.site !== area.site) {
    throw new ForecastDecodeError("unreadable", "Marine ECCC site mismatch");
  }
  // A warning list that cannot be read in full must not pass as "none in effect", so the file is refused.
  if (
    offRaw &&
    (!Array.isArray(offRaw.events) || offRaw.events.some((e) => asStr(e?.name) == null || asStr(e.location) == null || asStr(e.status) == null))
  ) {
    throw new ForecastDecodeError("unreadable", "Marine warnings could not be read");
  }
  const official = offRaw
    ? {
        site: offRaw.site,
        updated: new Date((asNum(offRaw.updated) ?? 0) * 1000),
        checked: new Date((asNum(offRaw.checked) ?? 0) * 1000),
        complete: offRaw.complete === true,
        products: Array.isArray(offRaw.products)
          ? offRaw.products
              .filter((p) => p && typeof p === "object")
              .map((p) => ({
                kind: asStr(p.kind) ?? "",
                location: asStr(p.location) ?? "",
                issued: new Date((asNum(p.issued) ?? 0) * 1000),
                lines: Array.isArray(p.lines) ? p.lines.filter((l) => typeof l === "string") : [],
              }))
          : [],
        events: offRaw.events.map((e) => ({ name: e.name, location: e.location, status: e.status })),
      }
    : null;

  const buoyRaw = raw.buoy && typeof raw.buoy === "object" ? raw.buoy : null;
  if (buoyRaw && buoyRaw.station !== area.buoy) {
    throw new ForecastDecodeError("unreadable", "Marine buoy station mismatch");
  }
  const buoy = buoyRaw
    ? {
        station: buoyRaw.station,
        observed: new Date((asNum(buoyRaw.observed) ?? 0) * 1000),
        water: asNum(buoyRaw.water),
        waves: asNum(buoyRaw.waves),
        windMS: asNum(buoyRaw.windMS),
        gustMS: asNum(buoyRaw.gustMS),
        direction: asNum(buoyRaw.direction),
      }
    : null;

  const modelRaw = raw.model && typeof raw.model === "object" ? raw.model : { grids: [], hours: [] };
  const grids = Array.isArray(modelRaw.grids)
    ? modelRaw.grids
        .filter((g) => g && typeof g === "object" && typeof g.id === "string")
        .map((g) => ({
          id: g.id,
          lat: asNum(g.lat) ?? 0,
          lon: asNum(g.lon) ?? 0,
          run: new Date((asNum(g.run) ?? 0) * 1000),
        }))
    : [];
  const hours = Array.isArray(modelRaw.hours)
    ? modelRaw.hours
        .filter((h) => h && typeof h === "object" && asNum(h.time) != null)
        .map((h) => ({
          time: new Date(h.time * 1000),
          wind: asNum(h.wind),
          gust: asNum(h.gust),
          direction: asNum(h.direction),
          rain: asNum(h.rain),
          visibility: asNum(h.visibility),
          models: Array.isArray(h.models) ? h.models.filter((m) => typeof m === "string") : [],
        }))
    : [];

  for (let i = 0; i < hours.length; i++) {
    const r = hours[i].rain;
    if (r != null && (r < 0 || r > 100_000)) {
      throw new ForecastDecodeError("unreadable", "Marine rain out of bounds");
    }
    if (i > 0 && hours[i].time <= hours[i - 1].time) {
      throw new ForecastDecodeError("unreadable", "Marine hours not strictly ascending");
    }
  }

  const wfRaw = modelRaw.wind_fix && typeof modelRaw.wind_fix === "object" ? modelRaw.wind_fix : null;
  const windFix = wfRaw
    ? { adjusted: wfRaw.adjusted === true, buoy: asStr(wfRaw.buoy), fitEnd: asStr(wfRaw.fit_end) }
    : null;

  const credits = Array.isArray(raw.credits)
    ? raw.credits
        .filter((c) => c && typeof c === "object" && typeof c.text === "string" && typeof c.url === "string")
        .map((c) => ({ text: c.text, url: c.url, licence: asStr(c.licence) }))
    : [];

  return {
    version,
    area: raw.area,
    published: new Date(publishedSec * 1000),
    official,
    buoy,
    model: { grids, hours, windFix },
    tides: { station: tidesRaw.station, mode: tidesRaw.mode, datum: tidesRaw.datum },
    credits,
  };
}

export function decodeForecast(raw) {
  if (!raw || typeof raw !== "object") {
    throw new ForecastDecodeError("unreadable", "Forecast data is not an object");
  }
  const version = asInt(raw.schema_version);
  if (version !== SUPPORTED_SCHEMA_VERSION) {
    throw new ForecastDecodeError(
      "unsupportedSchemaVersion",
      `Unsupported schema_version: ${String(raw.schema_version)}`
    );
  }
  if (!raw.place || typeof raw.place !== "object") {
    throw new ForecastDecodeError("unreadable", "Missing place object");
  }
  const issuedAt = parseDate(raw.issued_at);
  if (!issuedAt) {
    throw new ForecastDecodeError("unreadable", "Missing or invalid issued_at");
  }

  const tsRaw = raw.place.truth_station && typeof raw.place.truth_station === "object" ? raw.place.truth_station : null;
  const townRaw =
    tsRaw?.town_correction && typeof tsRaw.town_correction === "object" ? tsRaw.town_correction : null;
  const truthStation = tsRaw
    ? {
        network: asStr(tsRaw.network),
        id: asStr(tsRaw.id),
        name: asStr(tsRaw.name) ?? "",
        townCorrection: townRaw
          ? {
              network: asStr(townRaw.network),
              id: asStr(townRaw.id),
              name: asStr(townRaw.name) ?? "",
            }
          : null,
      }
    : null;

  const place = {
    id: asStr(raw.place.id) ?? "",
    name: asStr(raw.place.name) ?? "",
    lat: asNum(raw.place.lat) ?? 0,
    lon: asNum(raw.place.lon) ?? 0,
    elevationM: asNum(raw.place.elevation_m),
    timeZone: knownZone(asStr(raw.place.timezone)),
    truthStation,
    consensusOnly: raw.place.consensus_only === true || truthStation == null,
    isTownBlend: Boolean(truthStation?.townCorrection),
  };

  const defaultScored = !place.consensusOnly;
  const days = Array.isArray(raw.days)
    ? raw.days.map((d) => decodeDay(d, defaultScored)).filter(Boolean)
    : [];
  // Certainty only where a station checks the high, whatever the file says.
  for (const day of days) {
    if (place.consensusOnly || !day.highScored) day.certainty = day.certaintyTier = null;
  }

  const sources = Array.isArray(raw.sources)
    ? raw.sources
        .filter((s) => s && typeof s === "object" && typeof s.id === "string")
        .map((s) => ({ id: s.id, label: asStr(s.label) ?? s.id }))
    : [];

  const credits = Array.isArray(raw.credits)
    ? raw.credits
        .filter((c) => c && typeof c === "object" && typeof c.text === "string")
        .map((c) => ({
          text: c.text,
          licence: asStr(c.licence),
          url: asStr(c.url),
          licenceURL: asStr(c.licence_url),
        }))
    : [];

  const hourly = decodeSeries(raw.hourly);
  const blocks = decodeSeries(raw.blocks);
  const hourlyStrip = [...hourly, ...blocks];

  const modelIDs = [];
  const seen = new Set();
  for (const s of sources) {
    if (s.id !== "normal" && !seen.has(s.id)) {
      seen.add(s.id);
      modelIDs.push(s.id);
    }
  }

  const normalsRaw = raw.normals && typeof raw.normals === "object" ? raw.normals : null;
  const normals = normalsRaw
    ? {
        stationName: asStr(normalsRaw.station?.name),
        years: Array.isArray(normalsRaw.years) ? normalsRaw.years : null,
      }
    : null;

  return {
    schemaVersion: version,
    place,
    issuedAt,
    issueDate: parseLocalDate(raw.issue_date),
    newestRunAt: parseDate(raw.newest_run_at),
    freshDataAt: parseDate(raw.fresh_data_at),
    stale: raw.stale === true,
    staleAfterHours: asNum(raw.stale_after_hours) ?? 6,
    weightsAsOf: parseLocalDate(raw.weights_as_of),
    sources,
    modelIDs,
    days,
    credits,
    now: decodeNow(raw.now),
    today: decodeToday(raw.today),
    hourlyStrip,
    alerts: decodeAlerts(raw.alerts),
    fog: decodeFog(raw.fog),
    normals,
    trackRecord: decodeTrackRecord(raw.track_record),
    backtestFile: decodeBacktestRef(raw.backtest_file),
    isPointForecast: place.id === "point" || place.id.startsWith("point-"),
  };
}

export function localTodayFor(forecast, now) {
  if (!forecast.today) return null;
  if (!forecast.today.date) return forecast.today;
  const current = localDateOf(now, forecast.place.timeZone);
  return current && forecast.today.date.raw === current.raw ? forecast.today : null;
}

/** Tomorrow on, at the place. Day 0 is a display row for the issue date only: a file written late in the evening
 *  starts a day after tomorrow (days change at 06 UTC). Mirrors PlaceForecast.upcomingDays. */
export function upcomingDaysFor(forecast, now) {
  const today = localDateOf(now, forecast.place.timeZone);
  if (!today) return [];
  const tomorrow = localDateAddDays(today, 1);
  const days = forecast.days.filter((d) => d.date.raw >= tomorrow.raw);
  if (forecast.issueDate?.raw === tomorrow.raw && !days.some((d) => d.date.raw === tomorrow.raw)) {
    const block = forecast.today?.date?.raw === tomorrow.raw ? forecast.today : null;
    // The rest-of-day chance covers only the hours left, so the row shows no chance.
    days.unshift({
      day: 0,
      date: tomorrow,
      high: block?.high ?? null,
      low: block?.low ?? null,
      precipMM: block?.precipMM ?? null,
      precipChance: null,
      certainty: null,
      certaintyTier: null,
      weights: [],
      highScored: false,
      condition: block?.condition ?? null,
      snowShare: null,
      snowCM: null,
      hasSunnyBreaks: false,
      normal: null,
      bySource: [],
      highBySource: null,
    });
  }
  return days.slice(0, 14);
}

export function decodePlacesCatalogue(raw) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.places) || !raw.places.length) {
    throw new ForecastDecodeError("unreadable", "Invalid places.json catalogue");
  }
  return raw.places
    .filter((p) => p && typeof p === "object" && typeof p.id === "string" && typeof p.name === "string")
    .map((p) => ({
      id: p.id,
      name: p.name,
      lat: asNum(p.lat) ?? 0,
      lon: asNum(p.lon) ?? 0,
      timeZone: knownZone(asStr(p.timezone)),
      stationChecked: p.station_checked === true,
    }));
}
