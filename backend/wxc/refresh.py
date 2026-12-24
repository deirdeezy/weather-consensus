"""Hourly refresh: pull only the sources that posted a new run.

1. Read Open-Meteo model-update metadata for every source. These calls do not
   count toward the API limits (https://open-meteo.com/en/docs/model-updates).
2. A source is new when any of its metadata paths shows a run newer than the
   one we last pulled, and that run has been on the API for 10 minutes
   (Open-Meteo's advice on the same page).
3. Pull each new source once (live forecast or Ensemble API; an ensemble
   with "api": "forecast" in config/sources.json, the NOAA HGEFS mean, comes
   from the live forecast API with the ensembles' two variables and is still
   stored and scored as an ensemble, with no weight), save the raw
   answer under data/store/<place>/<YYYY-MM-DD>/, then record the run in
   data/store/<place>/state.json.
4. Every failed try and every source we could not pull is appended to
   data/store/refusals.jsonl.

If no metadata path of a source can be read, the source is pulled anyway once
our last pull (or our last check, checked_unix) is FALLBACK_HOURS old, so a
metadata outage cannot freeze us.

Guards (to-do #57, outside review 2, 30 Nov 2026):
- An answer is checked before it is saved (pull_problem): an empty, truncated
  or malformed answer is logged (kind "malformed") and counts as a failed
  source; the last good pull and state.json stay as they were. So is a run
  that lacks a coming day the saved pull has (lost_day).
- An answer identical to the saved pull (the same run fetched again, after a
  metadata outage or while the API still serves the previous run) is not
  saved and its run times are not recorded, so fetched_unix (fresh_data_at in
  the place file) does not move and the run is asked for again. It is logged
  (kind "same_run"); state.json records only checked_unix, for the fallback.

Shadow collection (from 27 Nov 2026; owner decision after the hourly and
conditions research): after each deterministic pull, one more call asks for
the extra hourly variables (openmeteo.EXTRA_VARIABLES: wind, gusts, cloud
total and layers, weather code, snowfall, humidity, visibility) for lead 0 to
144 h of that run, saved under data/store/<place>/hourly/<YYYY-MM-DD>/. Not
used by the blend, the scores or the place file: score.py and publish.py read
only the <YYYY-MM-DD>/ folders and state.json, which this never touches. A
failed extra call is logged (kind "extra") and never fails the source.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from .daily import CLIMATE_DAY_OFFSET_H, MIN_HOURS
from .places import refresh_plain
from . import openmeteo as om
from .retention import OMIT_SHADOW

AVAILABLE_WAIT_S = 600  # Open-Meteo: wait 10 minutes after availability time
FALLBACK_HOURS = 6
FORECAST_DAYS = 16  # API maximum; covers day 14 after the climate-day shift
META_TRIES = 3


def api_id(cfg: dict, source_id: str) -> str:
    """Model id to send to Open-Meteo. Data is always stored under source_id
    (the pilot key) so history stays continuous; config/sources.json docs_ids
    maps pilot keys to the ids the current docs use (same data, checked live)."""
    return cfg.get("docs_ids", {}).get(source_id, source_id)


@dataclass(frozen=True)
class Source:
    id: str  # pilot key: names the files and the history
    kind: str  # "deterministic" or "ensemble"
    meta_paths: tuple[str, ...]
    api: str = ""  # id sent to Open-Meteo
    forecast_api: bool = False  # an ensemble product served by the live forecast API (NOAA HGEFS mean)

    @property
    def api_model(self) -> str:
        return self.api or self.id

    @property
    def ensemble(self) -> bool:
        return self.kind == "ensemble"

    @property
    def ensemble_api(self) -> bool:
        """Pulled from the Ensemble API, metadata on the ensemble-api host."""
        return self.ensemble and not self.forecast_api


def sources_from_config(cfg: dict) -> list[Source]:
    out = [Source(m, "deterministic", tuple(cfg["meta_paths"][m]), api_id(cfg, m))
           for m in cfg["deterministic_pool"]]
    for m, e in cfg["ensembles"].items():
        if not m.startswith("_"):
            out.append(Source(m, "ensemble", (e["meta_path"],), api_id(cfg, m), e.get("api") == "forecast"))
    return out


def iso(unix: int) -> str:
    return dt.datetime.fromtimestamp(unix, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _usable(m) -> bool:
    return isinstance(m, dict) and all(
        isinstance(m.get(k), (int, float))
        for k in ("last_run_initialisation_time", "last_run_availability_time"))


def read_meta(sources, get, log, deadline: float | None = None, clock=time.monotonic) -> dict:
    """Metadata per (path, ensemble). None where it could not be read."""
    out: dict = {}
    for s in sources:
        for p in s.meta_paths:
            key = (p, s.ensemble_api)
            if key in out:
                continue
            if deadline is not None and clock() >= deadline:
                out[key] = None
                log(s.id, "meta", f"{p}: refresh time budget exhausted")
                continue
            try:
                m = get(om.meta_url(p, s.ensemble_api), tries=META_TRIES, log=lambda k, d: None)
            except Exception as e:
                m = None
                log(s.id, "meta", f"{p}: {e}")
            else:
                if not _usable(m):
                    log(s.id, "meta", f"{p}: unexpected metadata")
                    m = None
            out[key] = m
    return out


def decide(sources, meta: dict, state: dict, now: int) -> list[tuple[Source, dict]]:
    """Sources to pull now, each with its ready run times per metadata path."""
    todo = []
    for s in sources:
        seen = state.get(s.id, {})
        had = seen.get("runs", {})
        ready, readable = {}, False
        for p in s.meta_paths:
            m = meta.get((p, s.ensemble_api))
            if not m:
                continue
            readable = True
            if now >= m["last_run_availability_time"] + AVAILABLE_WAIT_S:
                ready[p] = int(m["last_run_initialisation_time"])
        if readable:
            new = any(t > had.get(p, 0) for p, t in ready.items())
        else:
            last = max(seen.get("fetched_unix", 0), seen.get("checked_unix", 0))
            new = now - last >= FALLBACK_HOURS * 3600
        if new:
            todo.append((s, ready))
    return todo


def pull_problem(payload) -> str | None:
    """Why a forecast or Previous Runs answer must not be saved, or None.
    It needs an hourly block with times, at least one temperature series with
    a value, and every series as long as the times (a shorter one is cut off)."""
    if not isinstance(payload, dict):
        return "answer is not a JSON object"
    h = payload.get("hourly")
    if not isinstance(h, dict):
        return "answer without an hourly block"
    times = h.get("time")
    if not isinstance(times, list) or not times:
        return "answer without hourly times"
    for k, v in h.items():
        if isinstance(v, list) and len(v) != len(times):
            return f"{k}: {len(v)} values for {len(times)} times"
    temps = [v for k, v in h.items() if k.startswith("temperature_2m") and isinstance(v, list)]
    if not temps:
        return "answer without temperatures"
    if not any(isinstance(x, (int, float)) and not isinstance(x, bool) for v in temps for x in v):
        return "answer without a temperature value"
    return None


GUARD_DAYS = (1, 2)  # climate days after today that every source reaches


def lost_day(store: Path, seen: dict, payload: dict, now: int) -> str | None:
    """Why a new run must not replace the saved one: tomorrow or the day after has too few
    hours for a daily value, and the saved pull has them. Only while that pull is under a
    day old, so a source that really stopped sending a field is not refused for ever."""
    f = seen.get("file")
    if not f or now - seen.get("fetched_unix", 0) > 24 * 3600:
        return None
    try:
        old = json.loads((store / f).read_text())["response"]["hourly"]
    except Exception:
        return None
    today = (dt.datetime.fromtimestamp(now, dt.timezone.utc) + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()
    for k in GUARD_DAYS:
        start = dt.datetime.combine(today + dt.timedelta(days=k), dt.time(0)) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
        hours = {(start + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(24)}
        for var in ("temperature_2m", "precipitation"):
            had, has = (sum(t in hours and v is not None for t, v in zip(h["time"], h.get(var) or []))
                        for h in (old, payload["hourly"]))
            if had >= MIN_HOURS > has:
                return f"{var}: {has} of 24 hours on {today + dt.timedelta(days=k)}, the saved run has {had}"
    return None


def same_answer(store: Path, seen: dict, payload: dict) -> bool:
    """True when the saved pull this state entry points to holds the same
    hourly values: the same run fetched again. Compared on the hours both
    have, because the answer's first hour moves on a day at 00 UTC."""
    f = seen.get("file")
    if not f:
        return False
    try:
        old, new = json.loads((store / f).read_text())["response"]["hourly"], payload["hourly"]
        if old == new:
            return True
        shared = set(old["time"]) & set(new["time"])
        a, b = _on_hours(old, shared), _on_hours(new, shared)
        # a day of real values: hours past a run's end are null in every run
        return a == b and sum(x is not None for x in b["temperature_2m"]) >= 24
    except Exception:
        return False


