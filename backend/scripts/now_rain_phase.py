"""Offline evidence for docs/research/now_rain_phase_14dec.md. Run from the repo root.

Read the pinned data tree without checking it out. Print Markdown to stdout.
"""
import json
import subprocess
import sys
from datetime import datetime
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import hourly, nowcast, obs, phase, swob_archive

DATA = "0e8c2d725999c6d8ec68cedbf5ddf764666a0539:kitimat/"
LABELS = {
    "ecmwf_ifs": "IFS", "ecmwf_aifs025_single": "AIFS", "gfs_seamless": "GFS",
    "gem_seamless": "GEM", "icon_seamless": "ICON", "ukmo_seamless": "UK",
    "jma_seamless": "JMA", "cma_grapes_global": "CMA", "meteofrance_seamless": "MF",
}
DAY = "2026-12-14T"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


@cache
def read(path):
    return json.loads(git("show", DATA + path))


def lines(path):
    return map(json.loads, git("show", DATA + path).splitlines())


def row(*values):
    print("|", " | ".join("?" if v is None else str(v) for v in values), "|")


def table(*labels):
    print()
    row(*labels)
    row(*[":-:" for _ in labels])


def station():
    fields = read("swob/fields.json")
    table("UTC", "Air", "RH", "Tw", "Weigh", "Bucket", "Depth")
    for rec in lines("swob/hourly-2026-12.jsonl"):
        if rec["t"] < DAY + "04" and not "2026-12-12T21" <= rec["t"] < "2026-12-13T10":
            continue
        p, _ = swob_archive.expand(rec, fields)
        assert p["msc_id-value"] == "1064324"
        air, rh = obs._num(p, "air_temp"), obs._num(p, "rel_hum")
        tw = obs._flagged(p, "wetblb_temp")
        if tw is None and air is not None and rh is not None:
            tw = f"{phase.wet_bulb(air, rh):.1f}c"
        row(rec["t"][8:16], air, rh, tw, obs._num(p, "pcpn_amt_pst1hr"),
            obs._num(p, "rnfl_amt_pst1hr"), obs._num_flagged(p, "avg_snw_dpth_pst5mts"))

    table("Observed", "Issued", "Air", "RH", "Tw", "Weigh", "Bucket", "Raw", "Shown", "Fallback")
    seen = set()
    for entry in lines("now_log.jsonl"):
        n = entry.get("now") or {}
        p = n.get("precip_now") or {}
        t = p.get("observed_at", "")
        if t in seen or (t < DAY + "03:56" and not "2026-12-12T22:55" <= t < "2026-12-13T02"):
            continue
        seen.add(t)
        # What would the next branch do without the minute preference?
        fallback = nowcast._station_phase(n)
        tw = f'{p["wet_bulb"]:.1f}' + ("h" if p["wet_bulb_from"] == "hourly" else "")
        row(t[8:16], entry["issued_at"][11:16], p["air_temp"], n["station_values"]["humidity"],
            tw, p["gauge_10min_mm"], p["rain_gauge_10min_mm"],
            p["phase"], n["condition"]["class"], fallback)
    assert entry["issued_at"] == DAY + "15:59:02Z"
    return entry


@cache
def paths(folder, date):
    listing = git("ls-tree", DATA + folder + date)
    return [line.split("\t", 1)[1] for line in listing.splitlines()]


def latest(folder, model, cutoff):
    for day in (14, 13, 12, 11):
        date = f"2026-12-{day}"
        if date > cutoff[:10]:
            continue
        for name in reversed(paths(folder, date)):
            if name.endswith(f"Z_{model}.json"):
                rec = read(folder + date + "/" + name)
                if rec["fetched_at"] <= cutoff:
                    return rec
    raise ValueError((model, cutoff))


def models(entry):
    # Use the latest pulls actually available by the end of each hour.
    cases = [("2026-12-12T23:00", "2026-12-12T23:17:46Z"),
             ("2026-12-13T00:00", "2026-12-12T23:56:24Z"),
             ("2026-12-13T01:00", "2026-12-13T00:56:19Z")]
    for h in range(4, 18):
        key = f"{DAY}{h:02}:00"
        cases.append((key, min(key + ":00Z", entry["issued_at"])))
    table("End UTC", *LABELS.values(), "Wet", "Zero snow")
    for key, cutoff in cases:
        cells, sources = [], {}
        wet = zero = 0
        for model in LABELS:
            rec = latest("", model, cutoff)
            extra = latest("hourly/", model, cutoff)
            assert rec["fetched_at"] == extra["fetched_at"], (key, model)
            h = rec["response"]["hourly"]
            src = {k: nowcast._series(h, v) for k, v in
                   [("temp", "temperature_2m"), ("precip", "precipitation"),
                    ("snowfall", "snowfall"), ("cloud", "cloud_cover"), ("rh", "relative_humidity_2m")]}
            sources[model] = src
            code = nowcast._series(extra["response"]["hourly"], "weather_code").get(key)
            p, s = src["precip"].get(key), src["snowfall"].get(key)
            if p is not None and p >= nowcast.WET_MM:
                wet += 1
                zero += s == 0
            cells.append("/".join("?" if x is None else f"{x:g}" for x in (p, s, code)))
            if key == DAY + "16:00":
                assert read("state.json")[model]["fetched_at"] == rec["fetched_at"]
                assert entry["strip"][0]["by_source"][model][1:3] == [p, s]
        row(key[8:], *cells, wet, zero)
        if key == DAY + "16:00":
            snapshot = sources
    replay(entry, snapshot)


def replay(entry, sources):
    block = read("now.json")
    n = entry["now"]
    path = ROOT / "data/cache/kitimat-live-1559Z.json"
    if path.exists():
        saved = json.loads(path.read_text())
        assert saved["issued_at"] == entry["issued_at"]
        for k in ("precip_now", "condition", "station_values", "basis"):
            assert saved["now"][k] == n[k]
    fixes = hourly.phase_fixes(sources, read("scores.json"), 1)
    stamp = int(datetime.fromisoformat(entry["issued_at"]).timestamp())
    fc = nowcast.now_forecast(sources, stamp, fixes)
    got = nowcast.with_condition(block, sources, stamp, fixes=fixes, station_values=n)
    assert block["precip_now"] == n["precip_now"]
    assert got["condition"] == n["condition"]
    assert all(got["basis"][k] == n["basis"][k] for k in ("falling", "phase", "condition"))
    print("Replay", len(fixes), "fixes", fc, got["condition"])
    print("Computed Tw if SWOB Tw absent", phase.wet_bulb(block["temp"], block["humidity"]))

    # Before the minute calculation was added, this issue used hourly Tw.
    old = json.loads(git("show", "03372123:kitimat/now.json"))
    assert all(old["values_from"][k] == "minute" for k in ("temp", "humidity"))
    tw = round(float(phase.wet_bulb(old["temp"], old["humidity"])), 1)
    pn = dict(old["precip_now"], wet_bulb=tw, wet_bulb_from="minute")
    cond, _ = nowcast.condition({"precip_now": pn}, None, station_values=old)
    print("12 Dec 22:55 with minute calculation", tw, cond["class"])


if __name__ == "__main__":
    models(station())
