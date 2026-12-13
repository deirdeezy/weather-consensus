"""Pre-registered "now" Fog test at Terrace A (docs/ALGORITHM.md, 13 Dec 2026).

Only --fetch uses the network. No Open-Meteo calls.
ECCC OGC API reference (checked live 13 Dec 2026):
https://api.weather.gc.ca/collections/climate-hourly/items
https://api.weather.gc.ca/collections/climate-hourly/queryables?f=json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re

import pandas as pd

import now_snow as ns
import snow_phase as sp
from snow_phase import sd
from wxc import eccc

CACHE = sd.CACHE.parent / "now_fog"
OUT = sd.OUT.parent / "now_fog"
OUT_FOG2 = sd.OUT.parent / "now_fog2"
OUT_FOGWET = sd.OUT.parent / "now_fog_wet"
STATION = "Terrace A"
CLIMATE_ID = sd.TERRACE_A

YEARS = {
    "2024-25": (dt.date(2024, 12, 1), dt.date(2025, 11, 30)),
    "2025-26": (dt.date(2025, 12, 1), dt.date(2026, 11, 30)),
}
YEAR_LABELS = {
    "2024-25": "Dec 2024 to Nov 2025",
    "2025-26": "Dec 2025 to Nov 2026",
}

FOG2_YEARS = {
    "2022-23": (dt.date(2022, 12, 1), dt.date(2023, 11, 30)),
    "2023-24": (dt.date(2023, 12, 1), dt.date(2024, 11, 30)),
}
FOG2_YEAR_LABELS = {
    "2022-23": "Dec 2022 to Nov 2023",
    "2023-24": "Dec 2023 to Nov 2024",
}

FOGWET_YEARS = {
    **FOG2_YEARS,
    **YEARS,
}
FOGWET_YEAR_LABELS = {
    **FOG2_YEAR_LABELS,
    **YEAR_LABELS,
}

PROPERTIES = (
    "UTC_DATE",
    "LOCAL_DATE",
    "LOCAL_HOUR",
    "TEMP",
    "DEW_POINT_TEMP",
    "RELATIVE_HUMIDITY",
    "WIND_SPEED",
    "VISIBILITY",
    "WEATHER_ENG_DESC",
)
DETECTOR_COLS = ("RELATIVE_HUMIDITY", "TEMP", "DEW_POINT_TEMP", "WIND_SPEED")
NUMERIC_COLS = ("LOCAL_HOUR", "TEMP", "DEW_POINT_TEMP", "RELATIVE_HUMIDITY", "WIND_SPEED", "VISIBILITY")

RH_MIN = 97.0
SPREAD_MAX_C = 1.0
WIND_MAX_KMH = 5.0
FOG2_WIND_MAX_KMH = 10.0

TESTS = {
    "fog1": {
        "years": YEARS,
        "year_labels": YEAR_LABELS,
        "wind_max_kmh": WIND_MAX_KMH,
        "detector_name": "D",
        "date_range_label": "1 Dec 2024 to 30 Nov 2026",
        "title": '# "Now" Fog test at Terrace A',
        "already_seen_years": None,
        "already_seen_labels": None,
    },
    "fog2": {
        "years": FOG2_YEARS,
        "year_labels": FOG2_YEAR_LABELS,
        "wind_max_kmh": FOG2_WIND_MAX_KMH,
        "detector_name": "D2",
        "date_range_label": "1 Dec 2022 to 30 Nov 2024",
        "title": '# "Now" Fog test at Terrace A (second attempt, unseen years)',
        "already_seen_years": YEARS,
        "already_seen_labels": YEAR_LABELS,
    },
    "fogwet": {
        "years": FOGWET_YEARS,
        "year_labels": FOGWET_YEAR_LABELS,
        "wind_max_kmh": FOG2_WIND_MAX_KMH,
        "detector_name": "D2",
        "date_range_label": "1 Dec 2022 to 30 Nov 2026",
        "title": '# "Possible fog" while precipitation falls at Terrace A',
        "already_seen_years": None,
        "already_seen_labels": None,
    },
}

PASS_HIT = 0.50
PASS_FALSE_ALARM = 0.10
PASS_RIGHT = 0.50

FOGWET_PASS_RIGHT_POOLED = 0.70
FOGWET_PASS_RIGHT_YEAR = 0.60
FOGWET_PASS_FALSE_ALARM = 0.25
FOGWET_PASS_HIT = 0.30
FOGWET_PASS_LIFT = 0.10

GRID_RH = (93, 95, 97, 99)
GRID_WIND = (5, 10, None)
SEASONS = ("DJF", "MAM", "JJA", "SON")
MONTH_TO_SEASON = {
    12: "DJF", 1: "DJF", 2: "DJF",
    3: "MAM", 4: "MAM", 5: "MAM",
    6: "JJA", 7: "JJA", 8: "JJA",
    9: "SON", 10: "SON", 11: "SON",
}
DAY_HOUR_START = 7
DAY_HOUR_END = 18
VIS_CUTOFF_KM = 1.0

PRECIP_RE = re.compile(r"\b(rain|drizzle|snow|flurries|ice pellets|hail|thunderstorms?)\b")
FREEZING_RE = re.compile(r"\bfreezing\b")
FREEZING_FOG_RE = re.compile(r"\bfreezing\s+fog\b")
FOG_RE = re.compile(r"\bfog\b")
RAIN_RE = re.compile(r"\brain\b")
DRIZZLE_RE = re.compile(r"\bdrizzle\b")
SNOW_RE = re.compile(r"\b(?:snow|flurries)\b")


def climate(cid: str, start: dt.date, end: dt.date) -> list[dict]:
    """Fetch ECCC climate-hourly rows trimmed to the UTC date range [start, end]."""
    span = f"{start - sp.DAY}T00:00:00Z/{end + sp.DAY}T23:59:59Z"
    rows = ns.pages(
        "climate-hourly",
        CLIMATE_IDENTIFIER=cid,
        datetime=span,
        sortby="LOCAL_DATE",
        properties=",".join(PROPERTIES),
    )
    out = [p for p in rows if start <= dt.date.fromisoformat(p["UTC_DATE"][:10]) <= end]
    if out:
        missing = set(PROPERTIES) - set(out[0])
        if missing:
            raise ValueError(f"Missing expected ECCC properties: {sorted(missing)}")
    return out


def fetch(test: str = "fog1") -> None:
    """Download and cache Terrace A ECCC climate-hourly data for the selected test."""
    cfg = TESTS[test]
    years = cfg["years"]
    labels = cfg["year_labels"]
    for year, (start, end) in years.items():
        path = CACHE / f"{CLIMATE_ID}_{year}.json"
        rows = sd.cached(path, lambda s=start, e=end: climate(CLIMATE_ID, s, e))
        print(f"{STATION} ({CLIMATE_ID}) {labels[year]}: {len(rows)} rows -> {path.name}", flush=True)
    print(f"ECCC requests: {sd.eccc_requests[0]}", flush=True)


def classify_description(term) -> str | None:
    """Classify ECCC WEATHER_ENG_DESC into 'precip', 'fog', 'clear', or None (NA/missing)."""
    if pd.isna(term) or not isinstance(term, str):
        return None
    cleaned = term.strip()
    if cleaned.upper() in ("", "NA"):
        return None
    tokens = [part.strip().lower() for part in cleaned.split(",") if part.strip()]
    if not tokens:
        return None
    for tok in tokens:
        if PRECIP_RE.search(tok):
            return "precip"
        if FREEZING_RE.search(tok) and not FREEZING_FOG_RE.search(tok):
            return "precip"
    if any(FOG_RE.search(tok) for tok in tokens):
        return "fog"
    return "clear"


def names_fog(term) -> bool:
    """Return True if a non-missing WEATHER_ENG_DESC mentions fog (with or without precipitation)."""
    if pd.isna(term) or not isinstance(term, str):
        return False
    cleaned = term.strip()
    if cleaned.upper() in ("", "NA"):
        return False
    return bool(FOG_RE.search(cleaned.lower()))


def classify_wet(term) -> str | None:
    """Classify precipitation hours into 'wet_fog', 'wet_clear', or None (non-precip / NA / missing)."""
    if classify_description(term) != "precip":
        return None
    return "wet_fog" if names_fog(term) else "wet_clear"


def station_frame(path, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Load cached ECCC hourly rows and align onto the complete UTC hourly index."""
    raw = json.loads(path.read_text())
    frame = pd.DataFrame(raw, columns=list(PROPERTIES))
    if not frame.empty:
        frame.index = pd.to_datetime(frame.pop("UTC_DATE"), utc=True)
        frame = frame[~frame.index.duplicated(keep="first")]
    else:
        frame = frame.drop(columns=["UTC_DATE"])
        frame.index = pd.DatetimeIndex([], tz="UTC")
    hours = pd.date_range(start, end + sp.DAY, freq="h", inclusive="left", tz="UTC")
    frame = frame.reindex(hours)
    for col in NUMERIC_COLS:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["truth"] = frame["WEATHER_ENG_DESC"].map(classify_description)
    frame["names_fog"] = frame["WEATHER_ENG_DESC"].map(names_fog).fillna(False).astype(bool)
    return frame