def _on_hours(hourly: dict, hours: set) -> dict:
    keep = [i for i, t in enumerate(hourly["time"]) if t in hours]
    return {k: [v[i] for i in keep] if isinstance(v, list) else v for k, v in hourly.items()}


def _write_json(path: Path, obj) -> None:
    text = json.dumps(obj, separators=(",", ":"), allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)  # never leave a half-written file


def save_raw(store: Path, place_id: str, s: Source, url: str, payload: dict,
             runs: dict, now: int) -> Path:
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    path = store / place_id / t.strftime("%Y-%m-%d") / f"{t:%H%M%S}Z_{s.id}.json"
    _write_json(path, {
        "source": s.id, "api_model": s.api_model, "kind": s.kind, "place": place_id,
        "fetched_at": iso(now),
        "runs": {p: iso(v) for p, v in runs.items()}, "url": url,
        "credit": om.CREDIT, "response": payload,
    })
    return path


EXTRA_DIR = "hourly"  # data/store/<place>/hourly/<YYYY-MM-DD>/


def save_extra(store: Path, place_id: str, s: Source, url: str, payload: dict,
               runs: dict, run_unix: int, now: int, variables=om.EXTRA_VARIABLES) -> Path:
    """Save one extra-variable pull next to (not among) the main pulls."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    path = store / place_id / EXTRA_DIR / t.strftime("%Y-%m-%d") / f"{t:%H%M%S}Z_{s.id}.json"
    start, end = om.extra_window(run_unix)
    _write_json(path, {
        "source": s.id, "api_model": s.api_model, "kind": "extra_hourly", "place": place_id,
        "fetched_at": iso(now), "run": iso(run_unix), "window": {"start": start, "end": end},
        "variables": list(variables),
        "runs": {p: iso(v) for p, v in runs.items()}, "url": url,
        "credit": om.CREDIT, "response": payload,
    })
    return path


def pull_extra(place: dict, s: Source, ready: dict, store: Path, get, log, now: int,
               variables=om.EXTRA_VARIABLES):
    """The extra hourly variables for the run just pulled. Returns the saved
    path, or None after logging why (never raises)."""
    run_unix = max(ready.values()) if ready else now  # no metadata: from now
    url = om.extra_url(place["lat"], place["lon"], place["elevation_m"], s.api_model, run_unix, variables=variables)
    try:
        payload = get(url, log=lambda k, d: log(s.id, "extra", f"{k}: {d}"))
    except Exception as e:
        log(s.id, "extra", f"gave up: {e}")
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("hourly"), dict):
        log(s.id, "extra", "answer without hourly values")
        return None
    return save_extra(store, place["id"], s, url, payload, ready, run_unix, now, variables)


def load_state(store: Path, place_id: str) -> dict:
    p = store / place_id / "state.json"
    return json.loads(p.read_text()) if p.exists() else {}


def refusal_logger(store: Path, place_id: str, echo=print):
    """log(source, kind, detail): append one line to data/store/refusals.jsonl.
    With WXC_RUNNER set (backend/ci/runner_info.sh: the runner's cloud and
    region on GitHub Actions), each line also names the runner."""
    refusals = store / "refusals.jsonl"
    runner = os.environ.get("WXC_RUNNER", "")

    def log(source: str, kind: str, detail) -> None:
        rec = {"time": iso(int(time.time())), "place": place_id, "source": source,
               "kind": kind, "detail": str(detail)[:300]}
        if runner:
            rec["runner"] = runner
        refusals.parent.mkdir(parents=True, exist_ok=True)
        with refusals.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        echo(f"  refused  {source}: {kind}: {rec['detail']}")

    return log


def refresh(place: dict, cfg: dict, store: Path, now: int | None = None,
            get=om.get_json, echo=print, dry_run: bool = False, trim_shadow: bool = False,
            deadline: float | None = None, clock=time.monotonic) -> dict:
    """One refresh pass for one place. Returns what was pulled and what failed."""
    now = int(time.time() if now is None else now)
    pid = place["id"]
    log = refusal_logger(store, pid, echo)

    sources = sources_from_config(cfg)
    if refresh_plain(place):
        sources = [source for source in sources if not source.ensemble]
    meta = read_meta(sources, get, log, deadline=deadline, clock=clock)
    state = load_state(store, pid)
    todo = decide(sources, meta, state, now)
    result = {"place": pid, "checked": len(sources), "new": [s.id for s, _ in todo],
              "pulled": [], "failed": [], "unchanged": [], "extra": [], "extra_failed": []}
    if dry_run:
        return result

    shadow_variables = om.EXTRA_VARIABLES
    if trim_shadow:
        shadow_variables = tuple(v for v in shadow_variables if v not in OMIT_SHADOW)
    for s, ready in todo:
        if deadline is not None and clock() >= deadline:
            log(s.id, "gave_up", "refresh time budget exhausted")
            result["failed"].append(s.id)
            continue
        if s.ensemble_api:
            url = om.ensemble_url(place["lat"], place["lon"], place["elevation_m"], s.api_model, FORECAST_DAYS)
        elif s.ensemble:  # an ensemble mean on the forecast API: the ensembles' two variables
            url = om.forecast_url(place["lat"], place["lon"], place["elevation_m"], s.api_model, FORECAST_DAYS)
        else:  # temperature and precipitation plus the hourly product's variables, same cost
            url = om.forecast_url(place["lat"], place["lon"], place["elevation_m"], s.api_model,
                                  FORECAST_DAYS, variables=om.MAIN_VARIABLES)
        try:
            payload = get(url, log=lambda k, d, sid=s.id: log(sid, k, d))
        except om.LimitRefused as e:
            log(s.id, "gave_up", e)
            result["failed"].append(s.id)
            continue
        except Exception as e:
            log(s.id, "error", e)
            result["failed"].append(s.id)
            continue
        problem = pull_problem(payload) or lost_day(store, state.get(s.id, {}), payload, now)
        if problem:
            log(s.id, "malformed", problem)
            result["failed"].append(s.id)
            continue
        if same_answer(store, state.get(s.id, {}), payload):
            log(s.id, "same_run", "answer identical to the saved pull; not saved, run not recorded")
            state[s.id] = {**state[s.id], "checked_unix": now}
            _write_json(store / pid / "state.json", state)
            result["unchanged"].append(s.id)
            continue
        path = save_raw(store, pid, s, url, payload, ready, now)
        had = state.get(s.id, {}).get("runs", {})
        runs = {p: max(t, had.get(p, 0)) for p, t in {**had, **ready}.items()}
        state[s.id] = {"runs": runs, "fetched_unix": now, "fetched_at": iso(now),
                       "file": str(path.relative_to(store))}
        _write_json(store / pid / "state.json", state)  # save after each pull
        result["pulled"].append(s.id)
        echo(f"  pulled   {s.id} -> {path.relative_to(store)}")
        if not s.ensemble and not refresh_plain(place):  # shadow collection: extra hourly variables
            if deadline is not None and clock() >= deadline:
                log(s.id, "extra", "skipped: refresh time budget exhausted")
                result["extra_failed"].append(s.id)
            else:
                extra = pull_extra(place, s, ready, store, get, log, now, shadow_variables)
                result["extra" if extra else "extra_failed"].append(s.id)
                if extra:
                    echo(f"  extra    {s.id} -> {extra.relative_to(store)}")
    return result
