"""Accuracy scoreboard: our replayed forecast against other published forecasts on the same station days, by the rules written in
docs/ALGORITHM.md ("Accuracy scoreboard", 25 Dec 2026, before any score). Writes docs/research/scoreboard/results.md.

  uv run python backend/scripts/scoreboard.py --data <folder> --nbe <bulletin folder> [--start 2024-11-01] [--end ...] [--workers 8]

--data holds forecasts.csv.gz, truth.csv.gz and station_hours.csv.gz. --nbe is the folder nbm_archive.py saved to; the rules
need its 00, 12 and 18 UTC runs (--hours 0 12 18). Station names in the bulletins: config/nbm_stations.csv.

A new competitor is one Competitor(name, licence, forecasts) in COMPETITORS. forecasts(data) returns the columns station
(ECCC climate id), day (climate day), lead, issued (UTC), high, low (deg C). High and low may come from different runs: give two
rows, each with the other value missing. A day one competitor lacks is dropped for all, so score a competitor with a short
record in its own run (--only).
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "scripts")]
import nbe  # noqa: E402
import wet_day  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc.daily import CLIMATE_DAY_OFFSET_H, MIN_HOURS  # noqa: E402

OUT = ROOT / "docs" / "research" / "scoreboard" / "results.md"
STATIONS = ROOT / "config" / "nbm_stations.csv"
LEADS = (1, 2, 3, 5)
VALUES = {"high": "tmax", "low": "tmin"}
KEY = ["station", "day", "lead"]
CLOSE_C = 2.0
DRAWS, SEED = 10000, 42
MIN_DAYS = 90                                   # the rule's own bar for quoting; under it no win or loss is named
CHECKS = 5000                                   # replayed values compared with the live per-issue code, at most
NBM_WINDOW = {"high": (12, 30), "low": (0, 18)}  # hours after 00 UTC of the climate day, both ends included (NOAA's text card)
SEASONS = ("Winter (Dec to Feb)", "Spring (Mar to May)", "Summer (Jun to Aug)", "Autumn (Sep to Nov)")


# --- inputs ------------------------------------------------------------------

@dataclass
class Data:
    forecasts: pd.DataFrame                     # station, date, model, lead, tmax, tmin, pcp
    truth: pd.DataFrame                         # station, date, tmax, tmin, pcp
    hours: pd.DataFrame                         # station, hour_utc, obs_temp
    names: dict[str, str] = field(default_factory=dict)        # ECCC climate id -> bulletin name, confirmed ones only
    bulletins: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=nbe.COLUMNS))
    files: dict = field(default_factory=dict)   # issue time -> "" or why the file was refused

    def table(self, station: str, lead: int, value: str) -> tuple[pd.DataFrame, pd.Series]:
        """One column per source and the station's record, on a calendar without gaps (the windows count rows)."""
        f = self.forecasts[(self.forecasts.station == station) & (self.forecasts.lead == lead)]
        o = self.truth[self.truth.station == station].set_index("date")[value]
        if f.empty or o.empty:
            return pd.DataFrame(), pd.Series(dtype=float)
        days = pd.date_range(min(f.date.min(), o.index.min()), max(f.date.max(), o.index.max()))
        return f.pivot(index="date", columns="model", values=value).reindex(days), o.reindex(days)


def load(folder: Path, bulletins: Path | None = None, stations: Path = STATIONS, workers: int | None = None) -> Data:
    f, t, h = (pd.read_csv(folder / f"{n}.csv.gz", dtype={"station": str}, parse_dates=[c])
               for n, c in (("forecasts", "date"), ("truth", "date"), ("station_hours", "hour_utc")))
    if h.duplicated(["station", "hour_utc"]).any():
        raise ValueError("station_hours: an hour is there twice")
    m = pd.read_csv(stations, dtype=str).dropna(subset=["nbm_station"])
    if m.eccc_id.duplicated().any() or m.nbm_station.duplicated().any():
        raise ValueError(f"{stations.name}: a station is there twice")
    d = Data(f, t, h[["station", "hour_utc", "obs_temp"]], dict(zip(m.eccc_id, m.nbm_station)))
    if bulletins:
        d.bulletins, d.files = nbe.read_archive(bulletins, {n: CLIMATE_DAY_OFFSET_H for n in d.names.values()}, workers=workers)
    return d


