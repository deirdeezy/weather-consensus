"""Nightly sky records: GOES-18 and Terrace observer truth, model cloud, issued words.

Research follow-up (owner approved 11 Dec 2026), and the live sky word's inputs
(owner approved the switch-on 11 Dec 2026; docs/ALGORITHM.md, "Sky word: equal
weights after the pooled habit fix (live trial, pre-registered 12 Dec 2026)"):
- data/store/<place>/sky/truth.jsonl: daily sky truth (GOES-18, and the Terrace
  observer), for the live places and the four starting places.
- data/store/<place>/sky/models.jsonl: for the four starting places, each
  deterministic-pool model's daylit cloud (backend/wxc/sky_habit.daylit_cloud)
  at leads 1, 2 and 3 for yesterday, one line per date, upserted by date.
- data/store/<place>/sky/issued.jsonl: leads 1 to 3 from public/<place>.json,
  plus the shipped word of the same publish (data/store/<place>/sky/latest.json).

Model cloud comes from the Open-Meteo Previous Runs API
(https://open-meteo.com/en/docs/previous-runs-api, checked 11 Dec 2026):
"<variable>_previous_dayN" is the value predicted N x 24 hours before the valid
time, days 1 to 7, archived from January 2024 for most models. One call per place
and model: 3 variables (cloud_cover_previous_day1..3) over 2 dates (the PST day
runs 08 UTC to 08 UTC), which counts as 1 call (https://open-meteo.com/en/pricing:
more than 10 variables or more than 2 weeks count as more than one; fractional
below that is rounded up to 1, measured live 28 Nov 2026, backend/wxc/openmeteo.py).
4 places x 9 models = 36 weighted calls a night. Calls are paced by
openmeteo.get_json (at most 2 in flight, 0.5 s apart) and the cost Open-Meteo
reports is printed.

--backfill DAYS fills the last DAYS days of models.jsonl and of the GOES-18 rows
of truth.jsonl for the four places, so the habit fix works from the first night.
It uses the git-ignored research cache (data/cache/sky/om and data/cache/sky/goes)
where it covers the days and calls Open-Meteo (one call per place and model, over
the missing dates only) and NOAA's GOES-18 bucket for the rest. A day already in
truth.jsonl is left as it is.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import goes  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import places as wxc_places  # noqa: E402
from wxc import sky  # noqa: E402
from wxc import sky_habit as sh  # noqa: E402
from wxc import sky_store  # noqa: E402
from wxc import sky_truth  # noqa: E402
from wxc.nowcast import hour_key  # noqa: E402
from wxc.refresh import api_id  # noqa: E402

ECCC_ID = "1068134"  # Terrace A (CYXT), NAV CANADA staffed
MIN_PIXELS = 5
UA = "weather-consensus (public repo; nightly sky truth)"
CACHE = ROOT / "data" / "cache" / "sky"
OM_TRIES = 3


def default_day() -> dt.date:
    """Yesterday's local PST date."""
    now_pst = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=sky.PST_OFFSET_H)
    return now_pst.date() - dt.timedelta(days=1)


def fetch_eccc_features(day: dt.date) -> list[dict]:
    """Fetch ECCC climate-hourly features for Terrace A covering day - 1 and day (PST)."""
    prev_day = day - dt.timedelta(days=1)
    next_day = day + dt.timedelta(days=1)
    q = urllib.parse.urlencode({
        "CLIMATE_IDENTIFIER": ECCC_ID,
        "datetime": f"{prev_day.isoformat()}T00:00:00Z/{next_day.isoformat()}T23:59:59Z",
        "f": "json",
        "limit": 10000,
        "properties": "UTC_DATE,LOCAL_DATE,WEATHER_ENG_DESC,PRECIP_AMOUNT,TEMP",
    })
    url = "https://api.weather.gc.ca/collections/climate-hourly/items?" + q
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return data.get("features") or []


def _upsert_jsonl(path: Path, new_rows: list[dict], key_fn) -> None:
    if not new_rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    by_key: dict = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                by_key[key_fn(row)] = row
    for row in new_rows:
        by_key[key_fn(row)] = row
    ordered = [by_key[k] for k in sorted(by_key)]
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ordered))