def fires(rows: pd.DataFrame, rh: float = RH_MIN, spread: float = SPREAD_MAX_C,
          wind: float | None = WIND_MAX_KMH) -> pd.Series:
    """Evaluate detector condition; hours missing any detector input are left out (False)."""
    has_inputs = rows[list(DETECTOR_COLS)].notna().all(axis=1)
    diff = (rows["TEMP"] - rows["DEW_POINT_TEMP"]).round(6)
    ok = rows["RELATIVE_HUMIDITY"].ge(rh) & diff.le(spread)
    if wind is not None:
        ok = ok & rows["WIND_SPEED"].le(wind)
    return (ok & has_inputs).fillna(False).astype(bool)


def detector(rows: pd.DataFrame, wind: float | None = WIND_MAX_KMH) -> pd.DataFrame:
    """Attach spread, completeness flag, and primary detector result."""
    out = rows.copy()
    out["spread_c"] = (out["TEMP"] - out["DEW_POINT_TEMP"]).round(6)
    out["has_inputs"] = out[list(DETECTOR_COLS)].notna().all(axis=1)
    out["fires"] = fires(out, wind=wind)
    out["scored"] = out["truth"].isin(["fog", "clear"]) & out["has_inputs"]
    return out


def metrics(rows: pd.DataFrame, fire: pd.Series | None = None) -> dict:
    """Compute Hit, False alarm, and Right when shown on scored non-precip hours."""
    has_inputs = rows["has_inputs"] if "has_inputs" in rows else pd.Series(True, index=rows.index)
    mask = rows["truth"].isin(["fog", "clear"]) & has_inputs
    sub = rows.loc[mask]
    f = (rows["fires"] if fire is None else fire).loc[mask].astype(bool)
    fog = sub["truth"] == "fog"
    clear = sub["truth"] == "clear"
    tp = int((f & fog).sum())
    fn = int((~f & fog).sum())
    fp = int((f & clear).sum())
    tn = int((~f & clear).sum())
    fog_n = tp + fn
    clear_n = fp + tn
    shown_n = tp + fp
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "fog_n": fog_n,
        "clear_n": clear_n,
        "shown_n": shown_n,
        "hit": tp / fog_n if fog_n else None,
        "false_alarm": fp / clear_n if clear_n else None,
        "right_when_shown": tp / shown_n if shown_n else None,
    }


