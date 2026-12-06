"""To-do #93, #94: Agreement for the hourly beta blocks (backend/wxc/hourly.py).

Agreement = share of the models present for that hour whose temperature is within
2 deg C of the published temperature, whole percent; null with fewer than 3
models. It measures how closely the models match each other, not how right they
are (docs/ALGORITHM.md, "Agreement")."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

import test_hourly as th  # noqa: E402
import test_hourly_plain as tpl  # noqa: E402
import test_publish as tp  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import publish as pb  # noqa: E402


def quiet(*a, **k):
    pass


# --- the maths on a hand-made set -----------------------------------------------------
def test_share_within_two_degrees_as_a_whole_percent():
    temps = {"a": 5.0, "b": 6.9, "c": 3.1, "d": 7.5}
    assert hr.agreement(5.0, temps) == 75           # d is 2.5 away
    assert hr.agreement(5.0, {"a": 5.0, "b": 5.0, "c": 9.0}) == 67  # 2 of 3, 66.67 rounds up


def test_exactly_two_degrees_counts_as_within():
    assert hr.agreement(5.0, {"a": 7.0, "b": 3.0, "c": 5.0}) == 99
    assert hr.agreement(20.0, {"a": 22.0, "b": 18.0, "c": 20.0}) == 99  # float noise must not matter
    assert hr.agreement(19.1, {"a": 21.1, "b": 17.1, "c": 19.1}) == 99
    assert hr.agreement(20.0, {"a": 22.1, "b": 17.9, "c": 20.0}) == 33   # 2.1 away does not count


def test_all_apart_is_zero():
    assert hr.agreement(0.0, {"a": 3.0, "b": -3.0, "c": 5.0}) == 0


def test_fewer_than_three_models_is_null():
    assert hr.agreement(5.0, {"a": 5.0, "b": 5.0}) is None
    assert hr.agreement(5.0, {"a": 5.0}) is None
    assert hr.agreement(5.0, {}) is None
    assert hr.agreement(5.0, {"a": 5.0, "b": None, "c": 5.0}) is None  # a missing value is not a model
    assert hr.agreement(5.0, {"a": 5.0, "b": 5.0, "c": 5.0}) == 99


def test_no_published_temperature_is_null():
    assert hr.agreement(None, {"a": 5.0, "b": 5.0, "c": 5.0}) is None


# --- the builder -------------------------------------------------------------------------
def three_models(spread=0.0):
    return {"a": th.source(temp=5.0), "b": th.source(temp=5.0 + spread), "c": th.source(temp=5.0 - spread)}


def test_hours_and_blocks_carry_agreement_and_the_per_source_values():
    b = th.build(srcs=three_models(0.4))
    for e in b["hourly"] + b["blocks"]:
        assert e["agreement"] == 99
    h = hr.by_source(b["hourly"])
    assert set(h) == {"a", "b", "c"}
    assert len(h["a"]["temp"]) == 48 and len(h["a"]["precip_mm"]) == 48
    assert h["b"]["temp"][0] == pytest.approx(5.4, abs=0.05)
    assert h["c"]["temp"][0] == pytest.approx(4.6, abs=0.05)
    assert len(hr.by_source(b["blocks"])["a"]["temp"]) == 16


def test_a_wide_spread_lowers_agreement():
    b = th.build(srcs=three_models(3.0))
    # the blend is the middle (5.0): a is within 2, b and c are 3 away
    assert {e["agreement"] for e in b["hourly"]} == {33}
    assert {e["agreement"] for e in b["blocks"]} == {33}


def test_two_models_publish_no_agreement():
    b = th.build(srcs={"a": th.source(temp=5.0), "b": th.source(temp=5.0)})
    assert all(e["agreement"] is None for e in b["hourly"] + b["blocks"])


def test_a_block_compares_each_models_mean_over_the_block():
    # b runs 4.5 deg warm in the first hour of every block only: its 3-hour mean is 1.0 away from the block blend
    def warm_first(t):
        return 9.5 if t.hour % 3 == 1 else 5.0
    b = th.build(srcs={"a": th.source(temp=5.0), "b": th.source(temp=warm_first), "c": th.source(temp=5.0)})
    src = hr.by_source(b["blocks"])
    assert src["b"]["temp"][0] == pytest.approx(6.5, abs=0.05)  # one warm hour in any 3 consecutive hours
    assert b["blocks"][0]["agreement"] == 99
    assert any(e["agreement"] < 99 for e in b["hourly"])  # the hourly view sees the 3.0 deg difference


def test_block_precipitation_per_source_is_its_block_total():
    b = th.build(srcs={"a": th.source(precip=0.3), "b": th.source(precip=0.0), "c": th.source(precip=0.1)})
    src = hr.by_source(b["blocks"])
    assert src["a"]["precip_mm"][0] == pytest.approx(0.9, abs=0.05)
    assert src["b"]["precip_mm"][0] == 0.0
    assert hr.by_source(b["hourly"])["a"]["precip_mm"][0] == pytest.approx(0.3, abs=0.05)


def test_the_nudge_does_not_change_agreement():
    """The first hours are nudged toward the station's reading; the models are nudged by the same
    amount, so they still agree with each other."""
    plain = th.build(srcs=three_models(0.4))
    nudged = th.build(now_block=th.now_block(temp=9.0), srcs=three_models(0.4))
    assert nudged["hourly"][0]["temp"] > plain["hourly"][0]["temp"] + 1.0
    assert nudged["hourly"][0]["agreement"] == plain["hourly"][0]["agreement"] == 99
    assert hr.by_source(nudged["hourly"])["a"]["temp"][0] == pytest.approx(nudged["hourly"][0]["temp"], abs=0.05)


def test_a_model_missing_late_drops_out_of_the_later_hours():
    srcs = three_models(0.0)
    key_cut = sorted(srcs["c"]["temp"])[60]
    srcs["c"]["temp"] = {k: v for k, v in srcs["c"]["temp"].items() if k < key_cut}
    b = th.build(srcs=srcs)
    assert b["blocks"][-1]["agreement"] is None               # only a and b left
    assert hr.by_source(b["blocks"])["c"]["temp"][-1] is None


# --- the published file --------------------------------------------------------------------
def check_published(doc):
    tp.validate(doc, tp.strict(tp.SCHEMA))
    for part, n in (("hourly", 48), ("blocks", 16)):
        s = doc[part]
        assert len(s["agreement"]) == n
        assert all(a is None or (isinstance(a, int) and 0 <= a <= 99) for a in s["agreement"])
        assert any(a is not None for a in s["agreement"])
        assert s["by_source"] and all(set(v) == {"temp", "precip_mm"} for v in s["by_source"].values())
        assert all(len(v["temp"]) == n and len(v["precip_mm"]) == n for v in s["by_source"].values())
    # the published hour is the blend of exactly the models listed
    i = next(k for k, a in enumerate(doc["hourly"]["agreement"]) if a is not None)
    temps = {m: v["temp"][i] for m, v in doc["hourly"]["by_source"].items() if v["temp"][i] is not None}
    within = sum(1 for x in temps.values() if round(abs(x - doc["hourly"]["temp"][i]), 6) <= 2.0)
    assert doc["hourly"]["agreement"][i] == min(int(100 * within / len(temps) + 0.5), hr.AGREE_MAX_PCT)


def test_scored_place_publishes_agreement(tmp_path):
    store = tp.make_store(tmp_path)
    doc = pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    assert doc["hourly"]["method"] == hr.METHOD
    check_published(doc)


def test_plain_place_publishes_agreement(tmp_path):
    _, doc = tpl.plain_doc(tmp_path)
    assert doc["hourly"]["method"] == hr.PLAIN_METHOD
    check_published(doc)


def test_schema_accepts_old_files_without_the_fields(tmp_path):
    _, doc = tpl.plain_doc(tmp_path)
    for part in ("hourly", "blocks"):
        doc[part].pop("agreement")
        doc[part].pop("by_source")
    tp.validate(doc, tp.strict(tp.SCHEMA))


def test_schema_rejects_a_misaligned_or_out_of_range_agreement(tmp_path):
    import jsonschema
    _, doc = tpl.plain_doc(tmp_path)
    doc["hourly"]["agreement"][0] = 101
    with pytest.raises(jsonschema.ValidationError):
        tp.validate(doc, tp.strict(tp.SCHEMA))
