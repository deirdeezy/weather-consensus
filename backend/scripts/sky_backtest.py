"""Sky backtest: score each model's daytime cloud (and our median) against observed sky.

Research only (owner priority 10 Dec 2026). Method and results:
docs/ALGORITHM.md, "Sky scoring (research)"; saved output in
docs/research/sky_scoring/. Pure logic is in backend/wxc/sky.py.

Steps (each saves to the git-ignored data/cache/sky/ and resumes):
  uv run python backend/scripts/sky_backtest.py truth       # ECCC climate-hourly, Terrace airport
  uv run --with h5py python backend/scripts/sky_backtest.py goes   # GOES-18 clear sky mask, NOAA AWS
  uv run python backend/scripts/sky_backtest.py forecasts   # Open-Meteo Previous Runs + ERA5
  uv run python backend/scripts/sky_backtest.py score       # tables -> docs/research/sky_scoring/

Open-Meteo cost: 5 points x 9 models of cloud_cover_previous_day1..3 from
2024-01-01 (3 variables over about 1,070 days: about 23 weighted calls each,
docs: more than 10 variables or 2 weeks counts as more than one call), plus
ERA5 cloud_cover at 5 points (about 8 each). About 1,080 in all, once.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import consensus as cs  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import sky  # noqa: E402
from wxc.nowcast import sky_class  # noqa: E402
from wxc.refresh import api_id  # noqa: E402

CACHE = ROOT / "data" / "cache" / "sky"
OUT = ROOT / "docs" / "research" / "sky_scoring"
UA = "weather-consensus-research (public repo; sky backtest)"
START = dt.date(2024, 1, 1)   # Previous Runs: "Most models are archived from January 2024" (docs)
LEADS = (1, 2, 3)
RADII_KM = (5, 10, 20)
RADIUS_KM = 10                # the radius used in the tables (chosen on the airport check)
SUN_PCT = 90.0                # GOES: sun seen when a scan's cloudy share is 90% or less
MIN_PIXELS = 5               # the 5 km radius holds 7 or 8 pixels
ECCC_ID = "1068134"           # Terrace A (CYXT), NAV CANADA staffed (MSC SWOB station list)
AIRPORT = {"id": "terrace-airport", "name": "Terrace airport", "lat": 54.4685, "lon": -128.578,
           "elevation_m": 217}


def places() -> list[dict]:
    cfg = json.loads((ROOT / "config" / "places.json").read_text())
    pts = [{k: p[k] for k in ("id", "name", "lat", "lon", "elevation_m")} for p in cfg["places"]]
    return pts + [AIRPORT]


def sources_cfg() -> dict:
    return json.loads((ROOT / "config" / "sources.json").read_text())


def end_date() -> dt.date:
    return dt.date.today() - dt.timedelta(days=2)


# --- truth 1: ECCC climate-hourly ----------------------------------------------

def cmd_truth(args):
    d = CACHE / "eccc"
    d.mkdir(parents=True, exist_ok=True)
    last = end_date()
    for year in range(START.year, last.year + 1):
        path = d / f"raw_{year}.json"
        if path.exists() and year < last.year and not args.refresh:
            continue
        a = f"{year}-01-01T00:00:00Z"
        b = f"{year}-12-31T23:59:59Z"
        q = urllib.parse.urlencode({"CLIMATE_IDENTIFIER": ECCC_ID, "datetime": f"{a}/{b}", "f": "json",
                                    "limit": 10000,
                                    "properties": "UTC_DATE,LOCAL_DATE,WEATHER_ENG_DESC,PRECIP_AMOUNT,TEMP"})
        url = "https://api.weather.gc.ca/collections/climate-hourly/items?" + q
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
        path.write_text(json.dumps(data))
        print(year, len(data["features"]), "hours")


def eccc_terms() -> dict[str, str]:
    """UTC 'YYYY-MM-DDTHH:00' -> weather/sky term."""
    out = {}
    for path in sorted((CACHE / "eccc").glob("raw_*.json")):
        for f in json.loads(path.read_text())["features"]:
            p = f["properties"]
            out[p["UTC_DATE"][:13] + ":00"] = p.get("WEATHER_ENG_DESC")
    return out


def eccc_days(terms: dict[str, str]) -> dict[dt.date, dict]:
    """Daytime truth per UTC date: both daytime terms must say something about the sky."""
    days = {}
    for key in terms:
        day = dt.date.fromisoformat(key[:10])
        if day in days:
            continue
        ts = [terms.get(f"{day.isoformat()}T{h:02d}:00") for h in sky.DAY_HOURS_UTC]
        cl = [sky.term_cloud(t) for t in ts]
        if any(c is None for c in cl):
            continue
        sun = [sky.term_sun(t) for t in ts]
        days[day] = {"cloud": sum(cl) / len(cl), "sun": any(sun), "terms": ts}
    return days


# --- truth 2: GOES-18 clear sky mask ----------------------------------------------

BUCKET = "https://noaa-goes18.s3.amazonaws.com"


class RangeFile:
    """Read-only file over HTTP range requests with a block cache, enough for h5py."""

    BLOCK = 64 * 1024  # measured: about 0.6 MB and 3 s a scan (512 KB blocks: 3.1 MB)

    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos, self.cache = url, size, 0, {}

    def _block(self, i):
        if i not in self.cache:
            a = i * self.BLOCK
            b = min(self.size, a + self.BLOCK) - 1
            req = urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}", "User-Agent": UA})
            for k in range(5):
                try:
                    with urllib.request.urlopen(req, timeout=60) as r:
                        self.cache[i] = r.read()
                    break
                except Exception:
                    if k == 4:
                        raise
                    time.sleep(2 + 2 * k)
        return self.cache[i]

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        out = bytearray()
        while n > 0:
            i, off = divmod(self.pos, self.BLOCK)
            chunk = self._block(i)[off:off + n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return bytes(out)

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def seek(self, pos, whence=0):
        self.pos = pos if whence == 0 else self.pos + pos if whence == 1 else self.size + pos
        return self.pos

    def tell(self):
        return self.pos

    def seekable(self):
        return True

    def readable(self):
        return True


def list_scan(day: dt.date, hour: int, product: str = "ABI-L2-ACMF") -> tuple[str, int] | None:
    doy = day.timetuple().tm_yday
    prefix = f"{product}/{day.year}/{doy:03d}/{hour:02d}/"
    url = f"{BUCKET}/?list-type=2&prefix={prefix}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for k in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode()
            break
        except Exception:
            if k == 4:
                raise
            time.sleep(2 + 2 * k)
    keys = re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", text)
    if not keys:
        return None
    tag = f"_s{day.year}{doy:03d}{hour:02d}00"
    first = [k for k in keys if tag in k[0]] or sorted(keys)
    return first[0][0], int(first[0][1])


_grid: dict = {}  # per process


def point_pixels(h5, pts):
    """Rows and columns within each radius of each point (the fixed grid never changes)."""
    if not _grid:
        proj = h5["goes_imager_projection"].attrs
        lon0 = float(proj["longitude_of_projection_origin"][0])
        H = float(proj["perspective_point_height"][0])
        r_eq = float(proj["semi_major_axis"][0])
        r_pol = float(proj["semi_minor_axis"][0])
        xs, ys = h5["x"], h5["y"]
        xsf, xof = float(xs.attrs["scale_factor"][0]), float(xs.attrs["add_offset"][0])
        ysf, yof = float(ys.attrs["scale_factor"][0]), float(ys.attrs["add_offset"][0])
        for p in pts:
            x, y = sky.fixed_grid(p["lat"], p["lon"], lon0, H, r_eq, r_pol)
            c0, r0 = round((x - xof) / xsf), round((y - yof) / ysf)
            cells = {r: [] for r in RADII_KM}
            for dr in range(-15, 16):
                for dc in range(-15, 16):
                    ll = sky.grid_latlon((c0 + dc) * xsf + xof, (r0 + dr) * ysf + yof, lon0, H, r_eq, r_pol)
                    if ll is None:
                        continue
                    km = sky.km_between(p["lat"], p["lon"], *ll)
                    for rad in RADII_KM:
                        if km <= rad:
                            cells[rad].append((r0 + dr, c0 + dc))
            _grid[p["id"]] = cells
        rows = [rc[0] for cells in _grid.values() for rc in cells[max(RADII_KM)]]
        cols = [rc[1] for cells in _grid.values() for rc in cells[max(RADII_KM)]]
        _grid["_box"] = (min(rows), max(rows) + 1, min(cols), max(cols) + 1)
    return _grid


def read_scan(day: dt.date, hour: int, pts) -> dict:
    import h5py  # research extra: uv run --with h5py

    found = list_scan(day, hour)
    rec = {"time": f"{day.isoformat()}T{hour:02d}:00"}
    if found is None:
        rec["missing"] = True
        return rec
    key, size = found
    rec["key"] = key
    with h5py.File(RangeFile(f"{BUCKET}/{key}", size), "r") as h5:
        grid = point_pixels(h5, pts)
        r0, r1, c0, c1 = grid["_box"]
        acm = h5["ACM"][r0:r1, c0:c1]
        dqf = h5["DQF"][r0:r1, c0:c1]
    rec["points"] = {}
    for p in pts:
        out = {}
        for rad in RADII_KM:
            cells = grid[p["id"]][rad]
            vals = [acm[r - r0, c - c0] for r, c in cells]
            pct, n = sky.mask_fraction(vals)
            good = sum(1 for r, c in cells if dqf[r - r0, c - c0] == 0)
            out[str(rad)] = {"pct": None if pct is None else round(pct, 1), "n": n, "of": len(cells),
                             "good": good}
        rec["points"][p["id"]] = out
    return rec


def cmd_goes(args):
    d = CACHE / "goes"
    d.mkdir(parents=True, exist_ok=True)
    path = d / "acm.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            done.add(json.loads(line)["time"])
    pts = places()
    first = dt.date.fromisoformat(args.start) if args.start else START
    last = end_date()
    todo = []
    day = first
    while day <= last:
        for h in sky.DAY_HOURS_UTC:
            if f"{day.isoformat()}T{h:02d}:00" not in done:
                todo.append((day, h))
        day += dt.timedelta(days=1)
    print(f"{len(todo)} scans to read")
    # Processes, not threads: h5py holds one global lock, and the reads call back into Python.
    with open(path, "a") as f, cf.ProcessPoolExecutor(args.workers) as ex:
        futs = {ex.submit(read_scan, d_, h, pts): (d_, h) for d_, h in todo}
        for k, fut in enumerate(cf.as_completed(futs)):
            d_, h = futs[fut]
            try:
                rec = fut.result()
            except Exception as e:  # keep going; a rerun retries the gap
                print("failed", d_, h, e)
                continue
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 100 == 0:
                print(k, rec["time"])


def goes_scans(radius=RADIUS_KM) -> dict[str, dict[str, float]]:
    """point id -> UTC key -> cloudy share (%) at the radius, enough valid pixels only."""
    out: dict[str, dict[str, float]] = {}
    path = CACHE / "goes" / "acm.jsonl"
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        rec = json.loads(line)
        for pid, v in (rec.get("points") or {}).items():
            c = v[str(radius)]
            if c["pct"] is not None and c["n"] >= max(MIN_PIXELS, c["of"] // 2):
                out.setdefault(pid, {})[rec["time"]] = c["pct"]
    return out


def goes_days(scans: dict[str, float]) -> dict[dt.date, dict]:
    days = {}
    for key in scans:
        day = dt.date.fromisoformat(key[:10])
        if day in days:
            continue
        vals = [scans.get(f"{day.isoformat()}T{h:02d}:00") for h in sky.DAY_HOURS_UTC]
        if any(v is None for v in vals):
            continue
        days[day] = {"cloud": sum(vals) / len(vals), "sun": min(vals) <= SUN_PCT}
    return days


# --- forecasts: Open-Meteo Previous Runs and ERA5 ---------------------------------------

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"


def cmd_forecasts(args):
    d = CACHE / "om"
    d.mkdir(parents=True, exist_ok=True)
    cfg = sources_cfg()
    last = end_date().isoformat()
    ledger = d / "usage.jsonl"
    for p in places():
        jobs = [(m, om.previous_runs_url(p["lat"], p["lon"], p["elevation_m"], api_id(cfg, m),
                                         START.isoformat(), last, leads=LEADS, variables=("cloud_cover",)))
                for m in cfg["deterministic_pool"]]
        q = urllib.parse.urlencode(dict(latitude=p["lat"], longitude=p["lon"], elevation=p["elevation_m"],
                                        hourly="cloud_cover", models="era5", start_date=START.isoformat(),
                                        end_date=last, timezone="GMT"))
        jobs.append(("era5", f"{ARCHIVE}?{q}"))
        for m, url in jobs:
            path = d / f"{p['id']}__{m}.json"
            if path.exists() and not args.refresh:
                continue
            n0 = len(om.usage)
            data = om.get_json(url, log=lambda k, det: print("  ", m, k, det))
            path.write_text(json.dumps(data))
            with open(ledger, "a") as f:
                for u in om.usage[n0:]:
                    f.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(), **u}) + "\n")
            time.sleep(3)  # well under 600 weighted calls a minute
    print(om.usage_summary())


def forecast_days(pid: str, model: str) -> dict[int, dict[dt.date, float]]:
    """lead -> UTC date -> daytime mean cloud. ERA5 is returned as lead 0."""
    path = CACHE / "om" / f"{pid}__{model}.json"
    if not path.exists():
        return {}
    h = json.loads(path.read_text())["hourly"]
    times = h["time"]
    out = {}
    cols = {0: h.get("cloud_cover")} if model == "era5" else {
        L: h.get(f"cloud_cover_previous_day{L}") for L in LEADS}
    for L, col in cols.items():
        if col is None:
            continue
        series = dict(zip(times, col))
        days = {}
        for t in times[::24]:
            day = dt.date.fromisoformat(t[:10])
            v = sky.daytime_mean(series, day)
            if v is not None:
                days[day] = v
        if days:
            out[L] = days
    return out


# --- scoring --------------------------------------------------------------------------

def season(day: dt.date) -> str:
    return {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA"}.get(
        day.month, "SON")


def class_counts(truth: dict[dt.date, dict], days) -> dict:
    c = {k: 0 for k in sky.CLASSES3}
    for d in days:
        c[sky_class(truth[d]["cloud"])] += 1
    return c


def weighted_test(F: pd.DataFrame, obs: pd.Series, lead: int) -> dict:
    """Proposal check, out of sample: the daily temperature method applied to sky
    (30-day habit fix, inverse 60-day squared error weights, 2% floor, 35% cap),
    and weights without the habit fix, against the plain median."""
    if F.empty or obs.empty:
        return {}
    full = pd.date_range(F.index.min(), F.index.max(), freq="D")
    F = F.reindex(full)
    obs = obs.reindex(full)
    res = {}
    fixed = cs.temperature_consensus(F, obs, lead)["consensus"].clip(0, 100)
    # weights only: inverse 60-day squared error, no habit fix
    E = F.sub(obs, axis=0)
    mse = cs._trailing(E.pow(2), lead, cs.WEIGHT_DAYS, 20)
    w = (1.0 / mse).where(F.notna())
    w = cs.apply_guardrails(w.div(w.sum(axis=1), axis=0))
    wonly = (F * w).sum(axis=1).where(w.notna().any(axis=1))
    med = F.median(axis=1)
    ok = obs.notna() & fixed.notna() & wonly.notna() & med.notna() & (F.notna().sum(axis=1) >= 5)
    for name, s in (("median", med), ("weighted", wonly), ("weighted_habit_fix", fixed)):
        f, t = s[ok], obs[ok]
        res[name] = {"n": int(ok.sum()), "mae": float((f - t).abs().mean()) if ok.any() else None,
                     "hit3": float(np.mean([sky_class(a) == sky_class(b) for a, b in zip(f, t)])) if ok.any() else None}
    last = w[ok].iloc[-1] if ok.any() else None
    res["last_weights"] = {} if last is None else {k: round(float(v), 3) for k, v in last.dropna().items()}
    return res


def score_place(pid: str, truth: dict[dt.date, dict], models: list[str]) -> dict:
    fc = {m: forecast_days(pid, m) for m in models + ["era5"]}
    result = {"truth_days": len(truth), "leads": {}}
    for L in LEADS:
        days = sorted(d for d in truth
                      if sum(1 for m in models if d in fc[m].get(L, {})) >= 5)
        rows = {}
        for m in models:
            rows[m] = sky.score_pairs([(fc[m].get(L, {}).get(d), truth[d]["cloud"], truth[d]["sun"]) for d in days])
        med = {d: sky.median_of(fc[m].get(L, {}).get(d) for m in models) for d in days}
        same = {}  # our median on exactly each model's days, so short records compare fairly
        for m in models:
            ds = [d for d in days if fc[m].get(L, {}).get(d) is not None]
            same[m] = sky.score_pairs([(med[d], truth[d]["cloud"], truth[d]["sun"]) for d in ds])
        rows["median"] = sky.score_pairs([(med[d], truth[d]["cloud"], truth[d]["sun"]) for d in days])
        rows["always_cloudy"] = sky.score_pairs([(100.0, truth[d]["cloud"], truth[d]["sun"]) for d in days])
        era = fc["era5"].get(0, {})
        rows["era5_reanalysis"] = sky.score_pairs([(era.get(d), truth[d]["cloud"], truth[d]["sun"]) for d in days])
        # per-class recall for the median
        recall = {}
        for c in sky.CLASSES3:
            ds = [d for d in days if sky_class(truth[d]["cloud"]) == c]
            recall[c] = {"days": len(ds), "median_right": sum(1 for d in ds if sky_class(med[d]) == c)}
        mb = sky.minority_breaks([{"models": {m: fc[m].get(L, {}).get(d) for m in models},
                                   "sun": truth[d]["sun"]} for d in days])
        F = pd.DataFrame({m: pd.Series({pd.Timestamp(d): v for d, v in fc[m].get(L, {}).items()}) for m in models})
        obs = pd.Series({pd.Timestamp(d): truth[d]["cloud"] for d in days})
        F = F.reindex(obs.index)
        wt = weighted_test(F, obs, L)
        by_season = {}
        for s_ in ("DJF", "MAM", "JJA", "SON"):
            ds = [d for d in days if season(d) == s_]
            by_season[s_] = {"median": sky.score_pairs([(med[d], truth[d]["cloud"], truth[d]["sun"]) for d in ds]),
                             "always_cloudy": sky.score_pairs([(100.0, truth[d]["cloud"], truth[d]["sun"]) for d in ds]),
                             "classes": class_counts(truth, ds)}
        result["leads"][str(L)] = {
            "days": len(days), "first": days[0].isoformat() if days else None,
            "last": days[-1].isoformat() if days else None, "classes": class_counts(truth, days),
            "sun_days": sum(1 for d in days if truth[d]["sun"]), "scores": rows, "median_same_days": same,
            "median_recall": recall,
            "minority_breaks": mb, "weighting_test": wt, "by_season": by_season}
    return result


def airport_check() -> dict:
    """GOES and ERA5 against the observer's sky term at the same airport hours."""
    terms = eccc_terms()
    out = {}
    for rad in RADII_KM:
        scans = goes_scans(rad).get(AIRPORT["id"], {})
        pairs, sun = [], []
        for key, pct in scans.items():
            if int(key[11:13]) not in sky.DAY_HOURS_UTC:
                continue
            t = terms.get(key)
            c = sky.term_cloud(t)
            if c is None:
                continue
            pairs.append((pct, c, sky.term_sun(t)))
            sun.append(((pct <= SUN_PCT), sky.term_sun(t)))
        s = sky.score_pairs(pairs)
        s["sun_hit_goes_rule"] = sum(1 for a, b in sun if a == b) / len(sun) if sun else None
        s["always_cloudy"] = sky.score_pairs([(100.0, c, su) for _, c, su in pairs])
        out[f"goes_r{rad}km"] = s
    era = forecast_days(AIRPORT["id"], "era5").get(0, {})
    days = eccc_days(terms)
    out["era5_daytime_days"] = sky.score_pairs([(era.get(d), v["cloud"], v["sun"]) for d, v in days.items()])
    g = goes_days(goes_scans().get(AIRPORT["id"], {}))
    both = [d for d in days if d in g]
    out["goes_daytime_days"] = sky.score_pairs([(g[d]["cloud"], days[d]["cloud"], days[d]["sun"]) for d in both])
    out["goes_daytime_days"]["sun_agree"] = (sum(1 for d in both if g[d]["sun"] == days[d]["sun"]) / len(both)
                                             if both else None)
    out["always_cloudy_days"] = sky.score_pairs([(100.0, days[d]["cloud"], days[d]["sun"]) for d in both])
    return out


