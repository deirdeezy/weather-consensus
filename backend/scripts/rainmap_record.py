"""Rain weights learned from ECCC's rain maps where there is no gauge (docs/ALGORITHM.md, 23 Dec 2026).

    uv run python backend/scripts/rainmap_record.py fetch    # forecasts at the five Ministry gauges
    WXC_HISTORY=<folder with rdpa/ and bcenv/PRECIP.csv> uv run python backend/scripts/rainmap_record.py
Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of
Environment and Climate Change Canada, and the Open Government Licence - British Columbia.
"""
import datetime as dt
import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import backtest as bt  # noqa: E402
import history_fetch as hf  # noqa: E402
import rain_amount as ra  # noqa: E402
import rain_regime as rr  # noqa: E402
import snow_depth as sd  # noqa: E402
from nearby_record import ARCHIVE, one_source  # noqa: E402
from wxc import consensus as cs, openmeteo as om, score  # noqa: E402

OUT = ROOT / "docs/research/rainmap_record"
GAUGES = {"0550502": ("Williams Lake", 52.14428, -122.150391), "E262779": ("Grand Forks", 49.0147, -118.4269),
          "E290310": ("Elkford", 50.0077944, -114.93342), "E295949": ("Endako", 54.034444, -125.095833),
          "E304453": ("Attachie", 56.231213, -121.41944)}
OWN = {"kitimat": "kitimat", "terrace": "terrace-airport", "squamish": "squamish", "powell-river": "powell-river",
       "victoria": "victoria", "vancouver": "vancouver"}  # our name: the map file's name
FIRST, LEADS = pd.Timestamp("2025-09-01"), range(1, 8)
SPANS = [(dt.date(2025, 4, 25), dt.date(2025, 12, 31)), (dt.date(2026, 1, 1), dt.date(2026, 12, 20))]


def rain_map(name):
    s = pd.Series(json.loads((hf.CACHE / f"rdpa/{name}.json").read_text()), dtype=float)
    s.index = pd.to_datetime(s.index).date
    return s.sort_index()


def ministry():
    d = pd.read_csv(hf.CACHE / "bcenv/PRECIP.csv", usecols=["DATE_PST", "EMS_ID", "RAW_VALUE"], dtype=str)
    d["mm"] = pd.to_numeric(d.RAW_VALUE, errors="coerce")
    # Hour ending, PST. The climate day ends at 06 UTC, 22:00 PST, so hours ending 23:00 and 24:00 belong to the next.
    d["day"] = (pd.to_datetime(d.DATE_PST) + pd.Timedelta(hours=1, minutes=59)).dt.date
    d = d.dropna(subset=["mm"]).drop_duplicates(["EMS_ID", "DATE_PST"])
    g = d.groupby(["EMS_ID", "day"]).mm.agg(["sum", "size"])
    return {c: g.loc[c]["sum"][g.loc[c]["size"] >= 23] for c in GAUGES}


def fetch():
    recent = []
    for c, (_, lat, lon) in GAUGES.items():
        for span in SPANS:
            for m in sd.POOL:
                if not (fit := sd.model_span(m, span)):
                    continue
                path = hf.CACHE / "om" / c / f"rain_{m}_{fit[0]}.json.gz"
                if path.exists():
                    continue
                cost = sd.weighted_cost(2 * len(LEADS), *fit)
                hf.wait_for(cost)
                sd.throttle(recent, cost)
                url = om.previous_runs_url(lat, lon, None, sd.DOCS_IDS.get(m, m), str(fit[0]), str(fit[1]), leads=LEADS,
                                           variables=("temperature_2m", "precipitation")).replace("elevation=None&", "")
                for wait in (30, 60, 300, 900, None):
                    try:
                        with urllib.request.urlopen(url, timeout=240) as r:
                            hf.save(path, json.load(r))
                        break
                    except Exception as e:
                        print(path.name, e, flush=True)
                        if wait is None:
                            raise
                        time.sleep(wait)
                print(dt.datetime.now().strftime("%H:%M"), c, path.name, flush=True)


def fetched(c):
    out = {}
    for m in sd.POOL:
        parts = [score.previous_runs_daily(json.loads(gzip.open(p).read()))
                 for p in sorted((hf.CACHE / "om" / c).glob(f"rain_{m}_*.json.gz"))]
        if parts:
            out[m] = {L: pd.concat([d[L] for d in parts if L in d]) for L in LEADS if any(L in d for d in parts)}
            out[m] = {L: f[~f.index.duplicated()] for L, f in out[m].items()}
    return out


