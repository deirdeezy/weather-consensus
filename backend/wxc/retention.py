"""Build a compact data checkout from an offline snapshot without changing its source."""

from __future__ import annotations

import datetime as dt
import json
import lzma
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

# Station fog truth is unavailable. Cloud verification uses total cover,
# and weather_code is the model-vote baseline for the conditions backtest.
OMIT_SHADOW = {"visibility", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high"}
PULL_NAME = re.compile(r"\d{6}Z_[a-zA-Z0-9_]+\.json\Z")


def read_pull(path: Path) -> dict:
    if path.suffix == ".xz":
        with lzma.open(path, "rt", encoding="utf-8") as stream:
            return json.load(stream)
    return json.loads(path.read_bytes())


def pull_paths(folder: Path, pattern: str):
    """List original and retained pulls in the original issue order."""
    return sorted((*folder.glob(pattern), *folder.glob(pattern + ".xz")))


def compact(record: dict, shadow: bool) -> bytes:
    """Preserve point, units, times, vintages and every retained member series."""
    payload = record["response"]
    hourly = payload["hourly"]
    if not isinstance(hourly.get("time"), list):
        raise ValueError("missing hourly time axis")
    for series in hourly.values():
        if not isinstance(series, list) or len(series) != len(hourly["time"]):
            raise ValueError("hourly series has a mismatched time axis")
    saved = dict(record)
    saved.pop("url", None)
    response = {key: value for key, value in payload.items() if key != "generationtime_ms"}
    if shadow:
        for key in ("hourly", "hourly_units"):
            if key in payload:
                response[key] = {v: x for v, x in payload[key].items() if v not in OMIT_SHADOW}
        if "variables" in saved:
            saved["variables"] = [v for v in saved["variables"] if v not in OMIT_SHADOW]
    saved["response"] = response
    return lzma.compress(json.dumps(saved, separators=(",", ":")).encode(), preset=6)


@dataclass
class Size:
    files: int = 0
    original: int = 0
    retained: int = 0


def snapshot(source: Path, destination: Path, as_of: dt.date, raw_days: int = 30) -> dict[str, Size]:
    """Atomically export a new tree. The date and raw window are UTC calendar days."""
    if destination.is_symlink():
        raise ValueError("destination is a symbolic link")
    source, destination = source.resolve(), destination.resolve()
    if (not source.is_dir() or destination.exists() or destination.is_relative_to(source)
            or source.is_relative_to(destination) or raw_days < 1):
        raise ValueError("use a separate, new output directory and a positive raw window")
    cutoff = as_of - dt.timedelta(days=raw_days - 1)
    states = list(source.glob("*/state.json"))
    if not states:
        raise ValueError("expected a store with at least one place state")
    pinned = set()
    for state in states:
        if state.is_symlink() or state.parent.is_symlink():
            raise ValueError("symlink in input snapshot")
        for entry in json.loads(state.read_bytes()).values():
            rel = Path(entry["file"])
            if (len(rel.parts) != 3 or rel.is_absolute() or ".." in rel.parts
                    or rel.parts[0] != state.parent.name or not (source / rel).is_file()):
                raise ValueError("invalid or missing state pointer")
            pinned.add(rel)
    counts = {key: Size() for key in ("deterministic", "ensemble", "extra_hourly", "unchanged")}
    # A snapshot can be a checked-out data branch. Ignore its Git metadata.
    # Never copy symlinks or follow links outside the input tree.
    def walk(folder):
        for path in sorted(folder.iterdir()):
            if path.name == ".git":
                continue
            if path.is_symlink():
                raise ValueError("symlink in input snapshot")
            if path.is_dir():
                yield from walk(path)
            elif path.is_file():
                yield path
            else:
                raise ValueError("unexpected file type")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / "output"
        staging.mkdir()
        for path in walk(source):
            rel = path.relative_to(source)
            out = staging / rel
            parts = rel.parts
            shadow = len(parts) == 4 and parts[1] == "hourly"
            key = "unchanged"
            out.parent.mkdir(parents=True, exist_ok=True)
            if (len(parts) == 3 or shadow) and PULL_NAME.fullmatch(path.name):
                if path.with_suffix(".json.xz").exists():
                    raise ValueError("duplicate raw and retained record")
                day = dt.date.fromisoformat(parts[-2])
                if day < cutoff and rel not in pinned:
                    rec = read_pull(path)
                    key = rec["kind"]
                    expected = {"extra_hourly"} if shadow else {"deterministic", "ensemble"}
                    fetched = dt.datetime.strptime(rec["fetched_at"], "%Y-%m-%dT%H:%M:%SZ")
                    name = f"{fetched:%H%M%S}Z_{rec['source']}.json"
                    if (key not in expected or fetched.date() != day or name != path.name
                            or rec["place"] != parts[0]):
                        raise ValueError("pull metadata and filename disagree")
                    out = out.with_suffix(".json.xz")
                    out.write_bytes(compact(rec, shadow))
            if key == "unchanged":
                shutil.copy2(path, out)
            size = counts[key]
            size.files += 1
            size.original += path.stat().st_size
            size.retained += out.stat().st_size
        staging.rename(destination)
    return counts
