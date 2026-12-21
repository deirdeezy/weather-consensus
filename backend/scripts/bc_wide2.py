"""Offline station split and low-temperature experiment. No production changes."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

import bc_wide as bc

OUT = bc.OUT.with_name("bc_wide2")
FORCED = {"1064324", "10476F0", "1068134", "1060844", "1086082", "1113543", "1100119"}
WINNER = "half_cooling"
CANDIDATES = ("half", "three_quarters", "half_cooling")


def roster():
    excluded = {s["id"] for s in json.loads(bc.STATE.read_text())["stations"]["excluded_list"]}
    return {s["id"]: bc.station_group(s["lat"], s["lon"], s["elevation_m"])
            for s in bc.load_stations(bc.DEFAULT_STATIONS) if s["id"] not in excluded}


def split(groups):
    dev = set()
    for group in sorted(set(groups.values())):
        ids = {s for s in groups if groups[s] == group}
        ordered = sorted(ids, key=lambda s: (s not in FORCED, hashlib.sha256(s.encode()).digest(), s))
        dev.update(ordered[:len(ids) // 2])
    return {"DEV": sorted(dev), "HOLDOUT": sorted(groups.keys() - dev)}


def low(raw, shipped, candidate):
    adjustment = shipped - raw
    if candidate == "half_cooling":
        return shipped - adjustment.clip(upper=0) / 2
    return raw + {"half": .5, "three_quarters": .75}[candidate] * adjustment


def rows(ids, groups, archive, truth):
    daily, stats = bc.load_archive(archive, ids)
    if stats != json.loads(bc.STATE.read_text())["archive"]:
        raise SystemExit(f"Replay coverage differs from BCWIDE1: {stats}")
    parts = []
    for sid in ids:
        obs = bc.load_truth_station(truth / f"{sid}.json")
        if bc._station_overlap_days(daily[sid], obs) < bc.MIN_STATION_DAYS:
            raise SystemExit(f"Lost BCWIDE1 coverage for {sid}")
        for var, column in (("high", "tmax"), ("low", "tmin")):
            for lead in bc.ALL_LEADS:
                forecasts = daily[sid][column][lead]
                if not forecasts:
                    continue
                index = bc._date_index_for_lead(forecasts, obs)
                frame = bc.build_lead_frame(forecasts, bc.POOL, index)
                actual = obs[column].reindex(index).astype(float)
                result = bc.cs.temperature_consensus(frame, actual, lead)
                weights = result[["w_" + m for m in bc.POOL]].copy()
                weights.columns = frame.columns
                part = frame.assign(station_id=sid, group=groups[sid], var=var,
                                    date=pd.to_datetime(index), lead=lead, obs=actual,
                                    plain=frame.mean(axis=1), raw=(frame * weights).sum(axis=1),
                                    shipped=result["consensus"])
                parts.append(part.dropna(subset=["obs", "shipped"]))
    return pd.concat(parts, ignore_index=True)


def models(frame):
    return {m: {"rows": int(frame[m].count()), "mae": bc.mae(frame, m)} for m in bc.POOL}


def first(frame, scores):
    weighted = bc.mae(frame, "weighted")
    return all(s["rows"] and weighted < s["mae"] for s in scores.values())


def evaluate(frame, candidate):
    var = frame["var"].iloc[0]
    frame = frame.assign(weighted=frame.shipped)
    if var == "low":
        mask = frame.lead.isin(bc.SCORE_LEADS)
        frame.loc[mask, "weighted"] = low(frame.raw[mask], frame.shipped[mask], candidate)
    result = bc.marks_for_var(frame, var)
    pooled = frame[frame.lead.isin(bc.SCORE_LEADS)]
    scores = models(pooled)
    result["marks"].append(dict(number=5, name="Beat every raw model", numbers=scores,
                                got=bc.diff_cf(bc.mae(pooled, "weighted")),
                                **{"pass": first(pooled, scores)}))
    result["verdict"] = "PASS" if all(m["pass"] for m in result["marks"]) else "FAIL"
    result["first"] = sum(first(g, models(g)) for _, g in pooled.groupby("station_id")
                          if g.date.nunique() >= bc.MIN_SCORED_DAYS)
    result["summary"] = {"pooled": summary(pooled)}
    for key, data in (("group", pooled), ("lead", frame)):
        for label, g in data.groupby(key):
            result["summary"][f"{key} {label}"] = summary(g)
    return result


def summary(frame):
    return {col: dict(rows=len(frame), mae=bc.mae(frame, col), lean=bc.bias(frame, col),
                      within=bc.within_2c(frame, col)) for col in ("plain", "weighted")}


def selection_key(result):
    return (sum(m["pass"] for m in result["marks"]), result["marks"][1]["numbers"]["better"],
            -result["summary"]["pooled"]["weighted"]["mae"])


def develop(frame):
    results = {}
    for candidate in CANDIDATES:
        result = evaluate(frame[frame["var"] == "low"], candidate)
        results[candidate] = result
        print(candidate, selection_key(result), result["summary"]["pooled"])
        for mark in result["marks"]:
            print(mark["number"], mark["pass"], mark["got"])
    winner = max(results, key=lambda c: selection_key(results[c]))
    print("Winner", winner)
    if winner != WINNER:
        raise SystemExit("DEV no longer reproduces the frozen winner")
    print(report({"DEV": {"high": evaluate(frame[frame["var"] == "high"], winner),
                          "low": results[winner]}}))


def reserve(out, again):
    """Claim the run before scoring. Even interrupted runs need explicit reopening."""
    if again:
        return
    try:
        if (out / "results.md").exists():
            raise FileExistsError
        with (out / "verdict.json").open("x") as handle:
            json.dump({"status": "opened"}, handle)
    except FileExistsError:
        raise SystemExit("Fresh already opened. Use --again to repeat.") from None


def report(state):
    lines = [f"# HOLDOUT {state['verdict']}", "", f"Frozen low rule: {WINNER}.",
             "Only HOLDOUT decides the verdict. DEV was used for selection."] if "HOLDOUT" in state else ["# DEV only"]
    for sample in ("HOLDOUT", "DEV"):
        for var, result in state.get(sample, {}).items():
            lines.extend(["", f"## {sample} {var}s {result['verdict']}", ""])
            for mark in result["marks"]:
                status = "PASS" if mark["pass"] else "FAIL"
                lines.append(f"{mark['number']}. {mark['name']} ({status}) {mark['got']}")
            n = result["marks"][1]["numbers"]["eligible"]
            share = f"{result['first'] / n:.1%}" if n else "n/a"
            lines.extend(["", f"First against raw models at {result['first']}/{n} stations ({share}).",
                          "", "Raw model | Rows | Mean absolute miss", ":---|---:|---:"])
            for model, score in result["marks"][4]["numbers"].items():
                lines.append(f"{model} | {score['rows']} | {bc.diff_cf(score['mae'])}")
            lines.extend(["", "Scope | Method | Rows | Mean absolute miss | Lean | Within 2 C (3.6 F)",
                          ":---|:---|---:|---:|---:|---:"])
            for scope, methods in result["summary"].items():
                for method, values in methods.items():
                    lines.append(f"{scope} | {method} | {values['rows']} | {bc.diff_cf(values['mae'])} | "
                                 f"{bc.diff_cf(values['lean'], signed=True)} | {values['within']:.1%}")
    return "\n".join(lines) + "\n"


def fresh(saved, groups, args):
    reg = OUT / "PREREGISTRATION.md"
    if WINNER not in CANDIDATES or f"Frozen winner: {WINNER}." not in reg.read_text():
        raise SystemExit("Missing or inconsistent freeze")
    reserve(OUT, args.again)
    state = {"winner": WINNER, "again": args.again, "sha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (Path(__file__), reg, OUT / "split.json", bc.SCRIPT, Path(bc.cs.__file__))
    }}
    for sample in ("DEV", "HOLDOUT"):
        frame = rows(saved[sample], groups, args.archive, args.truth)
        state[sample] = {var: evaluate(frame[frame["var"] == var], WINNER) for var in ("high", "low")}
    passed = all(r["verdict"] == "PASS" for r in state["HOLDOUT"].values())
    state["verdict"] = "PASS" if passed else "FAIL"
    (OUT / "results.md").write_text(report(state))
    (OUT / "verdict.json").write_text(json.dumps(bc._clean_json(state), indent=2, allow_nan=False) + "\n")
    print("HOLDOUT", state["verdict"])


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--develop", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    parser.add_argument("--again", action="store_true")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--truth", type=Path, default=bc.TRUTH_DIR)
    args = parser.parse_args()
    groups = roster()
    saved = json.loads((OUT / "split.json").read_text())
    if saved != split(groups):
        raise SystemExit("Split changed")
    required = saved["DEV"] if args.develop else groups
    for sid in required:
        if not (args.truth / f"{sid}.json").is_file():
            raise SystemExit(f"Missing truth file {sid}.json")
    if args.develop:
        develop(rows(saved["DEV"], groups, args.archive, args.truth))
    else:
        fresh(saved, groups, args)


if __name__ == "__main__":
    main()