def rules(models, record, lead, days):
    """P0, and the shipped rain method with `record` as the only truth it sees."""
    F, hi, lo = (bt.frame(models, lead, v, days) for v in ("pcp", "tmax", "tmin"))
    record = record.reindex(days)
    learned = cs.rain_consensus(F, record, lead)
    vote = (F >= cs.WET_MM).astype(float).where(F.notna())
    temp = ((hi + lo) / 2).median(axis=1)
    return pd.DataFrame({"P0": F.mean(axis=1), "M1": learned.consensus, "M2": rr.rule_w(learned.consensus, temp, record, lead),
                         "P0c": vote.mean(axis=1), "M1c": learned["pop"].where(learned.consensus.notna()), "temp": temp})


def place_rows(name, models, truth, record, own=None):
    days, out = pd.date_range("2025-05-02", "2026-12-20").date, []
    for lead in LEADS:
        if not any("pcp" in d.get(lead, ()) for d in models.values()):
            continue
        x = rules(models, record, lead, days)
        x["map_mm"], x["obs"] = record.reindex(days), truth.reindex(days)
        if own is not None:
            g = rules(models, own, lead, days)
            x["G"], x["Gc"] = g.M2, g.M1c
        out.append(x.assign(date=pd.to_datetime(days), lead=lead, place=name))
    return pd.concat(out).query("date >= @FIRST").reset_index(drop=True) if out else pd.DataFrame()


def interval(d, dates):
    g = d.groupby((dates - FIRST).dt.days // 7).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(0).integers(0, len(g), (1000, len(g)))
    return np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])


def table(rows, extra="G"):
    """Lines and verdicts for one set of places. `extra` is a report-only rule."""
    amount = ["P0", "M1", "M2"] + ([extra] if extra in rows else [])
    chance = ["P0c", "M1c"] + ([extra + "c"] if extra + "c" in rows else [])
    x = rows[rows.lead <= 5].dropna(subset=amount + ["obs"])
    y = rows.dropna(subset=chance + ["obs"])
    lines, ok = [f"Amount, days 1 to 5, {len(x):,} forecasts:", "", "| Rule | Miss | 10 mm or more fell | Total over truth | Change, 95% interval | Worst place | Verdict |",
                 "|---|---:|---:|---:|---|---:|---|"], {}
    miss, big = {p: (x[p] - x.obs).abs() for p in amount}, x.obs >= 10
    for p in amount:
        d, (lo, hi) = miss[p] - miss["P0"], interval(miss[p] - miss["P0"], x.date)
        by = miss[p].groupby(x.place).mean() / miss["P0"].groupby(x.place).mean() - 1
        ok[p] = hi < 0 and by.max() <= 0.02 and d[big].mean() <= 0.1
        verdict = {"P0": "live", extra: "report only"}.get(p, "PASS" if ok[p] else "FAIL")
        lines.append(f"| {p} | {miss[p].mean():.3f} mm ({miss[p].mean() / 25.4:.3f} in) | {miss[p][big].mean():.2f} mm | {x[p].sum() / x.obs.sum():.2f} | "
                     f"{d.mean():+.3f} ({lo:+.3f} to {hi:+.3f}) | {by.max():+.1%} | {verdict} |")
    ok["M2"] = ok["M2"] and miss["M2"].mean() <= miss["M1"].mean() and abs(x.M2.sum() / x.obs.sum() - 1) <= abs(x.M1.sum() / x.obs.sum() - 1)
    wet = y.obs >= cs.WET_MM
    b = {p: (y[p] - wet) ** 2 for p in chance}
    lines += ["", f"Chance, days 1 to 7, {len(y):,} forecasts, wet {wet.mean():.0%}:", "", "| Rule | Brier | Right side of 50% | Change, 95% interval | Worst place | Verdict |", "|---|---:|---:|---|---:|---|"]
    for p in chance:
        d, (lo, hi) = b[p] - b["P0c"], interval(b[p] - b["P0c"], y.date)
        worst = d.groupby(y.place).mean().max()
        ok[p] = hi < 0 and worst <= 0.005
        verdict = {"P0c": "live", extra + "c": "report only"}.get(p, "PASS" if ok[p] else "FAIL")
        lines.append(f"| {p[:-1]} | {b[p].mean():.4f} | {((y[p] >= .5) == wet).mean():.1%} | {d.mean():+.4f} ({lo:+.4f} to {hi:+.4f}) | {worst:+.4f} | {verdict} |")
    lines += ["", "| Place | " + " | ".join(f"Miss {p}" for p in amount) + " | " + " | ".join(f"Brier {p[:-1]}" for p in chance) + " |", "|---|" + "---:|" * (len(amount) + len(chance))]
    for n in rows.place.unique():
        lines.append(f"| {n} | " + " | ".join(f"{miss[p][x.place == n].mean():.2f}" for p in amount) + " | " + " | ".join(f"{b[p][y.place == n].mean():.4f}" for p in chance) + " |")
    lines += ["", "| Day | " + " | ".join(f"Miss {p}" for p in amount) + " |", "|---|" + "---:|" * len(amount)]
    lines += [f"| {L} | " + " | ".join(f"{miss[p][x.lead == L].mean():.2f}" for p in amount) + " |" for L in sorted(x.lead.unique())]
    return lines, ok


