"""Keep ECCC alert files monotonic across concurrent data-branch writers.

Two modes:
1. --from-ref <ref> --store <dir> [--fetch]: before nightly.sh publishes, fetch
   the latest data branch and adopt any newer <place>/eccc_forecast.json and
   <place>/eccc_checked.json so a long nightly run never overwrites a warning
   published by alerts.yml while scoring was in progress.
2. --resolve-conflict <relpath> --store <dir>: during a git rebase conflict in
   save_data.sh on an ECCC alert file (*/eccc_forecast.json or */eccc_checked.json),
   keep whichever side (stage 2 or stage 3) has the newer file send time and
   receipt binding (wxc.citypage.prefer_record).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage, geomet_alerts  # noqa: E402
from wxc.refresh import _write_json  # noqa: E402

ECCC_FILES = {citypage.SAVED, citypage.CHECKED}


def is_eccc_alert_path(relpath: str) -> bool:
    parts = Path(relpath).parts
    return len(parts) == 2 and parts[1] in ECCC_FILES


def _git_show_json(store: Path, spec: str) -> dict | None:
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(store), "show", spec],
            stderr=subprocess.DEVNULL,
        )
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def sync_from_ref(store: Path, ref: str) -> int:
    """Copy any strictly newer ECCC alert file from git ref into store.
    Returns the number of files updated."""
    try:
        listed = subprocess.check_output(
            ["git", "-C", str(store), "ls-tree", "-r", "--name-only", ref],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8").splitlines()
    except Exception:
        return 0
    updated = 0
    for rel in listed:
        if not is_eccc_alert_path(rel):
            continue
        remote = _git_show_json(store, f"{ref}:{rel}")
        if remote is None:
            continue
        target = store / rel
        local = citypage._read_json(target)
        winner = citypage.prefer_record(local, remote)
        if winner is remote and winner != local:
            _write_json(target, remote)
            updated += 1
    return updated


def resolve_conflict(store: Path, relpath: str) -> bool:
    """Resolve an unmerged ECCC alert file in store using stage 2 vs stage 3.
    A GeoMet alerts shadow file (<place>/alerts_shadow.jsonl, written by
    alerts.yml and the hourly jobs alike) keeps every line from both sides."""
    parts = Path(relpath).parts
    if len(parts) == 2 and parts[1] == geomet_alerts.SHADOW:
        sides = []
        for stage in (2, 3):
            try:
                sides.append(subprocess.check_output(
                    ["git", "-C", str(store), "show", f":{stage}:{relpath}"],
                    stderr=subprocess.DEVNULL).decode("utf-8", "replace"))
            except Exception:
                sides.append("")
        merged = geomet_alerts.merge_shadow(*sides)
        tmp = store / (relpath + ".tmp")
        tmp.write_text(merged)
        tmp.replace(store / relpath)
        return True
    if len(parts) == 2 and parts[1] == geomet_alerts.LATEST:
        ours = _git_show_json(store, f":2:{relpath}")
        theirs = _git_show_json(store, f":3:{relpath}")
        winner = geomet_alerts.prefer_latest(ours, theirs)
        if winner is None:
            return False
        _write_json(store / relpath, winner)
        return True
    if not is_eccc_alert_path(relpath):
        return False
    ours = _git_show_json(store, f":2:{relpath}")
    theirs = _git_show_json(store, f":3:{relpath}")
    winner = citypage.prefer_record(ours, theirs)
    if winner is None:
        return False
    _write_json(store / relpath, winner)
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, default=ROOT / "data" / "store")
    ap.add_argument("--from-ref", help="sync newer ECCC alert files from this git ref (e.g. origin/data)")
    ap.add_argument("--fetch", action="store_true", help="git fetch origin <branch> before --from-ref")
    ap.add_argument("--branch", default="data", help="remote branch to fetch with --fetch")
    ap.add_argument("--resolve-conflict", metavar="RELPATH",
                    help="resolve a git rebase conflict on one ECCC alert file")
    args = ap.parse_args(argv)

    if args.resolve_conflict:
        return 0 if resolve_conflict(args.store, args.resolve_conflict) else 1

    if args.from_ref:
        if args.fetch:
            subprocess.run(
                ["git", "-C", str(args.store), "fetch", "-q", "origin", args.branch],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        count = sync_from_ref(args.store, args.from_ref)
        if count:
            print(f"Synced {count} newer ECCC alert file(s) from {args.from_ref}")
        return 0

    ap.error("provide --from-ref or --resolve-conflict")
    return 2


if __name__ == "__main__":
    sys.exit(main())