# --- competitors -------------------------------------------------------------

@dataclass(frozen=True)
class Competitor:
    name: str
    licence: str
    forecasts: Callable[[Data], pd.DataFrame]
    # optional: why this competitor has no value on these rows (station, day, lead, value), one text each
    why: Callable[[Data, pd.DataFrame], pd.Series] | None = None


def _from_sources(data: Data, method: Callable) -> pd.DataFrame:
    """method(F, obs, lead) -> one forecast per day, for every station, lead, high and low. The attached history does not say
    when each run was made; issued is the moment the last observation used ends, 06 UTC on the issue day."""
    out = []
    for station in data.forecasts.station.unique():
        for lead in LEADS:
            both = {}
            for name, value in VALUES.items():
                F, obs = data.table(station, lead, value)
                if len(F):
                    both[name] = method(F, obs, lead)
            if both:
                d = pd.DataFrame(both).rename_axis("day").reset_index()
                d["issued"] = d.day - pd.Timedelta(days=lead) - pd.Timedelta(hours=CLIMATE_DAY_OFFSET_H)
                out.append(d.assign(station=station, lead=lead))
    return pd.concat(out, ignore_index=True)


def our_forecast(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.Series:
    """The live method for days 1 to 5 (rule R1). Its windows end lead + 1 days before the target."""
    if lead not in cs.JOINT_LEADS:
        raise ValueError(f"lead {lead}: the replay covers days 1 to 5")
    return cs.temperature_consensus(F, obs, lead, joint=True).consensus


def plain_average(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.Series:
    return F.mean(axis=1)


def best_source(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.Series:
    """The raw forecast of the source with the smallest average miss over its last 60 days known at issue time (20 at least),
    among the sources that have a forecast for the day. A tie goes to the first name."""
    miss = cs._trailing(F.sub(obs, axis=0).abs(), lead, cs.WEIGHT_DAYS, 20).where(F.notna())
    pick = miss.fillna(np.inf).to_numpy().argmin(axis=1)
    return pd.Series(F.to_numpy()[np.arange(len(F)), pick], F.index).where(miss.notna().any(axis=1))


def nbm(high: int, low: int) -> dict[str, Callable]:
    """NBM with the high from the run of one hour (UTC) and the low from another. The lead is counted from the local date of
    issue, so the 00 UTC run belongs to the evening before its UTC date."""
    run = {"high": high, "low": low}

    def forecasts(data: Data) -> pd.DataFrame:
        b, ids = data.bulletins, {v: k for k, v in data.names.items()}
        d = [b[(pd.to_datetime(b.issued).dt.hour == run[v]) & b[v].notna()][["station", "day", "lead", "issued", v]] for v in VALUES]
        d = pd.concat(d, ignore_index=True)
        return d.assign(station=d.station.map(ids))[KEY + ["issued", "high", "low"]]

    def why(data: Data, rows: pd.DataFrame) -> pd.Series:
        hour = rows.value.map(run)
        issued = rows.day - pd.to_timedelta(rows.lead, unit="D") + pd.to_timedelta(hour + 24 * (hour == 0), unit="h")
        file = issued.map(lambda t: data.files.get(t.to_pydatetime()))
        text = pd.Series("value missing in the bulletin", rows.index)
        text = text.mask(file.fillna("").ne(""), "bulletin damaged").mask(file.isna(), "bulletin not saved")
        return text.mask(~rows.station.isin(data.names), "bulletin name of the station not confirmed")

    return {"forecasts": forecasts, "why": why}


OPEN_METEO = "Weather data by Open-Meteo.com, CC BY 4.0"
OURS = Competitor("Our forecast", OPEN_METEO, partial(_from_sources, method=our_forecast))
COMPETITORS = (
    Competitor("NBM", "NOAA, public domain", **nbm(high=0, low=18)),
    Competitor("NBM 12Z", "NOAA, public domain", **nbm(high=12, low=12)),
    Competitor("Plain average", OPEN_METEO, partial(_from_sources, method=plain_average)),
    Competitor("Best single source", OPEN_METEO, partial(_from_sources, method=best_source)),
)


def collect(c: Competitor, data: Data) -> pd.DataFrame:
    """The competitor's forecasts as station, day, lead, value (high or low), forecast; refused if they break the interface."""
    if not c.licence:
        raise ValueError(f"{c.name}: no licence given")
    d = c.forecasts(data)
    if missing := set(KEY + ["issued", "high", "low"]) - set(d.columns):
        raise ValueError(f"{c.name}: no column {', '.join(sorted(missing))}")
    d = d.melt(KEY + ["issued"], ["high", "low"], "value", "forecast").dropna(subset=["forecast"])
    if d.duplicated(KEY + ["value"]).any():
        raise ValueError(f"{c.name}: two forecasts for one station, day, lead and value")
    made = (pd.to_datetime(d.issued) + pd.Timedelta(hours=CLIMATE_DAY_OFFSET_H)).dt.normalize()
    if d.issued.isna().any() or (made > d.day - pd.to_timedelta(d.lead.astype(int), unit="D")).any():
        raise ValueError(f"{c.name}: a forecast was issued later than its lead says")
    return d.assign(lead=d.lead.astype(int))[KEY + ["value", "forecast"]]


# --- the window rule and the same days for all -------------------------------

def extremes(hours: pd.DataFrame) -> pd.DataFrame:
    """Per station and climate day: how many hourly temperatures, and whether the highest and lowest fell inside NBM's window.
    The climate day runs from after 06 UTC to 06 UTC, so the 06 UTC reading closes a day. An extreme read at several hours
    counts as inside when one of them is."""
    h = hours.dropna(subset=["obs_temp"])
    day = (h.hour_utc - pd.Timedelta(hours=1 - CLIMATE_DAY_OFFSET_H)).dt.normalize()
    h = h.assign(day=day, after=(h.hour_utc - day) / pd.Timedelta(hours=1))
    g = h.groupby(["station", "day"]).obs_temp
    out = pd.DataFrame({"n": g.count()})
    for value, (first, last) in NBM_WINDOW.items():
        extreme = g.transform("max" if value == "high" else "min")
        inside = (h.obs_temp == extreme) & h.after.between(first, last)
        out[value] = inside.groupby([h.station, h.day]).any()
    return out.reset_index()


def align(data: Data, competitors=COMPETITORS, start=None, end=None) -> pd.DataFrame:
    """Every station, day, lead and value asked for, once. reason is "" when the row counts: then the station and every
    competitor have a value. Otherwise it is the first reason found, in the order below."""
    f = data.forecasts
    first, last = pd.Timestamp(start or f.date.min()), pd.Timestamp(end or f.date.max())
    d = pd.MultiIndex.from_product([sorted(f.station.unique()), pd.date_range(first, last), LEADS, list(VALUES)],
                                   names=KEY + ["value"]).to_frame(index=False)
    truth = data.truth.rename(columns={"date": "day", "tmax": "high", "tmin": "low"})
    d = d.merge(truth.melt(["station", "day"], ["high", "low"], "value", "truth"), "left", ["station", "day", "value"])
    e = extremes(data.hours)
    d = d.merge(e[["station", "day", "n"]], "left", ["station", "day"])
    d = d.merge(e.melt(["station", "day"], ["high", "low"], "value", "inside"), "left", ["station", "day", "value"])
    everyone = (OURS, *competitors)
    if len({c.name for c in everyone}) != len(everyone):
        raise ValueError("two competitors have the same name")
    for c in everyone:
        d = d.merge(collect(c, data).rename(columns={"forecast": c.name}), "left", KEY + ["value"], validate="one_to_one")
    reason = pd.Series("", d.index)

    def leave_out(rows, text):
        rows = rows & reason.eq("")
        reason[rows] = text[rows] if isinstance(text, pd.Series) else text

    leave_out(d.truth.isna(), "no station value")
    leave_out(~d.station.isin(data.hours.station), "station has no hourly temperatures")
    leave_out(~(d.n >= MIN_HOURS), f"under {MIN_HOURS} hourly temperatures")
    leave_out(~d.inside.eq(True), "extreme outside NBM's window")
    for c in everyone:
        gone = d[c.name].isna()
        why = f"{c.name}: " + c.why(data, d[gone]) if c.why else f"{c.name}: no forecast"
        leave_out(gone, why.reindex(d.index) if isinstance(why, pd.Series) else why)
    return d.drop(columns=["n", "inside"]).assign(reason=reason)


# --- scores ------------------------------------------------------------------

def week_interval(change: pd.Series, day: pd.Series) -> tuple[float, float] | None:
    """95% interval of the mean, drawing whole weeks (Monday to Sunday) with every station in them. None for one week."""
    w = change.groupby(day.dt.to_period("W")).agg(["sum", "size"]).to_numpy()
    if len(w) < 2:
        return None
    pick = np.random.default_rng(SEED).integers(0, len(w), (DRAWS, len(w)))
    low, high = np.percentile(w[pick, 0].sum(axis=1) / w[pick, 1].sum(axis=1), [2.5, 97.5])
    return float(low), float(high)


def score(d: pd.DataFrame, names: list[str]) -> list[dict]:
    """One line per forecast on the counted rows of one lead and value. The first name is ours."""
    miss = d[names].sub(d.truth, axis=0).abs()
    days, out = d.day.nunique(), []
    for n in names:
        r = {"name": n, "station_days": len(d), "days": days, "weeks": d.day.dt.to_period("W").nunique(),
             "miss": miss[n].mean(), "close": 100 * (miss[n] <= CLOSE_C + 1e-9).mean()}
        if n != names[0]:
            change = miss[names[0]] - miss[n]
            r["change"], r["interval"] = change.mean(), week_interval(change, d.day)
            low, high = r["interval"] or (np.nan, np.nan)
            r["verdict"] = ("too few days" if days < MIN_DAYS or r["interval"] is None else
                            "ours closer" if high < 0 else "ours farther" if low > 0 else "not certain")
        out.append(r)
    return out


def rain(data: Data, counted: pd.DataFrame) -> pd.DataFrame:
    """Our own chance of a wet day (rule M, wet_day.py) on the scored station days: days and Brier score per lead."""
    d = wet_day.wet_day(data.forecasts, data.truth).rename(columns={"date": "day"})
    d = d.merge(counted[KEY].drop_duplicates(), on=KEY).merge(
        data.truth.rename(columns={"date": "day"})[["station", "day", "pcp"]].dropna(), on=["station", "day"])
    d["brier"] = (d.chance - (d.pcp >= cs.WET_MM)) ** 2
    return d.groupby("lead").brier.agg(["size", "mean"])


# --- the replay against the live per-issue code --------------------------------

def _live(data: Data, rows: list[tuple]) -> list[float]:
    """Our forecast for each (station, day, lead, value) as the live job makes it: temperature_stats, then the weighted sum."""
    out = []
    for station, day, lead, value in rows:
        F, obs = data.table(station, lead, VALUES[value])
        first = day - pd.Timedelta(days=cs.BIAS_DAYS + cs.WEIGHT_DAYS + 2 * lead + 5)  # all that the windows reach
        F, obs = F.loc[first:day], obs.loc[first:day]
        F.index, obs.index = F.index.date, obs.index.date
        s = cs.temperature_stats(F, obs, lead, (day - pd.Timedelta(days=lead)).date())
        out.append(cs.blend(F.loc[day.date()], s["habit_fix"], s["mse"], joint=s["joint"])[0])
    return out


def check_replay(data: Data, counted: pd.DataFrame, workers: int | None = None) -> tuple[int, float]:
    """Compares the replay with the live code on the counted rows (evenly spaced ones when there are more than CHECKS).
    Raises when they differ. Returns how many were compared and the largest gap."""
    if counted.empty:
        return 0, 0.0
    d = counted.iloc[np.unique(np.linspace(0, len(counted) - 1, min(CHECKS, len(counted))).astype(int))]
    parts, jobs = [g for _, g in d.groupby("station")], []
    for g in parts:
        s = g.station.iloc[0]
        own = Data(data.forecasts[data.forecasts.station == s], data.truth[data.truth.station == s], data.hours.iloc[:0])
        jobs.append((own, list(g[KEY + ["value"]].itertuples(index=False, name=None))))
    if len(d) < 100:
        live = [_live(*j) for j in jobs]
    else:
        with ProcessPoolExecutor(workers) as ex:
            live = list(ex.map(_live, *zip(*jobs)))
    gap = float(np.abs(pd.concat(parts)[OURS.name].to_numpy() - np.concatenate(live)).max())
    if not gap < 1e-6:
        raise RuntimeError(f"the replay is not the live method: largest gap {gap} deg C")
    return len(d), gap


# --- the report --------------------------------------------------------------

def _table(head: list[str], rows: list[list], left: int) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * left + "---:|" * (len(head) - left),
            *("| " + " | ".join(map(str, r)) + " |" for r in rows), ""]


def _scores(d: pd.DataFrame, names: list[str], by: list[str], head: list[str]) -> list[str]:
    rows = []
    for key, g in d.groupby(by, sort=True):
        for r in score(g, names):
            low_high = r.get("interval")
            change = "" if "change" not in r else f"{r['change']:+.2f} " + (
                f"({low_high[0]:+.2f} to {low_high[1]:+.2f})" if low_high else "(one week, no interval)")
            rows.append([*key, r["name"], r["station_days"], r["days"], r["weeks"], f"{r['miss']:.2f}", f"{r['close']:.0f}%",
                         change, r.get("verdict", "")])
    return _table(head + ["Forecast", "Station days", "Days", "Weeks", "Average miss, °C", "Within 2 °C",
                          "Ours minus it, °C (95%)", "Result"], rows, len(head) + 1)


def _left_out(d: pd.DataFrame, by: list[str], head: list[str], letters: dict[str, str]) -> list[str]:
    rows = []
    for key, g in d.groupby(by, sort=True):
        n = g.reason.value_counts()
        rows.append([*key, len(g), n.get("", 0), *(n.get(r, 0) for r in letters)])
    return _table(head + ["Asked", "Counted", *letters.values()], rows, len(head))


def report(d: pd.DataFrame, competitors, rain_scores: pd.DataFrame, checked: tuple[int, float], sample: bool = False) -> str:
    d = d.assign(season=((d.day.dt.month % 12) // 3).map(dict(enumerate(SEASONS))))
    ok, names = d[d.reason == ""], [c.name for c in (OURS, *competitors)]
    days = ok.day.nunique()
    md = ["# Accuracy scoreboard, past part (run by `backend/scripts/scoreboard.py`)", ""]
    if sample:
        md += ["**Sample data, only to show that the script runs.**", ""]
    if days < MIN_DAYS:
        md += [f"**This proves nothing.** Only {days} different days count, in {ok.day.dt.to_period('W').nunique()} weeks at "
               f"{ok.station.nunique()} station(s). The numbers below must not be quoted, for us or against us, and no win or loss is named.", ""]
    md += [f"Rules: docs/ALGORITHM.md, \"Accuracy scoreboard\" (25 Dec 2026). Asked: {d.day.min():%-d %b %Y} to {d.day.max():%-d %b %Y}, "
           f"{d.station.nunique()} stations, days 1, 2, 3 and 5 ahead. Counted: {len(ok):,} of {len(d):,} (one station, day, lead, and high or low each).", "",
           "- **Same days for everyone**: a row counts only when the station and every forecast below have a value.",
           "- **NBM**: high from its 00Z run on the evening of the issue day, low from its 18Z run on the issue day. **NBM 12Z**: both "
           "from the 12Z run of the issue day, which is older than some of the runs we use.",
           "- **Window rule**: the station's hourly temperatures must put the high between 12 and 06 UTC, the low between 00 and 18 UTC. "
           "The climate day runs from 06 to 06 UTC, so NBM's low window opens six hours before it: an evening colder than the climate "
           "day's low counts against NBM. The rules do not exclude such days.",
           "- **Ours minus it**: difference in average miss, below zero is better for us. 95% interval from 10,000 draws of whole weeks. "
           f"A win needs the whole interval below zero; a loss is one wholly above. No result is named under {MIN_DAYS} different days.",
           f"- **Our forecast** is `temperature_consensus(joint=True)`. {checked[0]:,} of its counted values were made again with the live "
           f"per-issue code (`temperature_stats`): largest gap {checked[1]:.0e} °C. The easing of lows switched on for some places "
           "(`valley_lows`, `half_cooling_lows`) is not in it.",
           "- NBM's bulletin holds whole °F, so its values carry up to 0.28 °C (0.5 °F) of rounding. The others are not rounded.", "",
           "## By lead", ""]
    md += _scores(ok, names, ["lead", "value"], ["Day", "Value"]) if len(ok) else ["No station day counts.", ""]
    for title, by in (("station", "station"), ("season", "season")):
        md += [f"## By {title}", ""]
        md += _scores(ok, names, [by, "lead", "value"], [title.capitalize(), "Day", "Value"]) if len(ok) else ["No station day counts.", ""]
    found = d.reason[d.reason != ""].value_counts()
    letters = {r: chr(65 + i) for i, r in enumerate(found.index)}
    md += ["## Days left out", "", "Each row left out has one reason, the first that applies in this order: station value, hourly "
           "temperatures, window, then each forecast in turn.", "", *(f"- **{x}**: {r} ({found[r]:,})" for r, x in letters.items()), ""]
    for by, head in ((["lead", "value"], ["Day", "Value"]), (["station", "value"], ["Station", "Value"]), (["season", "value"], ["Season", "Value"])):
        md += _left_out(d, by, head, letters)
    md += ["## Chance of a wet day (reported, not ranked)", "",
           "Brier score of our own chance of 1.0 mm (0.04 in) or more, on the station days above that have a gauge total. Lower is better.", ""]
    md += _table(["Day", "Station days", "Brier score"], [[i, int(r["size"]), f"{r['mean']:.3f}"] for i, r in rain_scores.iterrows()], 1)
    md += ["No number for NBM: its chances are for 0.01 in (0.25 mm) in 12 hours ending 00 or 12 UTC, the gauge here gives one total "
           "per climate day, and the rules do not say how to turn one into the other.", "",
           "## Sources", "", *(f"- {c.name}: {c.licence}" for c in (OURS, *competitors)),
           "- Station values: Environment and Climate Change Canada",
           "- NBM columns and windows: https://vlab.noaa.gov/web/mdl/nbm-textcard-v5.0", ""]
    return "\n".join(md)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--nbe", type=Path, required=True)
    ap.add_argument("--stations", type=Path, default=STATIONS)
    ap.add_argument("--start", help="first scored day (earlier days only warm up the windows)")
    ap.add_argument("--end")
    ap.add_argument("--only", nargs="+", choices=[c.name for c in COMPETITORS], help="competitors to score; default all")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--sample", action="store_true", help="label the result as sample data")
    a = ap.parse_args()
    data = load(a.data, a.nbe, a.stations, a.workers)
    competitors = [c for c in COMPETITORS if not a.only or c.name in a.only]
    d = align(data, competitors, a.start, a.end)
    ok = d[d.reason == ""]
    checked = check_replay(data, ok, a.workers)
    text = report(d, competitors, rain(data, ok), checked, a.sample)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text, encoding="utf-8")
    print(text)
    for problem in filter(None, data.files.values()):
        print("refused:", problem, file=sys.stderr)


if __name__ == "__main__":
    main()
