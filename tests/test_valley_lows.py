"""The shipped valley lows rule: parity with the test, switches and limits."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/scripts"))
import cold_lows
from test_publish import NOW, PLACE, scores
from wxc import consensus, publish

ON, VALLEY = {"valley_lows": True}, dict(PLACE, valley_lows=True)


def forecast(cfg, place, lows=(-2.0, -1.0)):
    dates = pd.date_range(dt.date(2026, 11, 25), periods=15).date
    pulls = {m: dict(run_unix=NOW, fetched_unix=NOW,
                     daily=pd.DataFrame(dict(tmax=6., tmin=t, pcp=0.), index=dates))
             for m, t in zip(("steady", "middle"), lows)}
    stats = scores()
    for lead in stats["leads"].values():  # both run warm, so the habit fix cools
        for s in lead["tmin"]["sources"].values():
            s["habit_fix"] = 2.0
        lead["tmin"]["sources"] = {k: dict(v) for k, v in lead["tmin"]["sources"].items()}
    used = {}
    doc = publish.build(place, dict(cfg, deterministic_pool=list(pulls)), stats, pulls, None, NOW, used_out=used)
    return doc, publish.ledger_line(doc, used, pulls, NOW), used


def test_matches_the_tested_rule():
    rng = np.random.default_rng(1)
    raw, low = rng.uniform(-15, 8, 500), rng.uniform(-18, 8, 500)
    raw[:4], low[:4] = [0, -5, 3, -5], [-2, -7, 1, -5]
    ours = [consensus.ease_low(r, s) for r, s in zip(raw, low)]
    assert ours == pytest.approx(list(cold_lows.ease(pd.Series(raw), pd.Series(low))))
    assert np.isnan(consensus.ease_low(1.0, float("nan")))
    assert consensus.ease_low(float("nan"), -3.0) == -3.0


def test_days_one_to_five_only_and_lows_only():
    old, old_line, _ = forecast({}, VALLEY)
    new, line, used = forecast(ON, VALLEY)
    for a, b in zip(old["days"], new["days"]):
        w = used[b["day"]]["tmin"]
        raw = -2.0 * w["steady"] - 1.0 * w["middle"]
        want = float(cold_lows.ease(raw, raw - 2)) if b["day"] <= 5 else raw - 2
        assert b == {**a, "low": pytest.approx(want, abs=.051)}
        assert (b["low"] > a["low"]) == (b["day"] <= 5)
    assert line["low_before_easing_c"] == [d["low"] if d["day"] <= 5 else None for d in old["days"]]
    assert line.keys() - old_line.keys() == {"low_before_easing_c"}


def test_off_elsewhere_and_above_freezing():
    base = json.dumps(forecast({}, PLACE)[:2])
    assert json.dumps(forecast(ON, PLACE)[:2]) == base
    assert json.dumps(forecast({"valley_lows": False}, VALLEY)[:2]) == base
    assert json.dumps(forecast({}, VALLEY)[:2]) == base
    assert forecast(ON, VALLEY, (4.0, 5.0))[0] == forecast({}, VALLEY, (4.0, 5.0))[0]
    light = dict(light=True)
    assert forecast(ON, dict(VALLEY, **light))[0] == forecast({}, dict(PLACE, **light))[0]


def test_only_the_mapped_places():
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    assert {p["id"] for p in places if p.get("valley_lows")} == {"kitimat", "squamish"}
