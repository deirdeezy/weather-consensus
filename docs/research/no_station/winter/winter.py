"""Winter 2025-26 replay of the no-station study, as pre-registered in PREREGISTRATION.md.

Runs the summer study code unchanged by setting its dates, stations and cache before import.
From the repository root: uv run python docs/research/no_station/winter/winter.py <step>
Steps, in order: cost, truth, include, forecasts, era, rdpa, urma, prepare, score.
"""
import argparse
import fcntl
import gzip
import importlib
import json
import math
import sys
import time
from urllib import error, parse
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import study  # noqa: E402

START, TEST, END, PAD = "2025-09-01", "2025-12-01", "2026-02-28", "2026-03-01"
KITIMAT_EARLY_END = "2025-10-31"  # the annual Kitimat cache starts 1 November 2025
CUTOFF = "2025-11-20"  # analogue features end 11 days before the first test day, as in summer
CACHE = study.ROOT / "data/cache/no_station_winter"
NO_FILE = CACHE / "summer-archives-not-used"
WET_MM = 1.0
COVERAGE = 0.8
DAY_LIMIT, HOUR_LIMIT, MINUTE_LIMIT = 2550, 4000, 500
# The summer pull (2,484 units, 29 Nov 2026 21:25 to 21:31 UTC) may share this internet address.
# Count it too, so the address stays under ADDRESS_LIMIT in any 24 hours.
ADDRESS_LIMIT = 4900
SUMMER_USAGE = HERE.parent / "results" / "usage.csv"
CANDIDATES = tuple(study.STATIONS)
RESULTS = HERE / "results"
INCLUDED = RESULTS / "included.csv"
STATION_LIST = "https://api.weather.gc.ca/collections/climate-stations/items"
METHODS = ["local", "terrain", "half_terrain", "analogue", "terrain_weights", "ERA5", "URMA", "RDPA"]
CHALLENGERS = {"ERA5", "URMA", "RDPA"}

fetch = prepare = score = None


def included():
    table = pd.read_csv(INCLUDED, dtype={"station": str})
    keep = set(table.loc[table.included, "station"])
    return tuple(s for s in CANDIDATES if s.id in keep)


def configure(stations):
    """Point the summer modules at the winter dates, stations and cache, then import them."""
    global fetch, prepare, score
    for k, v in dict(START=START, TEST=TEST, END=END, PAD=PAD, CACHE=CACHE, HERE=HERE,
                     STATIONS=tuple(stations)).items():
        setattr(study, k, v)
    fetch = importlib.import_module("fetch")
    prepare = importlib.import_module("prepare")
    score = importlib.import_module("score")
    # The summer transfer archives hold April to October 2026 only. Never read them here.
    fetch.TRANSFER = prepare.TRANSFER = NO_FILE
    score.START, score.TEST, score.END = START, TEST, END
    score.PANEL = list(stations)
    original_neighbours = score.neighbours
    def neighbours(forecasts):
        # The summer function cuts at 20 June 2026; give it only the winter features up to CUTOFF.
        cut = {sid: {k: v.loc[:CUTOFF] for k, v in m.items()} for sid, m in forecasts.items()}
        return original_neighbours(cut)
    score.neighbours = neighbours
    original_get = fetch.get
    def paced_get(name, url, reserve=0):
        cached = (CACHE / (name + ".json.gz")).exists()
        for attempt in range(4):
            if reserve and not cached:
                pace(reserve)
            try:
                return original_get(name, url, reserve)
            except error.HTTPError as exc:
                # Deviation (logged in the report): 502, 503 and 504 are retried like 429.
                if exc.code not in (429, 502, 503, 504) or attempt == 3:
                    raise
                print(f"refused ({exc.code}) on {name}; waiting 65 s", flush=True)
                time.sleep(65)
            except (TimeoutError, error.URLError, ConnectionError) as exc:
                # Deviation (logged in the report): timeouts and dropped connections are retried too.
                if attempt == 3:
                    raise
                print(f"no reply ({exc!r}) on {name}; waiting 65 s", flush=True)
                time.sleep(65)
    fetch.get = paced_get


def ledger_rows():
    path = CACHE / "usage.jsonl"
    return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []


