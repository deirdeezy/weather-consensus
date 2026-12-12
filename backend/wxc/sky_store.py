"""Reading and writing the live sky word's records (data/store), around backend/wxc/sky_habit.py.

Files (docs/ALGORITHM.md, "Sky word: equal weights after the pooled habit fix"):
- data/store/<place>/sky/models.jsonl: one line per date, each deterministic
  model's daylit cloud at leads 1 to 3 (backend/scripts/sky_nightly.py).
- data/store/<place>/sky/truth.jsonl: GOES-18 (and Terrace observer) day truth
  (sky_nightly.py); only the GOES-18 rows feed the habit fix.
- data/store/<place>/sky/latest.json: the published and the shipped word for
  days 1 to 3 from the newest publish (backend/wxc/publish.py), read by
  sky_nightly.py into issued.jsonl.
- data/store/sky/trial.json: the nightly trial score and its state
  (backend/scripts/sky_trial.py); "switched_back" makes publish use the shipped rule.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from . import sky_habit as sh

TRIAL = Path("sky") / "trial.json"


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
    tmp.replace(path)


def upsert_models(path: Path, rows: list[dict]) -> int:
    """Upsert models.jsonl rows by date; a model value already there is kept unless the
    new row has one for the same lead and model. Returns the number of dates written."""
    if not rows:
        return 0
    by_date = {r["date"]: r for r in read_jsonl(path)}
    for r in rows:
        old = by_date.get(r["date"], {"date": r["date"], "lead": {}})
        lead = {L: dict(v) for L, v in (old.get("lead") or {}).items()}
        for L, vals in (r.get("lead") or {}).items():
            lead.setdefault(L, {}).update({m: v for m, v in vals.items() if v is not None})
        by_date[r["date"]] = {**old, **{k: v for k, v in r.items() if k != "lead"}, "lead": lead}
    write_jsonl(path, [by_date[d] for d in sorted(by_date)])
    return len(rows)


def sky_dir(store: Path, pid: str) -> Path:
    return store / pid / "sky"


def place_errors(store: Path, pid: str) -> dict[int, dict]:
    """lead -> model -> date -> model minus GOES-18 day cloud, for one place."""
    d = sky_dir(store, pid)
    models, truth = read_jsonl(d / "models.jsonl"), read_jsonl(d / "truth.jsonl")
    return {L: sh.errors(models, truth, L) for L in sh.LEADS}


def fixes_for(store: Path, pid: str, issue: dt.date, errs: dict | None = None) -> dict[int, dict]:
    """lead -> model -> {"b", "n_local", "n_others"} for forecasts issued on `issue`.

    One of the four starting places: its own record pulled toward the other three.
    Any other place (a searched place): all four places together, no record of its own."""
    errs = errs if errs is not None else {p: place_errors(store, p) for p in sh.FOUR}
    out = {}
    for L in sh.LEADS:
        local = errs[pid][L] if pid in sh.FOUR else {}
        others = [errs[q][L] for q in sh.FOUR if q != pid]
        out[L] = sh.habit_fix(local, others, issue)
    return out


def trial(store: Path) -> dict:
    path = store / TRIAL
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def method_in_force(store: Path | None) -> str:
    """The rule publish uses: the live one unless the nightly trial switched back."""
    if store is None:
        return sh.METHOD
    return sh.SHIPPED if trial(store).get("state") == "switched_back" else sh.METHOD


def habit_document(store: Path, issue: dt.date, computed_at: str) -> dict:
    """public/sky/habit.json: per lead and model, the habit fix pooled over all four places
    (the value a searched place uses), docs/JSON_SCHEMA.md."""
    errs = {p: place_errors(store, p) for p in sh.FOUR}
    fx = fixes_for(store, "searched", issue, errs)
    return {
        "version": 1,
        "method": sh.METHOD,
        "in_force": method_in_force(store),
        "issue_date": issue.isoformat(),
        "computed_at": computed_at,
        "window_days": sh.BIAS_DAYS,
        "min_days": sh.BIAS_MIN_OTH,
        "places": list(sh.FOUR),
        "leads": {str(L): {m: {"b": None if f["b"] is None else round(f["b"], 2), "days": f["n_others"]}
                           for m, f in sorted(fx[L].items())} for L in sh.LEADS},
        "note": ("Habit fix in cloud percent (model minus GOES-18 day cloud), the mean over the four starting "
                 "places' last 30 days before issue_date at each lead; days: place-days used. Beta, unverified."),
    }
