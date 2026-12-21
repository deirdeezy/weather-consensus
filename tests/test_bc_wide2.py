import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import bc_wide2 as study


def test_split():
    groups = study.roster()
    split = study.split(groups)
    assert split == study.split(dict(reversed(list(groups.items()))))
    assert split == json.loads((study.OUT / "split.json").read_text())
    dev, hold = map(set, (split["DEV"], split["HOLDOUT"]))
    assert len(dev | hold) == 87 and not dev & hold
    assert {"1064324", "10476F0", "1060844", "1086082", "1113543", "1100119"} <= dev
    for group in ("coast", "inland", "north"):
        ids = {s for s in groups if groups[s] == group}
        assert len(ids & dev) == len(ids) // 2
        order = sorted(ids - study.FORCED, key=lambda s: hashlib.sha256(s.encode()).digest())
        assert [s for s in order if s in dev] == order[:len((ids & dev) - study.FORCED)]


def test_low():
    raw = pd.Series([4., -2., 0.])
    shipped = pd.Series([2., 2., 0.])
    assert study.low(raw, shipped, "half").tolist() == [3, 0, 0]
    assert study.low(raw, shipped, "three_quarters").tolist() == [2.5, 1, 0]
    assert study.low(raw, shipped, "half_cooling").tolist() == [3, 2, 0]


def test_refuse_second(tmp_path):
    study.reserve(tmp_path, False)
    with pytest.raises(SystemExit):
        study.reserve(tmp_path, False)
    study.reserve(tmp_path, True)


def test_freeze_and_ranking():
    assert study.WINNER == "half_cooling"
    assert "Frozen winner: half_cooling." in (study.OUT / "PREREGISTRATION.md").read_text()

    def key(passed, wins, error):
        marks = [{"pass": i < passed} for i in range(5)]
        marks[1]["numbers"] = {"better": wins}
        return study.selection_key({"marks": marks, "summary": {"pooled": {"weighted": {"mae": error}}}})

    assert key(5, 41, 1.35) > key(5, 41, 1.37) > key(5, 39, 1.3) > key(4, 43, 1)


def test_raw_comparisons_and_unchanged_highs():
    frame = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=24),
                          "station_id": "a", "group": "north", "var": "low",
                          "lead": [1, 3, 5, 6] * 6, "obs": 0., "shipped": -2.,
                          "raw": 0., "plain": 3., **dict.fromkeys(study.bc.POOL, 3.)})
    frame.loc[0, study.bc.POOL[0]] = float("nan")
    low = study.evaluate(frame, study.WINNER)
    assert low["summary"]["pooled"]["weighted"]["mae"] == 1
    assert low["summary"]["lead 6"]["weighted"]["mae"] == 2
    assert low["marks"][4]["numbers"][study.bc.POOL[0]] == {"rows": 17, "mae": 3}
    assert low["marks"][4]["pass"]
    frame[study.bc.POOL[1]] = 2.
    high = study.evaluate(frame.assign(var="high"), study.WINNER)
    assert high["summary"]["pooled"]["weighted"]["mae"] == 2
    assert not high["marks"][4]["pass"]
    assert "Within 2 C" in study.report({"DEV": {"low": low}})
    json.dumps(study.bc._clean_json(low), allow_nan=False)


def test_develop_only_requires_dev(monkeypatch, tmp_path):
    dev = json.loads((study.OUT / "split.json").read_text())["DEV"]
    for sid in dev:
        (tmp_path / f"{sid}.json").touch()
    monkeypatch.setattr(sys, "argv", ["study", "--develop", "--archive", str(tmp_path),
                                      "--truth", str(tmp_path)])
    monkeypatch.setattr(study, "rows", lambda ids, *args: ids)
    seen = []
    monkeypatch.setattr(study, "develop", seen.extend)
    study.main()
    assert seen == dev