def _record_issued(public_dir: Path, store_dir: Path, pid: str) -> int:
    pub_path = public_dir / f"{pid}.json"
    if not pub_path.exists():
        return 0
    try:
        pub = json.loads(pub_path.read_text())
    except Exception:
        return 0
    issue_date = pub.get("issue_date")
    if not issue_date:
        return 0
    shadow = {}
    try:
        latest = json.loads((store_dir / pid / "sky" / "latest.json").read_text())
    except (OSError, ValueError):
        latest = None
    if latest and latest.get("issued_at") == pub.get("issued_at") and latest.get("issue_date") == issue_date:
        shadow = {r["day"]: r for r in latest.get("days") or []}
    rows = []
    for d in pub.get("days") or []:
        lead = d.get("day")
        if lead in (1, 2, 3) and d.get("date"):
            row = {
                "issue_date": issue_date,
                "date": d["date"],
                "lead": lead,
                "condition": d.get("condition"),
                "sky_breaks": bool(d.get("sky_breaks", False)),
            }
            sd = shadow.get(lead)
            if sd and sd.get("date") == d["date"]:
                row.update({
                    "sky_method": latest.get("sky_method"),
                    "dry": bool(sd.get("dry")),
                    "habit_word": sd.get("habit") is not None,
                    "shipped_condition": (sd.get("shipped") or {}).get("condition"),
                    "shipped_sky_breaks": bool((sd.get("shipped") or {}).get("sky_breaks")),
                })
            rows.append(row)
    _upsert_jsonl(
        store_dir / pid / "sky" / "issued.jsonl",
        rows,
        lambda r: (r["issue_date"], r["date"]),
    )
    return len(rows)

# --- model cloud (Open-Meteo Previous Runs) ----------------------------------------------

def four_places(config_dir: Path) -> list[dict]:
    """The four starting places from config/places.json, whatever their status."""
    places = json.loads((config_dir / "places.json").read_text())["places"]
    return [p for p in places if p["id"] in sh.FOUR]


def sources_cfg(config_dir: Path) -> dict:
    return json.loads((config_dir / "sources.json").read_text())


def lead_series(hourly: dict) -> dict[int, dict[str, float]]:
    """lead -> UTC hour key -> cloud % from a Previous Runs reply's (or cache file's) hourly block."""
    t = hourly.get("time") or []
    out = {}
    for L in sh.LEADS:
        col = hourly.get(f"cloud_cover_previous_day{L}")
        if col is not None:
            out[L] = {k[:13] + ":00": v for k, v in zip(t, col) if v is not None}
    return out


def daylit_by_lead(series: dict[int, dict], lat: float, lon: float, day: dt.date) -> dict[str, float]:
    """str(lead) -> daylit cloud (rounded to 0.1%) for one model and PST day; leads without enough hours left out."""
    out = {}
    for L in sh.LEADS:
        c = sh.daylit_cloud(series.get(L) or {}, lat, lon, day)
        if c is not None:
            out[str(L)] = round(c, 1)
    return out


def fetch_model_days(place: dict, model: str, cfg: dict, first: dt.date, last: dt.date,
                     fetch_json=None) -> dict[dt.date, dict[str, float]]:
    """One Previous Runs call for one place and model covering PST days first..last:
    date -> str(lead) -> daylit cloud."""
    fetch_json = fetch_json or (lambda url: om.get_json(url, tries=OM_TRIES, log=lambda k, d: None))
    url = om.previous_runs_url(place["lat"], place["lon"], place["elevation_m"], api_id(cfg, model),
                               first.isoformat(), (last + dt.timedelta(days=1)).isoformat(),
                               leads=sh.LEADS, variables=("cloud_cover",))
    series = lead_series(fetch_json(url).get("hourly") or {})
    out = {}
    d = first
    while d <= last:
        v = daylit_by_lead(series, place["lat"], place["lon"], d)
        if v:
            out[d] = v
        d += dt.timedelta(days=1)
    return out


def call_weight(n_vars: int, n_days: int) -> float:
    """Open-Meteo's weighted count of one call (pricing page): variables / 10 x days / 14, at least 1."""
    return max(1.0, (n_vars / 10) * (n_days / 14))


def _model_rows(per_model: dict[str, dict[dt.date, dict]]) -> list[dict]:
    by_date: dict[str, dict] = {}
    for mdl, days in per_model.items():
        for d, leads in days.items():
            row = by_date.setdefault(d.isoformat(), {"date": d.isoformat(), "lead": {}})
            for L, c in leads.items():
                row["lead"].setdefault(L, {})[mdl] = c
    return [by_date[k] for k in sorted(by_date)]


