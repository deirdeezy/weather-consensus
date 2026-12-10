"""To-do #100 (owner decision 6 Dec 2026): never publish or show 100% for
Certainty or Agreement (cap at 99%). Precipitation chance and cloud cover are
unchanged."""
import copy
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

import test_hourly as th  # noqa: E402
import test_publish as tp  # noqa: E402
from wxc import certainty as cert  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import publish as pb  # noqa: E402


def quiet(*a, **k):
    pass


def test_agreement_caps_at_99():
    assert hr.AGREE_MAX_PCT == 99
    assert hr.agreement(5.0, {"a": 5.0, "b": 6.0, "c": 4.0}) == 99
    assert hr.agreement(5.0, {"a": 5.0, "b": 6.9, "c": 3.1, "d": 7.5}) == 75
    assert hr.agreement(5.0, {"a": 5.0, "b": 5.0}) is None
    assert hr.agreement(5.0, {"a": 5.0, "b": None, "c": 5.0}) is None


def test_block_agreement_caps_at_99():
    srcs = {"a": th.source(temp=5.0), "b": th.source(temp=5.4), "c": th.source(temp=4.6)}
    b = th.build(srcs=srcs)
    assert b["blocks"]
    assert all(e["agreement"] == 99 for e in b["blocks"])
    assert all(e["agreement"] == 99 for e in b["hourly"])


def test_publish_caps_certainty_at_99():
    assert cert.MAX_PCT == 99
    assert pb._certainty_pct(1.0) == 99
    assert pb._certainty_pct(0.996) == 99
    assert pb._certainty_pct(0.92) == 92
    assert pb._certainty_pct(None) is None

    s = tp.scores()
    pulls = tp._pulls()
    # Set spread_ref equal to the actual spread so ratio is 1.0 on both leads.
    for lead in ("1", "2"):
        s["leads"][lead]["tmax"]["spread_ref"] = None
    # Day 1: consensus_mae 0.3 would round to 100%, capped at 99%.
    s["leads"]["1"]["tmax"]["consensus_mae"] = 0.3
    # Day 2: consensus_mae 0.914 gives certainty ~0.92, published as 92%.
    s["leads"]["2"]["tmax"]["consensus_mae"] = 0.914
    doc = pb.build(tp.PLACE, tp.CFG, s, pulls, None, tp.NOW)
    assert doc["days"][0]["certainty"] == 99
    assert doc["days"][0]["tier"] == "High"
    assert doc["days"][1]["certainty"] == 92
    assert doc["days"][1]["tier"] == "High"


def test_schema_rejects_100_and_accepts_99_for_certainty_and_agreement(tmp_path):
    store = tp.make_store(tmp_path)
    doc = pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    schema = tp.strict(tp.SCHEMA)
    tp.validate(doc, schema)

    bad_cert = copy.deepcopy(doc)
    bad_cert["days"][0]["certainty"] = 100
    with pytest.raises(jsonschema.ValidationError):
        tp.validate(bad_cert, schema)

    ok_cert = copy.deepcopy(doc)
    ok_cert["days"][0]["certainty"] = 99
    tp.validate(ok_cert, schema)

    bad_hourly = copy.deepcopy(doc)
    bad_hourly["hourly"]["agreement"][0] = 100
    with pytest.raises(jsonschema.ValidationError):
        tp.validate(bad_hourly, schema)

    ok_hourly = copy.deepcopy(doc)
    ok_hourly["hourly"]["agreement"][0] = 99
    tp.validate(ok_hourly, schema)

    bad_blocks = copy.deepcopy(doc)
    bad_blocks["blocks"]["agreement"][0] = 100
    with pytest.raises(jsonschema.ValidationError):
        tp.validate(bad_blocks, schema)

    ok_blocks = copy.deepcopy(doc)
    ok_blocks["blocks"]["agreement"][0] = 99
    tp.validate(ok_blocks, schema)

    # Precipitation chance and cloud cover stay allowed at 100%.
    ok_other = copy.deepcopy(doc)
    ok_other["days"][0]["precip_chance"] = 100
    ok_other["hourly"]["precip_chance"][0] = 100
    ok_other["hourly"]["cloud_pct"][0] = 100
    tp.validate(ok_other, schema)