def cmd_score(args):
    cfg = sources_cfg()
    models = cfg["deterministic_pool"]
    terms = eccc_terms()
    eccc = eccc_days(terms)
    scans = goes_scans()
    result = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
              "method": {"day_hours_utc": list(sky.DAY_HOURS_UTC), "radius_km": RADIUS_KM, "sun_pct": SUN_PCT,
                         "start": START.isoformat(), "classes": "clear < 30%, partly 30 to 70%, cloudy > 70%"},
              "airport_check": airport_check(), "places": {}}
    plan = [("terrace", "terrace-airport", "observer", eccc),
            ("lakelse-lake", "lakelse-lake", "observer", eccc),
            ("kitimat", "kitimat", "goes", goes_days(scans.get("kitimat", {}))),
            ("mk-bay-marina", "mk-bay-marina", "goes", goes_days(scans.get("mk-bay-marina", {}))),
            ("terrace", "terrace", "goes", goes_days(scans.get("terrace", {}))),
            ("lakelse-lake", "lakelse-lake", "goes", goes_days(scans.get("lakelse-lake", {})))]
    for place, point, kind, truth in plan:
        key = f"{place}|{kind}|{point}"
        result["places"][key] = score_place(point, truth, models)
        print("scored", key, result["places"][key]["leads"]["1"]["days"], "days at lead 1")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, indent=1, default=str))
    (OUT / "results.md").write_text(render(result, cfg))
    print("wrote", OUT / "results.json", "and", OUT / "results.md")


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def _f(x, nd=1):
    return "n/a" if x is None else f"{x:.{nd}f}"