def verdict(rows: pd.DataFrame, years: dict | None = None) -> dict:
    """Evaluate pre-registered pass rule parts (a) to (d)."""
    use_years = YEARS if years is None else years
    pooled = metrics(rows)
    by_year = {y: metrics(rows[rows["year"] == y]) for y in use_years}
    part_a = pooled["hit"] is not None and pooled["hit"] >= PASS_HIT
    part_b = pooled["false_alarm"] is not None and pooled["false_alarm"] <= PASS_FALSE_ALARM
    part_c = pooled["right_when_shown"] is not None and pooled["right_when_shown"] >= PASS_RIGHT
    part_d = all(
        m["hit"] is not None and m["hit"] >= PASS_HIT
        and m["right_when_shown"] is not None and m["right_when_shown"] >= PASS_RIGHT
        for m in by_year.values()
    )
    return {
        "pass": part_a and part_b and part_c and part_d,
        "parts": {"a": part_a, "b": part_b, "c": part_c, "d": part_d},
        "pooled": pooled,
        "by_year": by_year,
    }


def wet_metrics(rows: pd.DataFrame, fire: pd.Series | None = None) -> dict:
    """Compute Hit, False alarm, Right when shown, Base rate, and Lift on scored precipitation hours."""
    has_inputs = rows["has_inputs"] if "has_inputs" in rows else pd.Series(True, index=rows.index)
    wet_truth = rows["wet_truth"] if "wet_truth" in rows else rows["WEATHER_ENG_DESC"].map(classify_wet)
    mask = wet_truth.isin(["wet_fog", "wet_clear"]) & has_inputs
    sub_truth = wet_truth.loc[mask]
    f = (rows["fires"] if fire is None else fire).loc[mask].astype(bool)
    fog = sub_truth == "wet_fog"
    clear = sub_truth == "wet_clear"
    tp = int((f & fog).sum())
    fn = int((~f & fog).sum())
    fp = int((f & clear).sum())
    tn = int((~f & clear).sum())
    fog_n = tp + fn
    clear_n = fp + tn
    scored_n = fog_n + clear_n
    shown_n = tp + fp
    right_when_shown = tp / shown_n if shown_n else None
    base_rate = fog_n / scored_n if scored_n else None
    lift = (right_when_shown - base_rate) if (right_when_shown is not None and base_rate is not None) else None
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "fog_n": fog_n,
        "clear_n": clear_n,
        "scored_n": scored_n,
        "shown_n": shown_n,
        "hit": tp / fog_n if fog_n else None,
        "false_alarm": fp / clear_n if clear_n else None,
        "right_when_shown": right_when_shown,
        "base_rate": base_rate,
        "lift": lift,
    }


def wet_verdict(rows: pd.DataFrame, years: dict | None = None) -> dict:
    """Evaluate pre-registered pass rule parts (a) to (d) for fog while precipitation falls."""
    use_years = FOGWET_YEARS if years is None else years
    pooled = wet_metrics(rows)
    by_year = {y: wet_metrics(rows[rows["year"] == y]) for y in use_years}
    part_a_pooled = (
        pooled["right_when_shown"] is not None
        and round(pooled["right_when_shown"], 12) >= FOGWET_PASS_RIGHT_POOLED
    )
    part_a_years = all(
        m["right_when_shown"] is not None
        and round(m["right_when_shown"], 12) >= FOGWET_PASS_RIGHT_YEAR
        for m in by_year.values()
    )
    part_a = part_a_pooled and part_a_years
    part_b = (
        pooled["false_alarm"] is not None
        and round(pooled["false_alarm"], 12) <= FOGWET_PASS_FALSE_ALARM
    )
    part_c = (
        pooled["hit"] is not None
        and round(pooled["hit"], 12) >= FOGWET_PASS_HIT
    )
    part_d_pooled = (
        pooled["lift"] is not None
        and round(pooled["lift"], 12) >= FOGWET_PASS_LIFT
    )
    part_d_years = all(
        m["lift"] is not None
        and round(m["lift"], 12) >= FOGWET_PASS_LIFT
        for m in by_year.values()
    )
    part_d = part_d_pooled and part_d_years
    return {
        "pass": part_a and part_b and part_c and part_d,
        "parts": {"a": part_a, "b": part_b, "c": part_c, "d": part_d},
        "pooled": pooled,
        "by_year": by_year,
    }


def fmt_pp(diff: float | None) -> str:
    return f"{diff * 100:+.2f} pp" if diff is not None else "n/a"


def fmt_wet_metric_row(m: dict) -> str:
    return " | ".join((
        fmt_rate(m["fog_n"], m["scored_n"]),
        fmt_rate(m["tp"], m["fog_n"]),
        fmt_rate(m["fp"], m["clear_n"]),
        fmt_rate(m["tp"], m["shown_n"]),
        fmt_pp(m["lift"]),
    ))


def fmt_rate(num: int, den: int) -> str:
    return f"{num}/{den} ({num / den:.2%})" if den else "n/a (0/0)"


def fmt_metric_row(m: dict) -> str:
    return " | ".join((
        fmt_rate(m["tp"], m["fog_n"]),
        fmt_rate(m["fp"], m["clear_n"]),
        fmt_rate(m["tp"], m["shown_n"]),
    ))