def part_a(gauge):
    lines, same, ratios = ["| Gauge | Days | Same side of 1 mm | Average gap | Gauge a day | Map over gauge |", "|---|---:|---:|---:|---:|---:|"], [], []
    for c, (name, *_) in GAUGES.items():
        z = pd.concat([rain_map(c), gauge[c]], axis=1, keys=["m", "g"]).dropna()
        side = (z.m >= 1) == (z.g >= 1)
        same.append(side)
        ratios.append(z.m.sum() / z.g.sum())
        lines.append(f"| {name} | {len(z)} | {side.mean():.0%} | {(z.m - z.g).abs().mean():.2f} mm | {z.g.mean():.2f} mm | {ratios[-1]:.2f} |")
    share = pd.concat(same).mean()
    return lines + ["", f"All five: same side on {share:.1%} of days."], share >= 0.85 and sum(0.8 <= r <= 1.25 for r in ratios) >= 4


def main():
    gauge = ministry()
    verdict = lambda ok: "PASS" if ok else "FAIL"
    lines, a = part_a(gauge)
    text = ["# Rain weights learned from ECCC's rain maps", "", "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`.", "", f"## A. The map against Ministry gauges: {verdict(a)}", "", *lines, ""]
    rows, airport = [], None
    for name, file in OWN.items():
        obs, models = ra.inputs(name, False)
        airport = obs.pcp if name == "terrace" else airport
        rows.append(place_rows(name, models, obs.pcp, rain_map(file), obs.pcp))
    lines, ok = table(pd.concat(rows))
    text += ["## B. Forecasts at places with an ECCC gauge", "", "G is the full method with the place's own gauge as its record, the best that could be hoped for.", "", *lines, ""]
    have = {c: fetched(c) for c in GAUGES}
    if all(have.values()):
        lines, ok = table(pd.concat(place_rows(GAUGES[c][0], have[c], gauge[c], rain_map(c), gauge[c]) for c in GAUGES))
        text += ["## C. Forecasts at the Ministry gauges (decides)", "", *lines, ""]
    else:
        text += ["## C. Forecasts at the Ministry gauges (decides)", "", "Not run yet: waiting for the forecast download.", ""]
    lake = dict(map(one_source, sorted(x for x in (ARCHIVE / "lakelse-lake").iterdir() if x.is_dir())))
    x = place_rows("Lakelse Lake", lake, rain_map("lakelse-lake"), rain_map("lakelse-lake"), airport)
    every, _ = table(x.drop(columns=["G", "Gc"]))
    lines, _ = table(x.rename(columns={"G": "N", "Gc": "Nc"}), "N")
    text += ["## Lakelse Lake against the map itself (report only)", "", "The map judges here, so this favours M1 and M2. The saved forecasts have rain for days 1, 3 and 7 only.", "", *every, "",
             "### Only the days when Terrace airport's gauge also exists", "", "N keeps the record at Terrace airport's gauge.", "", *lines, "",
             "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada, "
             "and the Open Government Licence - British Columbia.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(text))
    print("\n".join(text))


if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["fetch"] else main()
