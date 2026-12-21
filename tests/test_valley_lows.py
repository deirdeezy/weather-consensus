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


def forecast(cfg, place, lows=(-2.0, -1.0), habit_fix=2.0):
    dates = pd.date_range(dt.date(2026, 11, 25), periods=15).date
    pulls = {m: dict(run_unix=NOW, fetched_unix=NOW,
                     daily=pd.DataFrame(dict(tmax=6., tmin=t, pcp=0.), index=dates))
             for m, t in zip(("steady", "middle"), lows)}
    stats = scores()
    for lead in stats["leads"].values():
        for s in lead["tmin"]["sources"].values():
            s["habit_fix"] = habit_fix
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


HALF = {"half_cooling_lows": True}


def test_half_cooling_grid():
    import bc_wide2

    grid = [-12., -2.5, 0., 1.5, 8., np.nan]
    raw = pd.Series(np.repeat(grid, len(grid)))
    low = pd.Series(np.tile(grid, len(grid)))
    # The research frame scores complete pairs only. Keep S if R is missing.
    expected = bc_wide2.low(raw, low, "half_cooling").where(raw.notna(), low)
    np.testing.assert_allclose([consensus.half_cooling(r, s) for r, s in zip(raw, low)], expected)


def test_half_cooling_publish_and_ledger():
    import jsonschema
    from test_publish import SCHEMA, validate

    assert forecast(HALF, PLACE)[:2] == forecast({}, PLACE)[:2]  # opt-in only
    PLACE_H = dict(PLACE, half_cooling_lows=True)

    old, old_line, _ = forecast({}, PLACE)
    doc, line, used = forecast(HALF, PLACE_H)
    validate(doc)
    for a, b in zip(old["days"], doc["days"]):
        assert b == {**a, "low": a["low"] + (a["day"] <= 5)}
    key = "low_before_halving_c"
    for row, day in zip(old_line["days"], doc["days"]):
        row[2] = day["low"]
    assert line == {**old_line, key: [d["low"] if d["day"] <= 5 else None for d in old["days"]]}
    jsonschema.validate(line[key], SCHEMA["$defs"]["ledgerLowBeforeHalving"])
    assert forecast(HALF, PLACE_H, (4., 4.))[0]["days"][0]["low"] == 3.
    warm, warm_line, _ = forecast(HALF, PLACE_H, habit_fix=-2.)
    assert warm == forecast({}, PLACE, habit_fix=-2.)[0]
    assert warm_line[key] == [None] * len(warm["days"])
    assert key not in used[6]
    assert key not in forecast(HALF, PLACE_H, (np.nan, np.nan))[2][1]


def test_halving_precedes_valley_easing():
    doc, line, _ = forecast({**HALF, **ON}, dict(VALLEY, half_cooling_lows=True), (-2.5, -2.5))
    assert line["low_before_halving_c"][:5] == [-4.5] * 5
    assert line["low_before_easing_c"][:5] == [-3.5] * 5
    assert [d["low"] for d in doc["days"][:5]] == [-3.] * 5


def test_halving_rollback_opt_out_and_exclusions():
    cfg = json.loads((ROOT / "config/sources.json").read_text())
    assert cfg["half_cooling_lows"] is True
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    assert not [p["id"] for p in places if "half_cooling_lows" in p]  # flagship places stay off
    by_id = {p["id"]: p for p in places}
    excluded = [by_id[k] for k in ("terrace", "lakelse-lake", "mk-bay-marina")]
    for place in [VALLEY, dict(VALLEY, light=True), *excluded]:
        base = json.dumps(forecast(ON, place)[:2])
        assert json.dumps(forecast(dict(ON, half_cooling_lows=False), place)[:2]) == base
        assert json.dumps(forecast({**HALF, **ON}, place)[:2]) == base
        if place.get("id") in ("lakelse-lake", "mk-bay-marina"):  # no truth station: never halved
            assert json.dumps(forecast({**HALF, **ON}, dict(place, half_cooling_lows=True))[:2]) == base