def render(res: dict, cfg: dict) -> str:
    lab = dict(cfg["labels"], median="Our median", always_cloudy="Always cloudy",
               era5_reanalysis="ERA5 (model-based)")
    L = []
    m = res["method"]
    L.append("# Sky backtest results (generated by backend/scripts/sky_backtest.py)\n")
    L.append(f"Generated {res['generated']}. Daytime = {', '.join(f'{h:02d}' for h in m['day_hours_utc'])} UTC "
             f"(10:00 and 13:00 PST). Classes: {m['classes']}. GOES radius {m['radius_km']} km; GOES sun seen "
             f"when a scan is {m['sun_pct']:.0f}% cloudy or less. Observer rows are NAV CANADA observations "
             "published by ECCC: kept in the git-ignored cache, only these aggregates are committed.\n")
    L.append("## 1. Does the satellite agree with the observer? (Terrace airport, same hours)\n")
    L.append("| Truth candidate | Pairs | 3 classes right | Always cloudy, same pairs | Miss (points) | Sun seen agrees |")
    L.append("|---|---:|---:|---:|---:|---:|")
    ac = res["airport_check"]
    for rad in RADII_KM:
        s = ac[f"goes_r{rad}km"]
        L.append(f"| GOES mask, {rad} km, per scan | {s['n']} | {_pct(s.get('hit3'))} | "
                 f"{_pct(s['always_cloudy'].get('hit3'))} | {_f(s.get('mae'))} | {_pct(s.get('sun_hit_goes_rule'))} |")
    s, b = ac["goes_daytime_days"], ac["always_cloudy_days"]
    L.append(f"| GOES mask, {RADIUS_KM} km, day mean | {s['n']} | {_pct(s.get('hit3'))} | {_pct(b.get('hit3'))} | "
             f"{_f(s.get('mae'))} | {_pct(s.get('sun_agree'))} |")
    s = ac["era5_daytime_days"]
    L.append(f"| ERA5 reanalysis, day mean | {s['n']} | {_pct(s.get('hit3'))} | n/a | {_f(s.get('mae'))} | "
             f"{_pct(s.get('sun_hit'))} |")
    L.append("")
    for key, pr in res["places"].items():
        place, kind, point = key.split("|")
        tname = "Terrace airport observer (ECCC climate-hourly)" if kind == "observer" else f"GOES-18 mask at {point}"
        L.append(f"## {place}: truth = {tname}\n")
        for lead, r in pr["leads"].items():
            if not r["days"]:
                L.append(f"Lead {lead}: no days.\n")
                continue
            c = r["classes"]
            L.append(f"### Lead day {lead}: {r['days']} days ({r['first']} to {r['last']}); truth classes "
                     f"clear {c['clear']}, partly {c['partly']}, cloudy {c['cloudy']}; sun seen {r['sun_days']}\n")
            L.append("| Source | Days | 3 classes right | Miss (cloud points) | Bias (points) | Sun call right "
                     "| Our median, same days: 3 classes / miss |")
            L.append("|---|---:|---:|---:|---:|---:|---|")
            rows = sorted(r["scores"].items(), key=lambda kv: (kv[1].get("mae") is None, kv[1].get("mae") or 0))
            for name, s in rows:
                if not s.get("n"):
                    continue
                ms = r["median_same_days"].get(name)
                same = f"{_pct(ms.get('hit3'))} / {_f(ms.get('mae'))}" if ms and ms.get("n") else ""
                L.append(f"| {lab.get(name, name)} | {s['n']} | {_pct(s.get('hit3'))} | {_f(s.get('mae'))} | "
                         f"{s['bias']:+.1f} | {_pct(s.get('sun_hit'))} | {same} |")
            rc = r["median_recall"]
            L.append("\nOur median by truth class: " + ", ".join(
                f"{k} {v['median_right']}/{v['days']}" for k, v in rc.items()) + "\n")
            mb = r["minority_breaks"]
            L.append(f"Minority breaks (median cloudy, at least one but under half of the models at 70% or less): "
                     f"{mb['minority_days']} days, sun seen on {mb['minority_sun']} "
                     f"({_pct(mb['minority_sun'] / mb['minority_days'] if mb['minority_days'] else None)}). "
                     f"Median cloudy and no model showing breaks: {mb['none_days']} days, sun seen on "
                     f"{mb['none_sun']} ({_pct(mb['none_sun'] / mb['none_days'] if mb['none_days'] else None)}). "
                     f"Median partly or clear: {mb['majority_days']} days, sun seen on {mb['majority_sun']} "
                     f"({_pct(mb['majority_sun'] / mb['majority_days'] if mb['majority_days'] else None)}).\n")
            bc = mb.get("by_count", {})
            if bc:
                L.append("Sun seen by how many models show breaks (70% or less): " + "; ".join(
                    f"{k}: {v['sun']}/{v['days']} ({_pct(v['sun'] / v['days'])})"
                    for k, v in sorted(bc.items(), key=lambda kv: int(kv[0]))) + "\n")
            if mb["by_model"]:
                L.append("| Model in the minority showing breaks | Days | Sun seen |")
                L.append("|---|---:|---:|")
                for name, v in sorted(mb["by_model"].items(), key=lambda kv: -kv[1]["days"]):
                    L.append(f"| {lab.get(name, name)} | {v['days']} | {v['sun']} ({_pct(v['sun'] / v['days'])}) |")
                L.append("")
            wt = r["weighting_test"]
            L.append("Weighting test (out of sample, trailing windows): " + "; ".join(
                f"{k.replace('_', ' ')} miss {_f(v['mae'])}, 3 classes {_pct(v['hit3'])} (n {v['n']})"
                for k, v in wt.items() if k != "last_weights") + "\n")
            if lead == "1":
                L.append("| Season | Days | Median 3 classes | Always cloudy | Median miss | Truth clear/partly/cloudy |")
                L.append("|---|---:|---:|---:|---:|---|")
                for s_, v in r["by_season"].items():
                    if not v["median"].get("n"):
                        continue
                    cc = v["classes"]
                    L.append(f"| {s_} | {v['median']['n']} | {_pct(v['median'].get('hit3'))} | "
                             f"{_pct(v['always_cloudy'].get('hit3'))} | {_f(v['median'].get('mae'))} | "
                             f"{cc['clear']}/{cc['partly']}/{cc['cloudy']} |")
                L.append("")
    L.append("Weather data by Open-Meteo.com (CC BY 4.0). Satellite data: NOAA GOES-18. "
             "Observations: Environment and Climate Change Canada (Terrace A, NAV CANADA staffed).\n")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("truth")
    t.add_argument("--refresh", action="store_true")
    g = sub.add_parser("goes")
    g.add_argument("--workers", type=int, default=8)
    g.add_argument("--start")
    f = sub.add_parser("forecasts")
    f.add_argument("--refresh", action="store_true")
    sub.add_parser("score")
    args = ap.parse_args()
    {"truth": cmd_truth, "goes": cmd_goes, "forecasts": cmd_forecasts, "score": cmd_score}[args.cmd](args)


if __name__ == "__main__":
    main()