def wind_value_label(wind: float) -> str:
    int_w = int(wind)
    mph = {5: 3, 10: 6}[int_w]
    return f"{int_w} km/h ({mph} mph)"


def wind_label(wind: int | None) -> str:
    if wind is None:
        return "No limit"
    return f"<= {wind_value_label(wind)}"


def periods(rows: pd.DataFrame, years: dict | None = None, year_labels: dict | None = None):
    use_years = YEARS if years is None else years
    use_labels = YEAR_LABELS if year_labels is None else year_labels
    yield "Pooled (2 years)", rows
    for y in use_years:
        yield use_labels[y], rows[rows["year"] == y]


def build_report(rows: pd.DataFrame, res: dict, test: str = "fog1",
                 seen_rows: pd.DataFrame | None = None) -> str:
    cfg = TESTS[test]
    years = cfg["years"]
    year_labels = cfg["year_labels"]
    wind_max = cfg["wind_max_kmh"]
    det = cfg["detector_name"]
    overall = "PASS" if res["pass"] else "FAIL"
    p = res["pooled"]
    y1, y2 = list(years)
    m1, m2 = res["by_year"][y1], res["by_year"][y2]

    lines = [
        cfg["title"],
        "",
        f"**{overall}**",
        "",
        (f"Pre-registered test of station-only Fog detection at {STATION} (ECCC {CLIMATE_ID}), "
         f"{cfg['date_range_label']} (two full years, UTC hours). "
         f"Detector {det} fires when relative humidity is 97% or more, air temperature minus dew point is "
         f"1.0 deg C (1.8 deg F) or less, and wind speed is {wind_value_label(wind_max)} or less."),
        "",
        "## Pass rule check",
        "",
        "| Part | Rule | Result | Status |",
        "|---|---|---|---|",
        f"| (a) | Pooled hit at least 50% | {fmt_rate(p['tp'], p['fog_n'])} | {'PASS' if res['parts']['a'] else 'FAIL'} |",
        f"| (b) | Pooled false alarm at most 10% | {fmt_rate(p['fp'], p['clear_n'])} | {'PASS' if res['parts']['b'] else 'FAIL'} |",
        f"| (c) | Pooled right when shown at least 50% | {fmt_rate(p['tp'], p['shown_n'])} | {'PASS' if res['parts']['c'] else 'FAIL'} |",
        (f"| (d) | (a) and (c) hold in each year on its own | "
         f"{year_labels[y1]}: hit {fmt_rate(m1['tp'], m1['fog_n'])}, right {fmt_rate(m1['tp'], m1['shown_n'])}; "
         f"{year_labels[y2]}: hit {fmt_rate(m2['tp'], m2['fog_n'])}, right {fmt_rate(m2['tp'], m2['shown_n'])} "
         f"| {'PASS' if res['parts']['d'] else 'FAIL'} |"),
        "",
        "## Primary measures (pooled and per year)",
        "",
        "| Period | Hit (fog caught) | False alarm (clear air called fog) | Right when shown |",
        "|---|---:|---:|---:|",
        f"| Pooled (2 years) | {fmt_metric_row(p)} |",
        f"| {year_labels[y1]} | {fmt_metric_row(m1)} |",
        f"| {year_labels[y2]} | {fmt_metric_row(m2)} |",
        "",
        "## Hour counts and exclusions",
        "",
        (f"| Period | Total hours | Fog (scored) | Clear air (scored) | Left out: precipitation | "
         f"Left out: NA or missing desc | Left out: missing {det} input (non-precip) | Any {det} input missing (all hours) |"),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, sub in periods(rows, years=years, year_labels=year_labels):
        t = sub["truth"]
        hi = sub["has_inputs"]
        fog_s = int((t.eq("fog") & hi).sum())
        clr_s = int((t.eq("clear") & hi).sum())
        pcp_n = int(t.eq("precip").sum())
        na_n = int(t.isna().sum())
        miss_d_nonpcp = int((t.isin(["fog", "clear"]) & ~hi).sum())
        miss_d_all = int((~hi).sum())
        lines.append(
            f"| {label} | {len(sub)} | {fog_s} | {clr_s} | {pcp_n} | {na_n} | {miss_d_nonpcp} | {miss_d_all} |"
        )

    lines += [
        "",
        "Missing detector input breakdown across all hours (pooled): "
        + ", ".join(f"{col}: {int(rows[col].isna().sum())}" for col in DETECTOR_COLS)
        + ".",
        "",
        "## Humidity and wind grid (report only)",
        "",
        ("Temperature minus dew point at most 1.0 deg C (1.8 deg F) is kept in every row. "
         f"The primary rule is RH >= 97% and wind {wind_label(int(wind_max))}. "
         "This grid is for understanding only and cannot be used to pick a rule after the fact."),
        "",
        "| RH cutoff | Wind cutoff | Hit | False alarm | Right when shown |",
        "|---:|---|---:|---:|---:|",
    ]
    for rh in GRID_RH:
        for wind in GRID_WIND:
            m = metrics(rows, fires(rows, rh=rh, spread=SPREAD_MAX_C, wind=wind))
            marker = " (primary)" if (rh == 97 and wind == int(wind_max)) else ""
            lines.append(f"| >= {rh}% | {wind_label(wind)}{marker} | {fmt_metric_row(m)} |")

    lines += [
        "",
        f"## By season (report only, detector {det})",
        "",
        "Seasons follow UTC month: DJF (Dec to Feb), MAM (Mar to May), JJA (Jun to Aug), SON (Sep to Nov).",
        "",
        "| Season | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for season in SEASONS:
        sub = rows[rows["season"] == season]
        m = metrics(sub)
        lines.append(f"| {season} | {m['fog_n']} | {m['clear_n']} | {fmt_metric_row(m)} |")

    lines += [
        "",
        f"## Day or night (report only, detector {det})",
        "",
        ("Day is defined as local hour 7 to 18 inclusive (07:00 to 18:00 local time); "
         "night is local hour 0 to 6 and 19 to 23."),
        "",
        "| Time of day | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for tod in ("Day (local hour 7 to 18)", "Night (local hour 0 to 6, 19 to 23)"):
        sub = rows[rows["day_night"] == tod]
        m = metrics(sub)
        lines.append(f"| {tod} | {m['fog_n']} | {m['clear_n']} | {fmt_metric_row(m)} |")
    missing_lh = int((rows["scored"] & rows["LOCAL_HOUR"].isna()).sum())
    if missing_lh:
        lines.append(f"\nScored hours missing LOCAL_HOUR: {missing_lh}.")

    lines += [
        "",
        f"## Fog hours by visibility (report only, detector {det})",
        "",
        "Scored fog hours split by station visibility under 1 km (0.6 mi) versus 1 km (0.6 mi) or more.",
        "",
        f"| Visibility | Fog (scored) | Hit (detector {det} fires) |",
        "|---|---:|---:|",
    ]
    scored_fog = rows[rows["scored"] & rows["truth"].eq("fog")]
    vis_low = scored_fog[scored_fog["VISIBILITY"].lt(VIS_CUTOFF_KM)]
    vis_high = scored_fog[scored_fog["VISIBILITY"].ge(VIS_CUTOFF_KM)]
    vis_na = scored_fog[scored_fog["VISIBILITY"].isna()]
    lines.append(f"| Under 1 km (0.6 mi) | {len(vis_low)} | {fmt_rate(int(vis_low['fires'].sum()), len(vis_low))} |")
    lines.append(f"| 1 km (0.6 mi) or more | {len(vis_high)} | {fmt_rate(int(vis_high['fires'].sum()), len(vis_high))} |")
    if len(vis_na):
        lines.append(f"| Missing visibility | {len(vis_na)} | {fmt_rate(int(vis_na['fires'].sum()), len(vis_na))} |")

    lines += [
        "",
        "## Fog with precipitation (report only)",
        "",
        "Share of all hours whose weather description names fog that also name precipitation.",
        "",
        "| Period | Fog with precipitation | Fog without precipitation | All fog-naming hours | Share with precipitation |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, sub in periods(rows, years=years, year_labels=year_labels):
        all_fog = sub[sub["names_fog"]]
        with_pcp = int(all_fog["truth"].eq("precip").sum())
        without_pcp = int(all_fog["truth"].eq("fog").sum())
        lines.append(
            f"| {label} | {with_pcp} | {without_pcp} | {len(all_fog)} | {fmt_rate(with_pcp, len(all_fog))} |"
        )

    if cfg["already_seen_years"] is not None:
        seen_years = cfg["already_seen_years"]
        seen_labels = cfg["already_seen_labels"]
        lines += [
            "",
            f"## Already-seen years: Dec 2024 to Nov 2026 (report only, detector {det})",
            "",
            (f"Detector {det} with wind speed {wind_value_label(wind_max)} or less, scored on Dec 2024 to Nov 2026 "
             "for reference only. These years were already seen in the first Fog test (where the grid suggested "
             "the looser wind limit) and cannot decide anything."),
            "",
        ]
        if seen_rows is not None:
            lines += [
                "| Period | Fog (scored) | Clear air (scored) | Hit (fog caught) | False alarm (clear air called fog) | Right when shown |",
                "|---|---:|---:|---:|---:|---:|",
            ]
            for label, sub in periods(seen_rows, years=seen_years, year_labels=seen_labels):
                m = metrics(sub)
                seen_label = "Pooled (2 years, already seen)" if label == "Pooled (2 years)" else f"{label} (already seen)"
                lines.append(f"| {seen_label} | {m['fog_n']} | {m['clear_n']} | {fmt_metric_row(m)} |")
        else:
            lines.append("Cached files for Dec 2024 to Nov 2026 were not found; run `--fetch --test fog1` to include them.")

    lines += [
        "",
        "## Notes",
        "",
        ("- Data source: ECCC climate-hourly (`https://api.weather.gc.ca/collections/climate-hourly/items`), "
         f"{STATION} ({CLIMATE_ID}), {cfg['date_range_label']} in UTC ({len(rows):,} hours)."),
        ("- Weather classification: precipitation words (Rain, Drizzle, Snow, Flurries, Snow Grains, "
         "Ice Pellets, Hail, Thunderstorm, or Freezing precipitation) take priority and are left out "
         "because \"now\" already shows precipitation then. Freezing Fog, Ice Fog, Fog Patches, and Fog "
         "without precipitation count as Fog hours. Other described hours count as Clear-air hours. "
         "NA or missing descriptions are left out and counted."),
        (f"- Detector {det} requires all four values (`RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`) "
         f"from the same station hour: RH >= 97%, TEMP minus DEW_POINT_TEMP <= 1.0 deg C (1.8 deg F), "
         f"WIND_SPEED {wind_label(int(wind_max))}. Any hour missing one or more inputs is left out and counted. "
         "The same complete-input set is used across the report-only grid so cells share one denominator."),
        ("- Known limit: Kitimat has no hourly weather descriptions or visibility, so Terrace A stands in. "
         "The live rule would read Kitimat Forest Ave."),
        "",
        eccc.CREDIT,
    ]
    return "\n".join(lines) + "\n"


def build_wet_report(rows: pd.DataFrame, res: dict) -> str:
    cfg = TESTS["fogwet"]
    years = cfg["years"]
    year_labels = cfg["year_labels"]
    wind_max = cfg["wind_max_kmh"]
    det = cfg["detector_name"]
    overall = "PASS" if res["pass"] else "FAIL"
    p = res["pooled"]
    by_year = res["by_year"]

    part_a_detail = (
        f"Pooled {fmt_rate(p['tp'], p['shown_n'])}; "
        + "; ".join(f"{year_labels[y]}: {fmt_rate(by_year[y]['tp'], by_year[y]['shown_n'])}" for y in years)
    )
    part_d_detail = (
        f"Pooled {fmt_pp(p['lift'])} (right {fmt_rate(p['tp'], p['shown_n'])} vs base {fmt_rate(p['fog_n'], p['scored_n'])}); "
        + "; ".join(
            f"{year_labels[y]}: {fmt_pp(by_year[y]['lift'])} "
            f"(right {fmt_rate(by_year[y]['tp'], by_year[y]['shown_n'])} vs base {fmt_rate(by_year[y]['fog_n'], by_year[y]['scored_n'])})"
            for y in years
        )
    )

    lines = [
        cfg["title"],
        "",
        f"**{overall}**",
        "",
        (f"Pre-registered test of station-only \"Possible fog\" detection during precipitation at {STATION} "
         f"(ECCC {CLIMATE_ID}), {cfg['date_range_label']} (four full years, UTC hours). "
         f"Detector {det} fires when relative humidity is 97% or more, air temperature minus dew point is "
         f"1.0 deg C (1.8 deg F) or less, and wind speed is {wind_value_label(wind_max)} or less. "
         "Only precipitation hours are scored."),
        "",
        "## Pass rule check",
        "",
        "| Part | Rule | Result | Status |",
        "|---|---|---|---|",
        f"| (a) | Right when shown >= 70% pooled and >= 60% in each year | {part_a_detail} | {'PASS' if res['parts']['a'] else 'FAIL'} |",
        f"| (b) | Pooled false alarm <= 25% | {fmt_rate(p['fp'], p['clear_n'])} | {'PASS' if res['parts']['b'] else 'FAIL'} |",
        f"| (c) | Pooled hit >= 30% | {fmt_rate(p['tp'], p['fog_n'])} | {'PASS' if res['parts']['c'] else 'FAIL'} |",
        f"| (d) | Right when shown >= base rate + 10 pp pooled and in each year | {part_d_detail} | {'PASS' if res['parts']['d'] else 'FAIL'} |",
        "",
        "## Primary measures (pooled and per year)",
        "",
        "| Period | Base rate (wet fog share) | Hit (wet fog caught) | False alarm (wet clear called fog) | Right when shown | Above base rate |",
        "|---|---:|---:|---:|---:|---:|",
        f"| Pooled (4 years) | {fmt_wet_metric_row(p)} |",
    ]
    for y in years:
        lines.append(f"| {year_labels[y]} | {fmt_wet_metric_row(by_year[y])} |")

    lines += [
        "",
        "## Hour counts and exclusions",
        "",
        (f"| Period | Total hours | Wet fog (scored) | Wet clear (scored) | Left out: non-precipitation | "
         f"Left out: NA or missing desc | Left out: missing {det} input (precip) | Any {det} input missing (all hours) |"),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    wet_periods = [("Pooled (4 years)", rows)] + [(year_labels[y], rows[rows["year"] == y]) for y in years]
    for label, sub in wet_periods:
        wt = sub["wet_truth"]
        t = sub["truth"]
        hi = sub["has_inputs"]
        wf_s = int((wt.eq("wet_fog") & hi).sum())
        wc_s = int((wt.eq("wet_clear") & hi).sum())
        non_pcp = int(t.isin(["fog", "clear"]).sum())
        na_n = int(t.isna().sum())
        miss_d_pcp = int((t.eq("precip") & ~hi).sum())
        miss_d_all = int((~hi).sum())
        lines.append(
            f"| {label} | {len(sub)} | {wf_s} | {wc_s} | {non_pcp} | {na_n} | {miss_d_pcp} | {miss_d_all} |"
        )

    lines += [
        "",
        "Missing detector input breakdown across all hours (pooled): "
        + ", ".join(f"{col}: {int(rows[col].isna().sum())}" for col in DETECTOR_COLS)
        + ".",
        "",
        "## Base rate by year (report only, cannot pick a rule)",
        "",
        "Share of scored precipitation hours whose weather description also names fog.",
        "",
        "| Period | Wet fog (scored) | Wet clear (scored) | Scored precipitation hours | Base rate |",
        "|---|---:|---:|---:|---:|",
        f"| Pooled (4 years) | {p['fog_n']} | {p['clear_n']} | {p['scored_n']} | {fmt_rate(p['fog_n'], p['scored_n'])} |",
    ]
    for y in years:
        m = by_year[y]
        lines.append(
            f"| {year_labels[y]} | {m['fog_n']} | {m['clear_n']} | {m['scored_n']} | {fmt_rate(m['fog_n'], m['scored_n'])} |"
        )

    lines += [
        "",
        f"## Split by precipitation type (report only, cannot pick a rule, detector {det})",
        "",
        ("Scored precipitation hours grouped by weather description words: Rain (`rain`), Drizzle (`drizzle`), "
         "and Snow (`snow` or `flurries`). Hours naming more than one type (for example `Rain,Snow`) appear in "
         "each matching row; hours naming only ice pellets or thunderstorms are outside these three rows. "
         "Report only, cannot pick a rule."),
        "",
        "| Precipitation type | Wet fog (scored) | Wet clear (scored) | Base rate | Hit | False alarm | Right when shown | Above base rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    desc_lower = rows["WEATHER_ENG_DESC"].fillna("").astype(str).str.lower()
    for label, pattern in (("Rain", RAIN_RE), ("Drizzle", DRIZZLE_RE), ("Snow", SNOW_RE)):
        sub = rows[desc_lower.str.contains(pattern, regex=True)]
        m = wet_metrics(sub)
        lines.append(f"| {label} | {m['fog_n']} | {m['clear_n']} | {fmt_wet_metric_row(m)} |")

    lines += [
        "",
        f"## Visibility under 1 km (0.6 mi) among hits (report only, cannot pick a rule, detector {det})",
        "",
        ("Hits (scored wet fog hours where detector D2 fires) split by station visibility under 1 km (0.6 mi) "
         "versus 1 km (0.6 mi) or more, alongside all scored wet fog hours for reference. Report only, cannot pick a rule."),
        "",
        f"| Visibility | Hits (detector {det} fires on wet fog) | Share of hits | All wet fog (scored) | Hit rate in band |",
        "|---|---:|---:|---:|---:|",
    ]
    scored_wet_fog = rows[rows["scored"] & rows["wet_truth"].eq("wet_fog")]
    hits = scored_wet_fog[scored_wet_fog["fires"]]
    hits_low = hits[hits["VISIBILITY"].lt(VIS_CUTOFF_KM)]
    hits_high = hits[hits["VISIBILITY"].ge(VIS_CUTOFF_KM)]
    hits_na = hits[hits["VISIBILITY"].isna()]
    wf_low = scored_wet_fog[scored_wet_fog["VISIBILITY"].lt(VIS_CUTOFF_KM)]
    wf_high = scored_wet_fog[scored_wet_fog["VISIBILITY"].ge(VIS_CUTOFF_KM)]
    wf_na = scored_wet_fog[scored_wet_fog["VISIBILITY"].isna()]
    lines.append(
        f"| Under 1 km (0.6 mi) | {len(hits_low)} | {fmt_rate(len(hits_low), len(hits))} | "
        f"{len(wf_low)} | {fmt_rate(len(hits_low), len(wf_low))} |"
    )
    lines.append(
        f"| 1 km (0.6 mi) or more | {len(hits_high)} | {fmt_rate(len(hits_high), len(hits))} | "
        f"{len(wf_high)} | {fmt_rate(len(hits_high), len(wf_high))} |"
    )
    if len(hits_na) or len(wf_na):
        lines.append(
            f"| Missing visibility | {len(hits_na)} | {fmt_rate(len(hits_na), len(hits))} | "
            f"{len(wf_na)} | {fmt_rate(len(hits_na), len(wf_na))} |"
        )

    lines += [
        "",
        "## RH 99% variant (report only, cannot pick a rule)",
        "",
        (f"Same spread (<= 1.0 deg C / 1.8 deg F) and wind (<= {wind_value_label(wind_max)}) limits as {det}, "
         "with relative humidity >= 99%. Report only, cannot pick a rule."),
        "",
        "| Period | Base rate | Hit | False alarm | Right when shown | Above base rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    rh99_fire = fires(rows, rh=99.0, spread=SPREAD_MAX_C, wind=wind_max)
    for label, sub in wet_periods:
        m = wet_metrics(sub, rh99_fire.loc[sub.index])
        lines.append(f"| {label} | {fmt_wet_metric_row(m)} |")

    lines += [
        "",
        "## Notes",
        "",
        ("- Data source: ECCC climate-hourly (`https://api.weather.gc.ca/collections/climate-hourly/items`), "
         f"{STATION} ({CLIMATE_ID}), {cfg['date_range_label']} in UTC ({len(rows):,} hours)."),
        ("- Weather classification: precipitation words (Rain, Drizzle, Snow, Flurries, Snow Grains, "
         "Ice Pellets, Hail, Thunderstorm, or Freezing precipitation) select the scored precipitation hours. "
         "Among precipitation hours, any description that also names Fog (for example Rain,Fog; Snow,Fog; "
         "Snow,Freezing Fog; Drizzle,Fog) counts as a wet fog hour; precipitation hours without Fog count as "
         "wet clear hours. Non-precipitation hours (including Fog alone) and NA or missing descriptions are "
         "left out and counted."),
        (f"- Detector {det} requires all four values (`RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`) "
         f"from the same station hour: RH >= 97%, TEMP minus DEW_POINT_TEMP <= 1.0 deg C (1.8 deg F), "
         f"WIND_SPEED {wind_label(int(wind_max))}. Any precipitation hour missing one or more inputs is left out and counted."),
        ("- Known limit: Kitimat has no hourly weather descriptions or visibility, so Terrace A stands in. "
         "The live rule would read Kitimat Forest Ave."),
        "",
        eccc.CREDIT,
    ]
    return "\n".join(lines) + "\n"


def load_years(years: dict[str, tuple[dt.date, dt.date]], wind_max_kmh: float) -> pd.DataFrame:
    """Load cached ECCC hourly files for the given years and attach detector outputs."""
    parts = []
    for year, (start, end) in years.items():
        path = CACHE / f"{CLIMATE_ID}_{year}.json"
        if not path.exists():
            raise SystemExit(f"Missing cache file {path}. Run with --fetch first.")
        frame = station_frame(path, start, end)
        frame = detector(frame, wind=wind_max_kmh)
        frame["year"] = year
        frame["season"] = frame.index.month.map(MONTH_TO_SEASON)
        frame["day_night"] = pd.Series(pd.NA, index=frame.index, dtype="object")
        is_day = frame["LOCAL_HOUR"].between(DAY_HOUR_START, DAY_HOUR_END)
        frame.loc[is_day, "day_night"] = "Day (local hour 7 to 18)"
        frame.loc[frame["LOCAL_HOUR"].notna() & ~is_day, "day_night"] = "Night (local hour 0 to 6, 19 to 23)"
        parts.append(frame)
    return pd.concat(parts)


def run(test: str = "fog1") -> dict:
    """Read cached ECCC files, score the selected detector, and write results.md and per_hour.csv."""
    cfg = TESTS[test]
    years = cfg["years"]
    year_labels = cfg["year_labels"]
    wind_max = cfg["wind_max_kmh"]

    if test == "fogwet":
        out_dir = OUT_FOGWET
        rows = load_years(years, wind_max)
        rows["wet_truth"] = rows["WEATHER_ENG_DESC"].map(classify_wet)
        rows["scored"] = rows["wet_truth"].isin(["wet_fog", "wet_clear"]) & rows["has_inputs"]

        res = wet_verdict(rows, years=years)
        report = build_wet_report(rows, res)

        out_dir.mkdir(parents=True, exist_ok=True)
        rows.to_csv(out_dir / "per_hour.csv", index_label="UTC_DATE")
        (out_dir / "results.md").write_text(report)

        overall = "PASS" if res["pass"] else "FAIL"
        p = res["pooled"]
        by_year = res["by_year"]
        print(f"Terrace A Fog-while-precipitating test ({test}): {overall}")
        print(
            f"- (a) Right when shown >= 70% pooled and >= 60% each year: "
            f"pooled {fmt_rate(p['tp'], p['shown_n'])}; "
            + "; ".join(f"{year_labels[y]} {fmt_rate(by_year[y]['tp'], by_year[y]['shown_n'])}" for y in years)
            + f" -> {'PASS' if res['parts']['a'] else 'FAIL'}"
        )
        print(
            f"- (b) Pooled false alarm <= 25%: {fmt_rate(p['fp'], p['clear_n'])} "
            f"-> {'PASS' if res['parts']['b'] else 'FAIL'}"
        )
        print(
            f"- (c) Pooled hit >= 30%: {fmt_rate(p['tp'], p['fog_n'])} "
            f"-> {'PASS' if res['parts']['c'] else 'FAIL'}"
        )
        print(
            f"- (d) Right when shown >= base rate + 10 pp pooled and each year: "
            f"pooled {fmt_pp(p['lift'])} (base {fmt_rate(p['fog_n'], p['scored_n'])}); "
            + "; ".join(
                f"{year_labels[y]} {fmt_pp(by_year[y]['lift'])} (base {fmt_rate(by_year[y]['fog_n'], by_year[y]['scored_n'])})"
                for y in years
            )
            + f" -> {'PASS' if res['parts']['d'] else 'FAIL'}"
        )
        return res

    out_dir = OUT if test == "fog1" else OUT_FOG2

    rows = load_years(years, wind_max)
    seen_rows = None
    if cfg["already_seen_years"] is not None:
        seen_years = cfg["already_seen_years"]
        if all((CACHE / f"{CLIMATE_ID}_{y}.json").exists() for y in seen_years):
            seen_rows = load_years(seen_years, wind_max)

    res = verdict(rows, years=years)
    report = build_report(rows, res, test=test, seen_rows=seen_rows)

    out_dir.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out_dir / "per_hour.csv", index_label="UTC_DATE")
    (out_dir / "results.md").write_text(report)

    overall = "PASS" if res["pass"] else "FAIL"
    p = res["pooled"]
    y1, y2 = list(years)
    m1, m2 = res["by_year"][y1], res["by_year"][y2]
    print(f"Terrace A Fog test ({test}): {overall}")
    print(f"- (a) Pooled hit >= 50%: {fmt_rate(p['tp'], p['fog_n'])} -> {'PASS' if res['parts']['a'] else 'FAIL'}")
    print(f"- (b) Pooled false alarm <= 10%: {fmt_rate(p['fp'], p['clear_n'])} -> {'PASS' if res['parts']['b'] else 'FAIL'}")
    print(f"- (c) Pooled right when shown >= 50%: {fmt_rate(p['tp'], p['shown_n'])} -> {'PASS' if res['parts']['c'] else 'FAIL'}")
    print(
        f"- (d) (a) and (c) in each year: "
        f"{year_labels[y1]} hit {fmt_rate(m1['tp'], m1['fog_n'])}, right {fmt_rate(m1['tp'], m1['shown_n'])}; "
        f"{year_labels[y2]} hit {fmt_rate(m2['tp'], m2['fog_n'])}, right {fmt_rate(m2['tp'], m2['shown_n'])} "
        f"-> {'PASS' if res['parts']['d'] else 'FAIL'}"
    )
    if seen_rows is not None:
        seen_labels = cfg["already_seen_labels"]
        print("Already-seen years (report only, cannot decide anything):")
        for label, sub in periods(seen_rows, years=cfg["already_seen_years"], year_labels=seen_labels):
            m = metrics(sub)
            print(
                f"  {label}: hit {fmt_rate(m['tp'], m['fog_n'])}, "
                f"false alarm {fmt_rate(m['fp'], m['clear_n'])}, "
                f"right {fmt_rate(m['tp'], m['shown_n'])}"
            )
    return res


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download and cache ECCC hourly data only")
    parser.add_argument("--test", choices=tuple(TESTS), default="fog1",
                        help="which pre-registered test to run (default: fog1)")
    args = parser.parse_args()
    if args.fetch:
        fetch(test=args.test)
    else:
        run(test=args.test)
