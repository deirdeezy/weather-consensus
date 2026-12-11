"""Nightly sky truth: save GOES-18 and Terrace observer sky truth plus issued sky forecasts.

Research follow-up (owner approved 11 Dec 2026): records daily sky truth to
data/store/<place>/sky/truth.jsonl and leads 1 to 3 from public/<place>.json to
data/store/<place>/sky/issued.jsonl. Nothing here is published to the app.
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
from wxc import places as wxc_places  # noqa: E402
from wxc import sky  # noqa: E402
from wxc import sky_truth  # noqa: E402
from wxc.nowcast import hour_key  # noqa: E402

ECCC_ID = "1068134"  # Terrace A (CYXT), NAV CANADA staffed
MIN_PIXELS = 5
UA = "weather-consensus (public repo; nightly sky truth)"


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
    rows = []
    for d in pub.get("days") or []:
        lead = d.get("day")
        if lead in (1, 2, 3) and d.get("date"):
            rows.append({
                "issue_date": issue_date,
                "date": d["date"],
                "lead": lead,
                "condition": d.get("condition"),
                "sky_breaks": bool(d.get("sky_breaks", False)),
            })
    _upsert_jsonl(
        store_dir / pid / "sky" / "issued.jsonl",
        rows,
        lambda r: (r["issue_date"], r["date"]),
    )
    return len(rows)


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
) -> int:
    try:
        live_places = wxc_places.selected(config=config_dir)
    except Exception as e:
        print(f"sky_nightly: cannot read places config: {e}", file=sys.stderr)
        return 1

    target_day = day or default_day()
    read_hour_fn = read_hour_fn or goes.read_hour
    fetch_eccc_fn = fetch_eccc_fn or fetch_eccc_features

    pts = [{"id": p["id"], "lat": p["lat"], "lon": p["lon"]} for p in live_places]
    place_times = {
        p["id"]: sky.local_day_times(p["lat"], p["lon"], target_day, sky_truth.MIN_ELEV)
        for p in live_places
    }
    all_slots = sorted({(t.date(), t.hour) for times in place_times.values() for t in times})

    acm: dict[str, dict[str, float]] = {p["id"]: {} for p in live_places}
    dsr: dict[str, dict[str, float]] = {p["id"]: {} for p in live_places}
    start_t = clock()
    timed_out = False

    for slot_day, slot_hour in all_slots:
        if clock() - start_t >= max_minutes * 60:
            timed_out = True
            break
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

    for p in live_places:
        pid = p["id"]
        truth_rows = []
        expected = len(place_times[pid])
        g_res = sky_truth.goes_day(acm[pid], p["lat"], p["lon"], target_day, dsr=dsr[pid])
        scans_missing = expected - (g_res["hours"] if g_res else 0)
        if g_res is not None:
            truth_rows.append({
                "date": target_day.isoformat(),
                "source": "goes",
                "cloud": round(g_res["cloud"], 1),
                "cls": g_res["cls"],
                "sun": g_res["sun"],
                "word": g_res["word"],
                "sun_dsr": g_res["sun_dsr"],
                "hours": g_res["hours"],
                "scans_missing": scans_missing,
            })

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
        n_issued = _record_issued(public_dir, store_dir, pid)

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

    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--day", help="PST date YYYY-MM-DD (default: yesterday PST)")
    ap.add_argument("--max-minutes", type=float, default=6.0, help="stop GOES reads after N minutes")
    args = ap.parse_args()
    day = dt.date.fromisoformat(args.day) if args.day else None
    return run(day=day, max_minutes=args.max_minutes)


if __name__ == "__main__":
    raise SystemExit(main())