def pace(reserve):
    """Hold each Open-Meteo request until the rolling minute, hour and address-day stay under the limits."""
    summer = pd.read_csv(SUMMER_USAGE)
    summer = list(zip(pd.to_datetime(summer.utc, format="ISO8601").map(pd.Timestamp.timestamp), summer.units))
    told = False
    while True:
        rows, now = ledger_rows(), time.time()
        minute = sum(r["units"] for r in rows if now - r["time"] < 60)
        hour = sum(r["units"] for r in rows if now - r["time"] < 3600)
        day = sum(r["units"] for r in rows if now - r["time"] < 86400) + sum(u for t, u in summer if now - t < 86400)
        if minute + reserve <= MINUTE_LIMIT and hour + reserve <= HOUR_LIMIT and day + reserve <= ADDRESS_LIMIT:
            return
        if day + reserve > ADDRESS_LIMIT and not told:
            print(f"address day total {day:.1f}; waiting for older calls to age out", flush=True)
            told = True
        time.sleep(5)


def until_allowed(call):
    """Wait out fetch.get's rolling 24 h allowance (2,550) instead of stopping."""
    while True:
        try:
            return call()
        except RuntimeError as exc:
            if "rolling study allowance" not in str(exc):
                raise
            print(f"{exc}; waiting 10 minutes", flush=True)
            time.sleep(600)


def units(days, fields, models):
    # Measured from response headers in the summer study: (fields x models / 10) x (days / 14), at least 1.
    return max(1.0, fields * models / 10) * days / 14


def cost(stations):
    days = len(pd.date_range(START, PAD))
    early = len(pd.date_range(START, KITIMAT_EARLY_END))
    rows = []
    for s in stations:
        if s == study.PILOT[0]:
            rows.append(dict(station=s.id, pull="forecasts 1 Sep to 31 Oct", requests=3, units=3 * units(early, 14, 3)))
        else:
            rows.append(dict(station=s.id, pull="forecasts", requests=3, units=3 * units(days, 14, 3)))
        rows.append(dict(station=s.id, pull="ERA5", requests=1, units=2 * 1 / 10 * days / 14))  # measured: 2 fields, below the 1-call floor per 14 days
    df = pd.DataFrame(rows)
    print(df.groupby("pull")[["requests", "units"]].sum().to_string())
    print(f"total {df.units.sum():.1f} weighted calls in {df.requests.sum()} requests")


def truth():
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "truth.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for s in CANDIDATES:
            if s.id.startswith("US"):
                q = dict(dataset="daily-summaries", stations=s.id, dataTypes="TMAX,TMIN,PRCP", units="metric",
                         format="json", startDate=START, endDate=END, includeAttributes="true")
                fetch.get(s.id + "-obs", fetch.NOAA + "?" + parse.urlencode(q))
                continue
            listing = fetch.get(s.id + "-station", STATION_LIST + "?" + parse.urlencode(dict(CLIMATE_IDENTIFIER=s.id, f="json")))
            matches = [f["properties"] for f in listing["features"] if f["properties"].get("CLIMATE_IDENTIFIER") == s.id]
            if len(matches) != 1 or matches[0].get("ENG_STN_OPERATOR_ACRONYM") != "MSC":
                raise ValueError(f"unverified Canadian station operator: {s.id}")
            fetch.get(s.id + "-obs", study.eccc.daily_url(s.id, START, END))


def coverage(series, first, last):
    days = pd.date_range(first, last)
    return float(series.reindex(days).notna().mean())