def save_models(day: dt.date, *, config_dir: Path, store_dir: Path, fetch_json=None, echo=print) -> dict:
    """Yesterday's lead 1 to 3 daylit cloud per deterministic model for the four places."""
    cfg = sources_cfg(config_dir)
    pool = cfg["deterministic_pool"]
    calls, weight, failed = 0, 0.0, []
    for p in four_places(config_dir):
        path = store_dir / p["id"] / "sky" / "models.jsonl"
        saved = next((r.get("lead") or {} for r in sky_store.read_jsonl(path) if r["date"] == day.isoformat()), {})
        per_model = {}
        for mdl in pool:
            if all(mdl in (saved.get(str(L)) or {}) for L in sh.LEADS):
                continue  # a rerun (the retry job) does not ask again
            calls += 1
            weight += call_weight(len(sh.LEADS), 2)
            try:
                per_model[mdl] = fetch_model_days(p, mdl, cfg, day, day, fetch_json)
            except Exception as e:
                failed.append(f"{p['id']}/{mdl}")
                echo(f"sky models {p['id']} {mdl}: not saved ({type(e).__name__})")
        sky_store.upsert_models(path, _model_rows(per_model))
        got = next((r.get("lead") or {} for r in sky_store.read_jsonl(path) if r["date"] == day.isoformat()), {})
        echo(f"sky models {p['id']} {day.isoformat()}: " + " ".join(
            f"lead{L}={len(got.get(str(L), {}))}" for L in sh.LEADS))
    echo(f"sky models: {calls} Open-Meteo calls, {weight:.1f} weighted by the pricing rule"
         + (f", failed {','.join(failed)}" if failed else "") + f"; {om.usage_summary()}")
    return {"calls": calls, "weight": weight, "failed": failed}


# --- backfill ----------------------------------------------------------------------

def cache_model_days(pid: str, model: str, lat: float, lon: float, days: list[dt.date],
                     cache: Path = CACHE) -> dict[dt.date, dict[str, float]]:
    """Days the research cache covers (its hours reach the end of the PST day and some lead
    has a value): date -> str(lead) -> daylit cloud."""
    path = cache / "om" / f"{pid}__{model}.json"
    if not path.exists():
        return {}
    hourly = json.loads(path.read_text()).get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        return {}
    last = times[-1][:13]
    series = lead_series(hourly)
    out = {}
    for d in days:
        if f"{(d + dt.timedelta(days=1)).isoformat()}T07" > last:
            continue
        v = daylit_by_lead(series, lat, lon, d)
        if v:
            out[d] = v
    return out


def cache_goes(cache: Path = CACHE):
    """(acm, dsr, last cached date) from the research cache's GOES-18 files, or None."""
    if not (cache / "goes" / "acm.jsonl").exists():
        return None
    import sky_experiments as se
    acm, dsr = se.goes_samples()
    keys = [k for pts in acm.values() for k in pts]
    return acm, dsr, (dt.date.fromisoformat(max(keys)[:10]) if keys else None)


def goes_row(g_res: dict, day: dt.date, expected: int) -> dict:
    return {
        "date": day.isoformat(),
        "source": "goes",
        "cloud": round(g_res["cloud"], 1),
        "cls": g_res["cls"],
        "sun": g_res["sun"],
        "word": g_res["word"],
        "sun_dsr": g_res["sun_dsr"],
        "hours": g_res["hours"],
        "scans_missing": expected - g_res["hours"],
    }


