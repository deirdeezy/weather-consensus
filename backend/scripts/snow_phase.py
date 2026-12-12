"""Snow or rain from our own temperature (docs/ALGORITHM.md, 12 Dec 2026).

Only --fetch uses the network. Previous Runs and costs follow wxc.openmeteo
and snow_depth.weighted_cost (https://open-meteo.com/en/docs/previous-runs-api
and https://open-meteo.com/en/pricing). All model timestamps are UTC.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

import snow_depth as sd
from wxc import consensus as cs, daily, eccc, hourly, openmeteo as om

CACHE = sd.CACHE.parent / "snow_phase"
OUT = sd.OUT.parent / "snow_phase"
PLACES = {sd.KITIMAT: "Kitimat", sd.TERRACE_A: "Terrace A"}
RH = "relative_humidity_2m"
SWEEP = {"P1_cold": (0., 1.), "P1": (.5, 1.5), "P1_warm": (1., 2.)}
DAY = dt.timedelta(days=1)


@dataclass(frozen=True)
class Request:
    station: str
    winter: str
    model: str
    start: dt.date
    end: dt.date
    variables: tuple[str, ...]

    @property
    def path(self) -> Path:
        folder = "rh" if self.variables == (RH,) else "supplement"
        return CACHE / folder / self.station / f"{self.winter}_{self.model}.json"

    @property
    def cost(self):
        return sd.weighted_cost(len(self.variables) * len(sd.LEADS), self.start, self.end)


def existing(cid, winter, model):
    if cid == sd.KITIMAT:
        paths = [sd.CACHE.parent / folder / f"{model}.json" for folder in ("prev_old", "prev")]
        paths.append(sd.kitimat_snow_path(winter, model))
    else:
        paths = [sd.prev_path(cid, winter, model)]
    return [json.loads(p.read_text())["hourly"] for p in paths if p.exists()]


def plan():
    """Ask for RH for all nine models. Fill missing archive spans, not provider nulls."""
    for cid in PLACES:
        for w, (start, end) in sd.WINTERS.items():
            for m in sd.POOL:
                yield Request(cid, w, m, start, end + DAY, (RH,))
                span = sd.model_span(m, sd.fetch_spans()[w])
                if not span:
                    continue
                parts = existing(cid, w, m)
                gaps = {}
                for v in sd.VARIABLES:
                    # Temperature needs the full warm-up for P0's high/low fallback.
                    a, b = span
                    if v != "temperature_2m":
                        a = max(a, start)
                    needed = set(pd.date_range(a, b).date)
                    for h in parts:
                        if all(f"{v}_previous_day{i}" in h for i in sd.LEADS):
                            needed.difference_update(dt.date.fromisoformat(t[:10]) for t in h["time"])
                    if needed:
                        gaps[v] = needed
                if gaps:
                    dates = set.union(*gaps.values())
                    yield Request(cid, w, m, min(dates), max(dates), tuple(gaps))


def rain_path() -> Path:
    for path in (sd.CACHE / "eccc" / f"daily_{sd.TERRACE_A}.json",
                 sd.CACHE.parent / f"daily_{sd.TERRACE_A}.json"):
        if path.exists() and "TOTAL_RAIN" in json.loads(path.read_text())["features"][0]["properties"]:
            return path
    return CACHE / f"daily_{sd.TERRACE_A}.json"


def fetch(todo):
    need_rain = not rain_path().exists()
    print(f"Open-Meteo estimate: {len(todo)} calls, {sum(r.cost for r in todo):.2f} weighted. "
          f"ECCC daily requests for Terrace A TOTAL_RAIN: {int(need_rain)}.", flush=True)
    if need_rain:
        data = sd.eccc_get(eccc.daily_url(sd.TERRACE_A, *map(str, sd.FETCH_SPAN)))
        if not any(f["properties"].get("TOTAL_RAIN") is not None for f in data["features"]):
            raise ValueError("Terrace A daily response lacks TOTAL_RAIN")
        path = rain_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    recent = []
    points = {sd.KITIMAT: sd.KITIMAT_POINT}
    for r in todo:
        if r.station not in points:
            points[r.station] = sd.point_of(r.station, sd.bc_stations())
        print(PLACES[r.station], r.winter, r.model, r.start, r.end, *r.variables)
        url = om.previous_runs_url(*points[r.station], sd.DOCS_IDS.get(r.model, r.model),
                                   str(r.start), str(r.end), leads=sd.LEADS, variables=r.variables)
        sd.throttle(recent, r.cost)
        data = om.get_json(url)  # includes wxc.openmeteo.pace and retries
        h = data["hourly"]
        expected = pd.date_range(r.start, r.end + DAY, inclusive="left", freq="h")
        if not pd.to_datetime(h["time"]).equals(expected) or any(
            len(h.get(f"{v}_previous_day{i}", [])) != len(expected)
            for v in r.variables for i in sd.LEADS
        ):
            raise ValueError(f"Incomplete hourly response for {r}")
        r.path.parent.mkdir(parents=True, exist_ok=True)
        r.path.write_text(json.dumps(data))
    print(om.usage_summary())


def observations(cid):
    path = (sd.CACHE.parent if cid == sd.KITIMAT else sd.CACHE / "eccc") / f"daily_{cid}.json"
    data = json.loads(path.read_text())
    obs = sd.parse_station(data)
    if cid == sd.TERRACE_A:
        data = json.loads(rain_path().read_text())
    field, name = ("MEAN_TEMPERATURE", "mean") if cid == sd.KITIMAT else ("TOTAL_RAIN", "rain")
    rows = (f["properties"] for f in data["features"])
    obs[name] = pd.Series({dt.date.fromisoformat(r["LOCAL_DATE"][:10]): r[field] for r in rows}, dtype=float)
    return obs.reindex(pd.date_range(*sd.FETCH_SPAN).date)


def truth(cid, obs):
    labels = pd.Series("missing", index=obs.index)
    labels[obs.pcp < cs.WET_MM] = "dry"
    labels[obs.pcp >= cs.WET_MM] = "other wet"
    if cid == sd.KITIMAT:
        full = obs.sog.reindex(pd.date_range(obs.index.min(), obs.index.max()).date)
        rise = sd.sog_rise(full, "next").reindex(obs.index)
        labels[(rise >= 1) & (obs.pcp >= 1)] = "snow"
        labels[(rise == 0) & (obs.pcp >= 2) & (obs["mean"] >= 2)] = "rain"
    else:
        labels[(obs.snow >= 1) & (obs.rain == 0)] = "snow"
        labels[(obs.rain >= 2) & (obs.snow == 0)] = "rain"
    return labels


def wet_bulb(t, rh):
    """Tw (deg C), Stull (2011), Wet-Bulb Temperature from Relative Humidity
    and Air Temperature, Journal of Applied Meteorology and Climatology 50(11),
    eq. (1), doi:10.1175/JAMC-D-11-0143.1. Approximate range -20 to 50 deg C,
    RH 5 to 99%, except very cold, dry air. Use the supplied RH without clipping.
    """
    return (t * np.arctan(.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh)
            - np.arctan(rh - 1.676331) + .00391838 * rh**1.5 * np.arctan(.023101 * rh)
            - 4.686035)


def habit_fix(hi, lo, obs, lead):
    """Same minimum history as temperature_stats and available halves as hourly.daily_fix."""
    a = cs._trailing(hi.sub(obs.tmax, axis=0), lead, cs.BIAS_DAYS, 10)
    b = cs._trailing(lo.sub(obs.tmin, axis=0), lead, cs.BIAS_DAYS, 10)
    return (a.fillna(b) + b.fillna(a)) / 2


def p0(shares, temp):
    # snow_depth.model_daily already applies the 20-hour, wet and cap rules.
    return pd.Series([hourly.phase_from_share(None if pd.isna(s) else s, None if pd.isna(t) else t)
                      for s, t in zip(shares.median(axis=1), temp)], index=shares.index)


def p1(tw, mm, dates, low=.5, high=1.5):
    phase = pd.Series(np.where(tw <= low, 1., np.where(tw >= high, 0., .5)), index=tw.index)
    weight = mm.where(mm >= .1, 0.)
    weight = weight.where(weight.groupby(dates).transform("sum") > 0, 1.).where(tw.notna())
    share = (phase * weight).groupby(dates).sum() / weight.groupby(dates).sum()
    return share.map(hourly.phase_from_share, na_action="ignore")


def load_winter(cid, winter, requests, models):
    """Join hourly series by UTC timestamp. Rebuild supplemented days with the
    same daily loader as snow_depth, without writing to its caches.
    """
    a, b = sd.WINTERS[winter]
    start = pd.Timestamp(a) - pd.Timedelta(hours=daily.CLIMATE_DAY_OFFSET_H)
    hours = pd.date_range(start, periods=24 * ((b - a).days + 1), freq="h")
    frames, by_model = {}, {}
    for model in sd.POOL:
        files = [r for r in requests if r.model == model]
        parts = existing(cid, winter, model)
        parts.extend(json.loads(r.path.read_text())["hourly"] for r in files)
        frame = pd.DataFrame()
        for part in parts:
            values = pd.DataFrame(part).set_index("time")
            values.index = pd.to_datetime(values.index)
            frame = frame.combine_first(values)
        frames[model] = frame.reindex(hours)
        if any(r.variables != (RH,) for r in files):
            h = frame.to_dict("list")
            h["time"] = frame.index
            by_model[model] = sd.model_daily({"hourly": h})
        else:
            by_model[model] = models.get(model, {})
    return frames, by_model


def replay(cid, winter, obs, frames, models, lead):
    a, b = sd.WINTERS[winter]
    days = pd.Index(pd.date_range(a, b).date, name="date")
    hist = pd.Index(pd.date_range(sd.fetch_spans()[winter][0], b).date)
    o = obs.reindex(hist)

    def forecasts(field):
        return pd.DataFrame({m: ls[lead][field] for m, ls in models.items() if lead in ls}).reindex(hist)

    def hours(variable):
        key = f"{variable}_previous_day{lead}"
        return pd.DataFrame({m: f[key] for m, f in frames.items() if key in f}, dtype=float)

    hi, lo, shares = forecasts("tmax"), forecasts("tmin"), forecasts("share")
    fallback = pd.Series(np.nan, index=hist)
    if shares.loc[days].isna().all(axis=1).any():
        high = cs.temperature_consensus(hi, o.tmax, lead).consensus
        low = cs.temperature_consensus(lo, o.tmin, lead).consensus
        fallback = (high.map(lambda x: round(float(x), 1)) + low.map(lambda x: round(float(x), 1))) / 2

    out = pd.DataFrame(index=days)
    out["station"], out["winter"], out["lead"] = cid, winter, lead
    out["truth"] = truth(cid, obs)
    out["wet_models_with_snow_data"] = shares.notna().sum(axis=1)
    out["P0_share"] = shares.median(axis=1)
    out["P0_fallback_c"] = fallback.where(out["P0_share"].isna())
    out["P0"] = p0(shares.loc[days], fallback.loc[days])
    temp = hours("temperature_2m")
    dates = (temp.index + pd.Timedelta(hours=daily.CLIMATE_DAY_OFFSET_H)).date
    fixes = habit_fix(hi, lo, o, lead).reindex(dates)
    fixes.index = temp.index
    tc = (temp - fixes).mean(axis=1)
    rh = hours(RH).median(axis=1)
    mm = hours("precipitation").median(axis=1)
    tw = wet_bulb(tc, rh)
    out["tw_hours"] = tw.notna().groupby(dates).sum()
    out["wet_hours"] = (mm >= .1).groupby(dates).sum()
    for name, bounds in SWEEP.items():
        out[name] = p1(tw, mm, dates, *bounds)
    missing = out[out.truth.isin(["snow", "rain"]) & out[["P0", *SWEEP]].isna().any(axis=1)]
    if len(missing):
        raise ValueError(f"{cid} lead {lead}: cannot classify {len(missing)} truth days, first {missing.index[0]}")
    return out.reset_index()


def rates(rows, method, mixed=False):
    """Exact fractions, hit then false snow. Each date and lead is one trial."""
    positive = rows[method].isin(["snow", "mixed"] if mixed else ["snow"])

    def rate(label):
        mask = rows.truth == label
        return Fraction(int(positive[mask].sum()), int(mask.sum())) if mask.any() else None

    return rate("snow"), rate("rain")


def verdict(rows):
    primary = rows[rows.lead.isin([1, 2, 3])]
    k = primary[primary.station == sd.KITIMAT]
    t = primary[primary.station == sd.TERRACE_A]

    def change(r, metric):
        before, after = (rates(r, m)[metric] for m in ("P0", "P1"))
        if before is None or after is None:
            raise ValueError("No truth days for a required pass check")
        return after - before

    return {"a": change(k, 0) >= Fraction(15, 100),
            "b": change(k, 1) <= Fraction(5, 100),
            "c": all(change(k[k.winter == w], 0) > 0 for w in sd.WINTERS),
            "d": change(t, 1) <= Fraction(5, 100) and change(t, 0) >= 0}


def tables(rows, methods):
    lines = ["| Station | Winter | Leads | Method | Snow trials | Rain trials | Hit | False snow | "
             "Hit incl. mixed | False incl. mixed |",
             "|---|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for cid, name in PLACES.items():
        station = rows[rows.station == cid]
        for w in ["Both", *sd.WINTERS]:
            part = station if w == "Both" else station[station.winter == w]
            for leads, group in [("1 to 3", part[part.lead <= 3]), ("4 to 5", part[part.lead >= 4])]:
                for method, label in methods.items():
                    scores = [*rates(group, method), *rates(group, method, mixed=True)]
                    vals = ["n/a" if x is None else f"{float(x):.2%}" for x in scores]
                    lines.append(f"| {name} | {w} | {leads} | {label} | {(group.truth == 'snow').sum()} | "
                                 f"{(group.truth == 'rain').sum()} | " + " | ".join(vals) + " |")
    return lines


def report(rows):
    checks = verdict(rows)
    labels = {"a": "Kitimat hit gains at least 15 percentage points.",
              "b": "Kitimat false snow rises by at most 5 points.",
              "c": "Kitimat hit increases in each winter.",
              "d": "Terrace A false snow rises by at most 5 points and hit does not fall."}
    lines = ["# Snow or rain from our own temperature", "",
             "**" + ("PASS" if all(checks.values()) else "FAIL") + "** for P1. "
             "Pre-registered 12 Dec 2026 in `docs/ALGORITHM.md`. Only snow calls at leads 1 to 3 decide.", ""]
    for key, ok in checks.items():
        lines.append(f"- ({key}) {'PASS' if ok else 'FAIL'}  {labels[key]}")
    lines += ["", "## Truth days, 1 November to 31 March", "",
              "| Station | Winter | Snow | Rain | Left out | Other wet | Dry or light | Missing precip |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    unique = rows.drop_duplicates(["station", "date"])
    for (cid, w), days in unique.groupby(["station", "winter"]):
        counts = days.truth.value_counts()
        snow, rain, wet, dry, missing = (counts.get(k, 0) for k in ("snow", "rain", "other wet", "dry", "missing"))
        lines.append(f"| {PLACES[cid]} | {w} | {snow} | {rain} | {wet + dry + missing} | "
                     f"{wet} | {dry} | {missing} |")
    lines += ["", "## P0 and P1", "",
              "Each truth day contributes one trial per lead. Hit is the share of snow trials shown as snow. "
              "False snow is the share of rain trials shown as snow. The last two columns also count mixed. "
              "Leads 4 to 5 and all mixed-inclusive measures are report only.", "",
              *tables(rows, {"P0": "P0", "P1": "P1"}), "",
              "## Wet-bulb threshold sweep (report only)", "",
              "Snow at or below the first cutoff, rain at or above the second. "
              "Only 0.5/1.5 °C (32.9/34.7 °F) was registered for the decision.", "",
              *tables(rows, {k: f"{a:.1f}/{b:.1f} °C" for k, (a, b) in SWEEP.items()}),
              "", "## Readings", "",
              "- Climate days run from 06 UTC through 05 UTC the next day. No chance gate. "
              "Pooled rates count date and lead pairs. Checks use unrounded fractions.",
              "- Kitimat uses ECCC MEAN_TEMPERATURE and next morning minus this morning, with falls counting "
              "as no rise. Missing readings never count as zero. Terrace A requires an explicit zero for the "
              "opposite type. Other wet means excluded days with at least 1 mm (0.04 in) of precipitation.",
              "- P0 needs 20 hours each of precipitation and snow per wet model. With no usable share, "
              "use the shipped mean of forecast high and low (each rounded to tenths), snow at or below "
              "0 °C (32 °F), rain at or above 2 °C (35.6 °F).",
              "- P1 uses each available high or low fix (10 verified days minimum in 30, ending lead + 1 "
              "days back). Omit models without a fix from temperature. RH and precipitation use independent "
              "available-model medians. Use Stull (2011) directly, including at saturation, without clipping. "
              "Missing wet-bulb hours have no weight. If no hour reaches 0.1 mm (0.004 in), weight hours equally.",
              "", om.CREDIT + ". " + eccc.CREDIT]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download missing inputs only")
    args = parser.parse_args(argv)
    requests = list(plan())
    todo = [r for r in requests if not r.path.exists()]
    if args.fetch:
        fetch(todo)
        return
    if todo or not rain_path().exists():
        raise SystemExit(f"Missing inputs ({len(todo)} Open-Meteo files, "
                         f"{int(not rain_path().exists())} ECCC rain files). Run with --fetch first.")
    results = []
    for cid in PLACES:
        obs = observations(cid)
        models = sd.load_kitimat_models(sd.CACHE.parent) if cid == sd.KITIMAT else sd.load_models(cid)
        for w in sd.WINTERS:
            files = [r for r in requests if r.station == cid and r.winter == w]
            frames, by_model = load_winter(cid, w, files, models)
            for lead in sd.LEADS:
                results.append(replay(cid, w, obs, frames, by_model, lead))
    rows = pd.concat(results, ignore_index=True)
    markdown = report(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    rows.to_csv(OUT / "per_day.csv", index=False)
    (OUT / "results.md").write_text(markdown)
    print(markdown)


if __name__ == "__main__":
    main()