def include():
    rows = []
    for s in CANDIDATES:
        obs = prepare.station(s)
        obs.index = pd.to_datetime(obs.pop("date"))
        if not obs.index.is_unique:
            raise ValueError(f"duplicate truth at {s.id}")
        c = {f"{period}_{v}": coverage(obs[v].dropna(), a, b) for period, a, b in
             [("warmup", START, "2025-11-30"), ("test", TEST, END)] for v in ("tmax", "tmin", "pcp")}
        ok = all(c[f"{p}_{v}"] >= COVERAGE for p in ("warmup", "test") for v in ("tmax", "tmin"))
        rain = ok and all(c[f"{p}_pcp"] >= COVERAGE for p in ("warmup", "test"))
        rows.append(dict(station=s.id, name=s.name, country="US" if s.id.startswith("US") else "Canada",
                         **c, included=ok, rain_scored=rain))
    RESULTS.mkdir(exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(INCLUDED, index=False, float_format="%.3f")
    print(df.to_string(float_format=lambda x: f"{x:.2f}"))


def kitimat_early(s):
    hours = pd.date_range(START, KITIMAT_EARLY_END + " 23:00", freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    for first in range(0, len(study.MODELS), 3):
        models = [study.api_id(study.CONFIG, m) for m in study.MODELS[first:first + 3]]
        q = dict(latitude=s.lat, longitude=s.lon, elevation=s.height, timezone="GMT", start_date=START,
                 end_date=KITIMAT_EARLY_END, models=",".join(models), hourly=",".join(fetch.FIELDS))
        name = "-".join([s.id, *models, "early"])
        reserve = math.ceil(len(hours) / 24 / 14 * max(1, len(fetch.FIELDS) * len(models) / 10))
        data = until_allowed(lambda: fetch.get(name, study.openmeteo.PREVIOUS_RUNS + "?" + parse.urlencode(q), reserve))
        if data["hourly"]["time"] != hours or data["utc_offset_seconds"] or abs(data["elevation"] - s.height) > .16:
            raise ValueError(f"point or time mismatch: {name}")
        for m in models:
            for f in fetch.FIELDS:
                k = f"{f}_{m}"
                if len(data["hourly"][k]) != len(hours) or data["hourly_units"][k] != ("°C" if f.startswith("temperature") else "mm"):
                    raise ValueError(f"bad units or length: {name} {k}")


def forecasts():
    with (CACHE / "om.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for s in study.STATIONS:
            until_allowed(lambda: fetch.forecasts(s))  # Kitimat: only checks the annual cache is present
            if s == study.PILOT[0]:
                kitimat_early(s)
            print("forecasts", s.id, flush=True)


def era():
    with (CACHE / "om.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for s in study.STATIONS:
            until_allowed(lambda: fetch.grid(s, ["era5"], ["temperature_2m", "precipitation"], True))


def kitimat_days(s):
    columns = {}
    for m in study.MODELS:
        h = json.loads((study.PILOT_CACHE / "prev" / (m + ".json")).read_bytes())["hourly"]
        for k in fetch.FIELDS:
            columns[m, k] = pd.Series(h[k], index=pd.to_datetime(h["time"]), dtype=float)
    for path in sorted(CACHE.glob(s.id + "-*-early.json.gz")):
        with gzip.open(path, "rt") as f:
            record = json.load(f)
        models = parse_qs(urlsplit(record["url"]).query)["models"][0].split(",")
        h = record["data"]["hourly"]
        for m in study.MODELS:
            key = study.api_id(study.CONFIG, m)
            if key in models:
                for k in fetch.FIELDS:
                    early = pd.Series(h[k + "_" + key], index=pd.to_datetime(h["time"]), dtype=float)
                    joined = pd.concat([early, columns[m, k]])
                    if not joined.index.is_unique:
                        raise ValueError("Kitimat early and annual caches overlap")
                    columns[m, k] = joined.sort_index()
    idx = pd.date_range(START, PAD + " 23:00", freq="h")
    rows = []
    for m in study.MODELS:
        for lead in study.LEADS:
            t, p = [columns[m, f"{var}_previous_day{lead}"].loc[idx] for var in ("temperature_2m", "precipitation")]
            frame = study.daily.hourly_to_daily(idx, t.tolist(), p.tolist(), -s.start_utc)
            rows.append(frame.rename_axis("date").reset_index().assign(station=s.id, model=m, lead=lead))
    return pd.concat(rows, ignore_index=True)


def build():
    VARS = list(prepare.VARIABLES)
    truth_rows, model_rows = [], []
    for s in study.STATIONS:
        obs = prepare.station(s).set_index("date").sort_index().loc[START:END]
        if not obs.index.is_unique:
            raise ValueError("duplicate truth")
        truth_rows.append(obs.reset_index().assign(station=s.id, source="station"))
        model_rows.append(kitimat_days(s) if s == study.PILOT[0] else prepare.model_days(s))
        print("prepared", s.id, flush=True)
    target = pd.concat(truth_rows, ignore_index=True)
    target.date = target.date.astype(str)
    prepare.save(target[target.date.between(START, END)], "observations")
    df = pd.concat(model_rows, ignore_index=True)
    df.date = df.date.astype(str)
    prepare.save(df[df.date.between(START, END) & df[VARS].notna().any(axis=1)], "forecasts")
    analyses(VARS)


def analyses(VARS):
    """The summer prepare.analyses without the URMA first-guess rows (not run in winter)."""
    frames = []
    for s in study.STATIONS:
        with gzip.open(CACHE / (s.id + "-era5-temperature_2m.json.gz"), "rt") as f:
            h = json.load(f)["data"]["hourly"]
        df = study.daily.hourly_to_daily(h["time"], h["temperature_2m"], h["precipitation"], -s.start_utc, hour_ending_rain=True)
        frames.append(df.rename_axis("date").reset_index().assign(station=s.id, source="ERA5"))
    expected = len(pd.date_range(START, END))
    canada = [s for s in study.STATIONS if not s.id.startswith("US")]
    us = [s for s in study.STATIONS if s.id.startswith("US")]
    if canada:
        rdpa = pd.read_csv(CACHE / "rdpa.csv", dtype={"station": str})
        if len(rdpa) != expected * len(canada) or rdpa.duplicated(["station", "date"]).any():
            raise ValueError("incomplete RDPA archive")
        frames.append(rdpa[["station", "date", "pcp"]].assign(source="RDPA"))
    if us:
        raw = pd.read_csv(CACHE / "urma-fields.csv", parse_dates=["utc"])
        if raw.duplicated(["utc", "field"]).any() or len(raw) != (expected + 1) * 8:
            raise ValueError("incomplete URMA extraction")
        for s in us:
            a = raw.pivot(index="utc", columns="field", values=s.id)
            rows = []
            for d in pd.date_range(START, END):
                def at(hour, k):
                    return a.at[d + pd.Timedelta(hours=hour), k]
                p = sum(at(h, "pcp_06h") for h in (12, 18, 24, 30))
                p += sum(at(h + 24, "pcp_01h") - at(h, "pcp_01h") for h in range(7, s.start_utc + 1))
                rows.append([d.date(), at(32, "TMAX"), at(20, "TMIN"), p if np.isfinite(p) and p >= 0 else None])
            frames.append(pd.DataFrame(rows, columns=["date", *VARS]).assign(station=s.id, source="URMA"))
    df = pd.concat(frames, ignore_index=True)
    df.date = df.date.astype(str)
    prepare.save(df[df.date.between(START, END)], "analyses")


def rain_predictions(model, obs, grid):
    """Precipitation estimates per method, built exactly as score.score_panel builds them."""
    dates = pd.date_range(START, END)
    fc = {s.id: score.matrices(model, s.id, dates) for s in score.PANEL}
    targets = {s.id: score.truth(obs, s.id, "station", dates) for s in score.PANEL}
    choices = score.neighbours(fc)
    out = []
    for lead in study.LEADS:
        trained = {s.id: score.params(fc[s.id][lead, "pcp"], targets[s.id]["pcp"], lead, "pcp") for s in score.PANEL}
        for s in score.PANEL:
            f, y = fc[s.id][lead, "pcp"], targets[s.id]["pcp"]
            raw = f.mean(axis=1).where(f.count(axis=1) >= 3)
            p = {score.RAW: raw, score.LOCAL: score.predict(f, trained[s.id], "pcp")[0]}
            for kind, sites in choices[s.id].items():
                p[kind] = score.predict(f, score.pooled(trained, sites, s), "pcp")[0]
                if kind == "terrain":
                    p["half_terrain"] = (raw + p[kind]) / 2
            for name in ["ERA5"] + (["URMA"] if s.id.startswith("US") else ["RDPA"]):
                proxy = score.truth(grid, s.id, name, dates)["pcp"]
                p[name] = score.predict(f, score.params(f, proxy, lead, "pcp", 5 if name == "ERA5" else 1), "pcp")[0]
            frame = pd.DataFrame(p)
            frame["obs"] = y
            out.append(frame.loc[TEST:].rename_axis("date").reset_index().assign(station=s.id, lead=lead))
    return pd.concat(out, ignore_index=True)


def groups():
    pilot = {s.id for s in study.PILOT}
    return {"all": lambda x: x.station == x.station,
            "Canada": lambda x: ~x.station.str.startswith("US"),
            "US": lambda x: x.station.str.startswith("US"),
            "12 outside step 29 pilot": lambda x: ~x.station.isin(pilot),
            "all except Kitimat": lambda x: x.station != study.PILOT[0].id}


def verdict(rows):
    if all(r["lo"] > 0 for r in rows):
        return "PASS"
    if any(r["hi"] < 0 for r in rows):
        return "FAIL (harm)"
    return "NOT SHOWN (counts as fail for adoption)"


def run_score():
    cache = {}
    original = score.score_panel
    def keep(*args):
        cache["out"] = original(*args)
        return cache["out"]
    score.score_panel = keep
    sys.argv = ["score.py", "panel"]
    score.main()  # writes the full summer table set into winter/results
    scores = cache["out"][0]
    RESULTS.mkdir(exist_ok=True)

    # Primary comparison (pre-registered rule).
    primary = []
    for var in ("tmax", "tmin"):
        f = scores[scores["var"] == var].dropna(subset=[score.LOCAL])
        primary.append(score.metric_row(f, "half_terrain", score.RAW, var=var))
    result = verdict(primary)
    pd.DataFrame(primary).assign(verdict=result).to_csv(RESULTS / "primary.csv", index=False, float_format="%.3f")
    print("PRIMARY", result)
    print(pd.DataFrame(primary)[["var", "sites", "cases", "ref_mae", "mae", "gain", "lo", "hi"]].to_string(float_format=lambda x: f"{x:.3f}"))

    # Subsets and challengers against mean and against half terrain.
    rows = []
    for gname, sel in groups().items():
        for var in ("tmax", "tmin", "pcp"):
            f = scores[scores["var"] == var].dropna(subset=[score.LOCAL])
            f = f[sel(f)]
            for method in METHODS:
                if method in f and f[method].notna().any():
                    for ref in [score.RAW] + (["half_terrain"] if method in CHALLENGERS and var != "pcp" else []):
                        r = score.metric_row(f, method, ref, var=var)
                        if r:
                            rows.append(dict(group=gname, challenger=method in CHALLENGERS, **r))
    pd.DataFrame(rows).to_csv(RESULTS / "subsets.csv", index=False, float_format="%.3f")

    # Rain or dry accuracy.
    rain = rain_predictions(score.read("forecasts"), score.read("observations"), score.read("analyses"))
    check = scores[scores["var"] == "pcp"].set_index(["station", "lead", "date"])
    mine = rain.set_index(["station", "lead", "date"])
    for method in [score.RAW, score.LOCAL, "terrain", "half_terrain", "analogue", "ERA5"]:
        diff = ((mine[method] - mine["obs"]).abs() - check[method]).abs().max()
        if diff > 1e-9:
            raise ValueError(f"rain predictions differ from score_panel for {method}: {diff}")
    table = pd.read_csv(INCLUDED, dtype={"station": str})
    rain = rain[rain.station.isin(set(table.loc[table.rain_scored, "station"]))]
    rain = rain.dropna(subset=[score.RAW, score.LOCAL, "obs"])
    rain_rows = []
    for gname, sel in groups().items():
        g = rain[sel(rain)]
        if g.empty:
            continue
        gw = g.obs >= WET_MM
        base = dict(group=gname, sites=g.station.nunique(), wet_rate=score.interval(g.assign(w=gw.astype(float)), "w")[0])
        for method in [score.RAW, score.LOCAL, "terrain", "half_terrain", "analogue", "ERA5", "URMA", "RDPA"]:
            sub = g.dropna(subset=[method])
            if sub.empty:
                continue
            sw = sub.obs >= WET_MM
            call = sub[method] >= WET_MM
            right = (call == sw).astype(float)
            raw_right = ((sub[score.RAW] >= WET_MM) == sw).astype(float)
            frame = sub.assign(acc=right * 100, gain=(right - raw_right) * 100, dry=(~sw).astype(float) * 100)
            acc = score.interval(frame, "acc", spatial=True)
            gain = score.interval(frame, "gain", spatial=True)
            rain_rows.append(dict(**base, method=method, challenger=method in CHALLENGERS, cases=len(sub),
                                  accuracy=acc[0], acc_lo=acc[1], acc_hi=acc[2],
                                  always_dry=score.interval(frame, "dry")[0],
                                  gain_pp=gain[0], lo=gain[1], hi=gain[2],
                                  hit_rate=float((call & sw).sum() / max(sw.sum(), 1)),
                                  false_alarm_ratio=float((call & ~sw).sum() / max(call.sum(), 1))))
    pd.DataFrame(rain_rows).to_csv(RESULTS / "rain_or_dry.csv", index=False, float_format="%.3f")
    print("RAIN OR DRY (all)")
    print(pd.DataFrame(rain_rows).query("group=='all'")[["method", "cases", "accuracy", "always_dry", "gain_pp", "lo", "hi"]].to_string(float_format=lambda x: f"{x:.2f}"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["cost", "truth", "include", "forecasts", "era", "rdpa", "urma", "prepare", "score"])
    step = ap.parse_args().step
    stations = CANDIDATES if step in ("cost", "truth", "include") or not INCLUDED.exists() else included()
    if step not in ("cost", "truth", "include") and not INCLUDED.exists():
        raise SystemExit("run the include step first")
    configure(stations)
    CACHE.mkdir(parents=True, exist_ok=True)
    if step == "cost":
        cost(included() if INCLUDED.exists() else CANDIDATES)
    elif step == "truth":
        truth()
    elif step == "include":
        include()
    elif step == "forecasts":
        forecasts()
    elif step == "era":
        era()
    elif step == "rdpa":
        importlib.import_module("rdpa").main()
    elif step == "urma":
        sys.argv = ["urma.py"]
        importlib.import_module("urma").main()
    elif step == "prepare":
        build()
    else:
        run_score()


if __name__ == "__main__":
    main()