def read_goes_day(day: dt.date, places: list[dict], read_hour_fn, deadline: float, clock) -> tuple[dict, dict, bool]:
    """GOES-18 cloud mask (and radiation) at every daylit hour of one PST day for all places."""
    pts = [{"id": p["id"], "lat": p["lat"], "lon": p["lon"]} for p in places]
    slots = sorted({(t.date(), t.hour) for p in places
                    for t in sky.local_day_times(p["lat"], p["lon"], day, sky_truth.MIN_ELEV)})
    acm: dict[str, dict[str, float]] = {p["id"]: {} for p in places}
    dsr: dict[str, dict[str, float]] = {p["id"]: {} for p in places}
    for slot_day, slot_hour in slots:
        if clock() >= deadline:
            return acm, dsr, True
        try:
            rec = read_hour_fn(slot_day, slot_hour, pts, need_acm=True)
        except Exception:
            continue
        k = rec.get("time") or f"{slot_day.isoformat()}T{slot_hour:02d}:00"
        for pid, v in (rec.get("ACM") or {}).items():
            if pid in acm and v and v.get("pct") is not None and v["n"] >= max(MIN_PIXELS, v["of"] // 2):
                acm[pid][k] = v["pct"]
        for pid, v in (rec.get("DSR") or {}).items():
            if pid in dsr and v and v.get("wm2") is not None and v["n"] >= 3:
                dsr[pid][k] = v["wm2"]
    return acm, dsr, False


def backfill(days_back: int, *, today: dt.date | None = None, config_dir: Path = wxc_places.CONFIG,
             store_dir: Path = ROOT / "data" / "store", cache: Path = CACHE, fetch_json=None,
             read_hour_fn=None, max_minutes: float = 60.0, clock=time.monotonic, echo=print) -> int:
    """Fill the last `days_back` days (ending yesterday PST) of models.jsonl and of the
    GOES-18 truth rows for the four places: cache first, then live calls for the rest."""
    last = today - dt.timedelta(days=1) if today else default_day()
    days = [last - dt.timedelta(days=k) for k in range(days_back - 1, -1, -1)]
    cfg = sources_cfg(config_dir)
    pool = cfg["deterministic_pool"]
    places = four_places(config_dir)
    calls, weight, failed = 0, 0.0, []
    for p in places:
        per_model = {}
        for mdl in pool:
            have = cache_model_days(p["id"], mdl, p["lat"], p["lon"], days, cache)
            missing = [d for d in days if d not in have]
            if missing:
                calls += 1
                weight += call_weight(len(sh.LEADS), (missing[-1] - missing[0]).days + 2)
                try:
                    got = fetch_model_days(p, mdl, cfg, missing[0], missing[-1], fetch_json)
                    have.update({d: v for d, v in got.items() if d in missing})
                except Exception as e:
                    failed.append(f"{p['id']}/{mdl}")
                    echo(f"backfill models {p['id']} {mdl}: not fetched ({type(e).__name__})")
            per_model[mdl] = have
        rows = _model_rows(per_model)
        sky_store.upsert_models(store_dir / p["id"] / "sky" / "models.jsonl", rows)
        echo(f"backfill models {p['id']}: {len(rows)} of {len(days)} days")

    cached = cache_goes(cache)
    read_hour_fn = read_hour_fn or goes.read_hour
    deadline = clock() + max_minutes * 60
    live_reads, timed_out = 0, False
    for p in places:
        path = store_dir / p["id"] / "sky" / "truth.jsonl"
        known = {r["date"] for r in sky_store.read_jsonl(path) if r.get("source") == "goes"}
        rows = []
        for d in days:
            if d.isoformat() in known:
                continue
            expected = len(sky.local_day_times(p["lat"], p["lon"], d, sky_truth.MIN_ELEV))
            if cached and cached[2] and d <= cached[2]:
                g = sky_truth.goes_day(cached[0].get(p["id"], {}), p["lat"], p["lon"], d,
                                       dsr=cached[1].get(p["id"]))
                if g is not None:
                    rows.append(goes_row(g, d, expected))
        _upsert_jsonl(path, rows, lambda r: (r["date"], r["source"]))
    # days past the cache: read the scans once for all four places
    todo = [d for d in days if not (cached and cached[2] and d <= cached[2])]
    for d in todo:
        need = [p for p in places if d.isoformat() not in
                {r["date"] for r in sky_store.read_jsonl(store_dir / p["id"] / "sky" / "truth.jsonl")
                 if r.get("source") == "goes"}]
        if not need:
            continue
        acm, dsr, timed_out = read_goes_day(d, need, read_hour_fn, deadline, clock)
        live_reads += 1
        for p in need:
            expected = len(sky.local_day_times(p["lat"], p["lon"], d, sky_truth.MIN_ELEV))
            g = sky_truth.goes_day(acm[p["id"]], p["lat"], p["lon"], d, dsr=dsr[p["id"]])
            if g is not None and not timed_out:
                _upsert_jsonl(store_dir / p["id"] / "sky" / "truth.jsonl", [goes_row(g, d, expected)],
                              lambda r: (r["date"], r["source"]))
        if timed_out:
            echo(f"backfill truth: stopped at {d.isoformat()} after {max_minutes:g} minutes")
            break
    for p in places:
        n = sum(1 for r in sky_store.read_jsonl(store_dir / p["id"] / "sky" / "truth.jsonl")
                if r.get("source") == "goes" and days[0].isoformat() <= r["date"] <= days[-1].isoformat())
        echo(f"backfill truth {p['id']}: {n} of {len(days)} days with GOES-18 truth")
    echo(f"backfill: {calls} Open-Meteo calls, {weight:.1f} weighted by the pricing rule, "
         f"{live_reads} days of GOES-18 scans read live" + (f", failed {','.join(failed)}" if failed else "")
         + f"; {om.usage_summary()}")
    return 0



def run(
    *,
    day: dt.date | None = None,
    config_dir: Path = wxc_places.CONFIG,
    store_dir: Path = ROOT / "data" / "store",
    public_dir: Path = ROOT / "public",
    read_hour_fn=None,
    fetch_eccc_fn=None,
    max_minutes: float = 6.0,
    clock=time.monotonic,
    fetch_json_fn=None,
    models: bool = True,
) -> int:
    try:
        live_places = wxc_places.selected(config=config_dir)
        live_ids = {p["id"] for p in live_places}
        # the four starting places always get GOES-18 truth: every place's habit fix uses them
        truth_places = live_places + [p for p in four_places(config_dir) if p["id"] not in live_ids]
    except Exception as e:
        print(f"sky_nightly: cannot read places config: {e}", file=sys.stderr)
        return 1

    target_day = day or default_day()
    read_hour_fn = read_hour_fn or goes.read_hour
    fetch_eccc_fn = fetch_eccc_fn or fetch_eccc_features

    place_times = {
        p["id"]: sky.local_day_times(p["lat"], p["lon"], target_day, sky_truth.MIN_ELEV)
        for p in truth_places
    }
    start_t = clock()
    acm, dsr, timed_out = read_goes_day(target_day, truth_places, read_hour_fn,
                                        start_t + max_minutes * 60, clock)

    eccc_terms: dict[str, str] = {}
    eccc_err = None
    if any(p["id"] == "terrace" for p in live_places):
        try:
            for feat in fetch_eccc_fn(target_day):
                props = feat.get("properties") or {}
                utc_date = props.get("UTC_DATE")
                if utc_date:
                    eccc_terms[utc_date[:13] + ":00"] = props.get("WEATHER_ENG_DESC")
        except Exception as e:
            eccc_err = str(e)

    for p in truth_places:
        pid = p["id"]
        truth_rows = []
        expected = len(place_times[pid])
        g_res = sky_truth.goes_day(acm[pid], p["lat"], p["lon"], target_day, dsr=dsr[pid])
        scans_missing = expected - (g_res["hours"] if g_res else 0)
        if g_res is not None:
            truth_rows.append(goes_row(g_res, target_day, expected))

        obs_days_saved = []
        if pid == "terrace" and not eccc_err:
            for d_obs in (target_day - dt.timedelta(days=1), target_day):
                o_res = sky_truth.observer_day(
                    eccc_terms, p["lat"], p["lon"], d_obs,
                    dsr=dsr[pid] if d_obs == target_day else None,
                )
                if o_res is not None:
                    obs_days_saved.append(d_obs.isoformat())
                    truth_rows.append({
                        "date": d_obs.isoformat(),
                        "source": "observer",
                        "cloud": round(o_res["cloud"], 1),
                        "cls": o_res["cls"],
                        "sun": o_res["sun"],
                        "word": o_res["word"],
                        "sun_dsr": o_res["sun_dsr"],
                        "hours": o_res["hours"],
                        "scans_missing": 0,
                    })

        _upsert_jsonl(
            store_dir / pid / "sky" / "truth.jsonl",
            truth_rows,
            lambda r: (r["date"], r["source"]),
        )
        n_issued = _record_issued(public_dir, store_dir, pid) if pid in live_ids else 0

        goes_part = (
            f"goes={g_res['word']}({g_res['cloud']:.1f}%,{g_res['hours']}h,miss={scans_missing})"
            if g_res is not None
            else f"goes=missing(miss={scans_missing})"
        )
        extra = ""
        if pid == "terrace":
            extra = f" obs={','.join(obs_days_saved) or 'none'}" + (f" eccc_err={eccc_err}" if eccc_err else "")
        if timed_out:
            extra += " timeout"
        print(f"sky {pid} {target_day.isoformat()}: {goes_part} issued={n_issued}{extra}")

    if models:
        try:
            save_models(target_day, config_dir=config_dir, store_dir=store_dir, fetch_json=fetch_json_fn)
        except Exception as e:
            print(f"sky models: not saved tonight ({type(e).__name__}: {e})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--day", help="PST date YYYY-MM-DD (default: yesterday PST)")
    ap.add_argument("--max-minutes", type=float, default=6.0, help="stop GOES reads after N minutes")
    ap.add_argument("--backfill", type=int, metavar="DAYS",
                    help="fill the last DAYS days of models.jsonl and GOES-18 truth (cache first), then stop")
    args = ap.parse_args()
    day = dt.date.fromisoformat(args.day) if args.day else None
    if args.backfill:
        return backfill(args.backfill, today=day + dt.timedelta(days=1) if day else None,
                        max_minutes=max(args.max_minutes, 60.0))
    return run(day=day, max_minutes=args.max_minutes)


if __name__ == "__main__":
    raise SystemExit(main())
