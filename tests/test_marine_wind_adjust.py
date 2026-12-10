"""Tests for Douglas Channel model wind adjustment (WW1, to-do #101)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import pytest
from jsonschema import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import publish_marine as pub  # noqa: E402
from wxc.marine import channel as ch  # noqa: E402
from wxc.marine import wind_adjust as wa  # noqa: E402
from wxc.marine import wind_fix as wf  # noqa: E402

NOW = 1_800_000_000
SHIPPED_FIX = ROOT / "config/marine/douglas-channel-wind-fix.json"
SCHEMA_PATH = ROOT / "docs/marine/marine-v1.schema.json"

BUOY = """#YY MM DD hh mm WTMP WVHT WSPD GST WDIR
#yr mo dy hr mn degC m m/s m/s degT
2027 01 15 08 00 MM 0.4 5.0 MM 180"""


def _feature():
    return {
        "id": ch.AREA["site"],
        "properties": {
            "lastUpdated": "2027-01-15T08:00:00Z",
            "area": {"value": {"en": "Douglas Channel"}},
            "regularForecast": {
                "issuedDatetimeUTC": "2027-01-15T07:00:00Z",
                "locations": [{"weatherCondition": {"wind": {"en": "SAMPLE wind"}}}],
            },
            "warnings": {"locations": []},
        },
    }


def _hand_qmap_table():
    # Simple 2-point qmap table (in m/s):
    # inflow boosts 2.0->4.0 and 10.0->18.0; outflow lowers 2.0->1.0 and 10.0->5.0 (tests floor at raw).
    return {
        "all": {"forecast": [2.0, 10.0], "buoy": [3.0, 15.0]},
        "sectors": {
            "inflow": {"forecast": [2.0, 10.0], "buoy": [4.0, 18.0]},
            "outflow": {"forecast": [2.0, 10.0], "buoy": [1.0, 5.0]},
        },
    }


def _hand_fix(fit_end: str | None = "2026-12-06T07:05:00Z"):
    table = _hand_qmap_table()
    return {
        "version": 1,
        "place": "douglas-channel",
        "buoy": "C46181",
        "fit_end": fit_end,
        "units": "m/s",
        "inputs": {
            "hrdps_day1": {"method": "qmap", "table": copy.deepcopy(table)},
            "rdps_day1": {"method": "qmap", "table": copy.deepcopy(table)},
            "rdps_day2": {"method": "qmap", "table": copy.deepcopy(table)},
        },
    }


def test_table_key_mapping():
    assert wa.table_key("gem_hrdps_continental", -5) == "hrdps_day1"
    assert wa.table_key("gem_hrdps_continental", 0) == "hrdps_day1"
    assert wa.table_key("gem_hrdps_continental", 47.9) == "hrdps_day1"
    assert wa.table_key("gem_hrdps_continental", 48) is None
    assert wa.table_key("gem_hrdps_continental", 72) is None

    assert wa.table_key("gem_regional", -2) == "rdps_day1"
    assert wa.table_key("gem_regional", 0) == "rdps_day1"
    assert wa.table_key("gem_regional", 47.9) == "rdps_day1"
    assert wa.table_key("gem_regional", 48) == "rdps_day2"
    assert wa.table_key("gem_regional", 72) == "rdps_day2"

    assert wa.table_key("other_model", 1) is None
    assert wa.table_key("", 1) is None
    assert wa.table_key(None, 1) is None


def test_adjust_grid_qmap_floor_gusts_none_and_immutability():
    fix = _hand_fix()
    table = fix["inputs"]["hrdps_day1"]["table"]
    run = NOW
    raw_grid = {
        "id": "gem_hrdps_continental",
        "run": run,
        "lat": 53.83,
        "lon": -128.83,
        "hours": [
            # 0: inflow (200 deg), wind 18 km/h (5 m/s) -> qmap boosts above raw; gust 25 < corrected wind -> raised.
            {"time": run + 3600, "wind": 18.0, "direction": 200.0, "gust": 25.0, "rain": 0.0, "visibility": None},
            # 1: inflow (200 deg), wind 18 km/h -> corrected ~33.3 km/h; gust 50 > corrected -> kept at 50.
            {"time": run + 2 * 3600, "wind": 18.0, "direction": 200.0, "gust": 50.0, "rain": 0.0, "visibility": None},
            # 2: inflow (200 deg), wind 18 km/h, gust None -> gust becomes corrected wind.
            {"time": run + 3 * 3600, "wind": 18.0, "direction": 200.0, "gust": None, "rain": 0.0, "visibility": None},
            # 3: outflow (10 deg), table maps 5 m/s -> 2.5 m/s (9 km/h) < raw 18 -> floored at raw 18.
            {"time": run + 4 * 3600, "wind": 18.0, "direction": 10.0, "gust": 22.0, "rain": 0.0, "visibility": None},
            # 4: wind None -> untouched.
            {"time": run + 5 * 3600, "wind": None, "direction": 200.0, "gust": 15.0, "rain": 0.0, "visibility": None},
            # 5: direction None -> no table applied, keeps raw values.
            {"time": run + 6 * 3600, "wind": 18.0, "direction": None, "gust": 12.0, "rain": 0.0, "visibility": None},
            # 6: HRDPS at lead 48 h -> no table, keeps raw values.
            {"time": run + 48 * 3600, "wind": 18.0, "direction": 200.0, "gust": 20.0, "rain": 0.0, "visibility": None},
            # 7: negative lead -> counts as 0 h (hrdps_day1) and gets adjusted.
            {"time": run - 3600, "wind": 18.0, "direction": 200.0, "gust": 25.0, "rain": 0.0, "visibility": None},
        ],
    }
    snapshot = copy.deepcopy(raw_grid)

    adjusted = wa.adjust_grid(raw_grid, fix)
    assert raw_grid == snapshot  # input untouched
    assert adjusted is not raw_grid
    assert adjusted["wind_adjusted"] is True

    expected_inflow = wf.apply_qmap(table, 18.0 / 3.6, 200.0) * 3.6
    h = adjusted["hours"]

    # Row 0: boosted wind, gust raised to corrected wind.
    assert h[0]["wind"] == pytest.approx(expected_inflow, abs=0.01)
    assert h[0]["wind"] > 18.0
    assert h[0]["wind_model"] == 18.0
    assert h[0]["gust_model"] == 25.0
    assert h[0]["gust"] == h[0]["wind"]

    # Row 1: gust stays at higher raw gust.
    assert h[1]["wind"] == pytest.approx(expected_inflow, abs=0.01)
    assert h[1]["gust_model"] == 50.0
    assert h[1]["gust"] == 50.0

    # Row 2: missing gust gets corrected wind.
    assert h[2]["gust_model"] is None
    assert h[2]["gust"] == h[2]["wind"]

    # Row 3: floored at raw wind (never lowered).
    assert h[3]["wind"] == 18.0
    assert h[3]["wind_model"] == 18.0
    assert h[3]["gust"] == 22.0
    assert h[3]["gust_model"] == 22.0

    # Row 4: None wind untouched.
    assert h[4]["wind"] is None
    assert h[4]["wind_model"] is None
    assert h[4]["gust"] == 15.0
    assert h[4]["gust_model"] == 15.0

    # Row 5: None direction keeps raw values.
    assert h[5]["wind"] == 18.0
    assert h[5]["wind_model"] == 18.0
    assert h[5]["gust"] == 12.0
    assert h[5]["gust_model"] == 12.0

    # Row 6: HRDPS lead 48 h keeps raw values.
    assert h[6]["wind"] == 18.0
    assert h[6]["wind_model"] == 18.0
    assert h[6]["gust"] == 20.0
    assert h[6]["gust_model"] == 20.0

    # Row 7: negative lead counts as 0 h (hrdps_day1).
    assert h[7]["wind"] == pytest.approx(expected_inflow, abs=0.01)
    assert h[7]["wind_model"] == 18.0

    # When fix is None, wind_adjusted is False and raw values stay intact.
    no_fix = wa.adjust_grid(raw_grid, None)
    assert no_fix["wind_adjusted"] is False
    assert no_fix["hours"][0]["wind"] == 18.0
    assert no_fix["hours"][0]["wind_model"] == 18.0
    assert no_fix["hours"][0]["gust"] == 25.0
    assert no_fix["hours"][0]["gust_model"] == 25.0


def test_adjust_grid_supports_lookup_method_and_unchanged_flag():
    lookup_fix = {
        "version": 1,
        "inputs": {
            "hrdps_day1": {
                "method": "lookup",
                "table": {"sectors": {"inflow": {"5": 8.0}}, "all": {"5": 7.0}},
            },
            "rdps_day1": {"method": "lookup", "table": {"sectors": {}, "all": {"5": 7.0}}},
            "rdps_day2": {"method": "lookup", "table": {"sectors": {}, "all": {"5": 7.0}}},
        },
    }
    grid = {
        "id": "gem_hrdps_continental",
        "run": NOW,
        "lat": 53.83,
        "lon": -128.83,
        "hours": [{"time": NOW, "wind": 18.0, "direction": 200.0, "gust": 20.0, "rain": 0.0, "visibility": None}],
    }
    out = wa.adjust_grid(grid, lookup_fix)
    assert out["wind_adjusted"] is True
    assert out["hours"][0]["wind"] == pytest.approx(8.0 * 3.6, abs=0.01)
    assert out["hours"][0]["gust"] == out["hours"][0]["wind"]

    # Grid where no row changes (HRDPS >= 48 h) gets wind_adjusted False.
    late_grid = {
        **grid,
        "hours": [{"time": NOW + 48 * 3600, "wind": 18.0, "direction": 200.0, "gust": 20.0, "rain": 0.0, "visibility": None}],
    }
    late_out = wa.adjust_grid(late_grid, lookup_fix)
    assert late_out["wind_adjusted"] is False


def test_load_rejects_bad_files_and_accepts_valid(tmp_path):
    assert wa.load(tmp_path / "does-not-exist.json") is None

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    assert wa.load(bad_json) is None

    wrong_version = tmp_path / "wrong_version.json"
    doc = _hand_fix()
    doc["version"] = 2
    wrong_version.write_text(json.dumps(doc), encoding="utf-8")
    assert wa.load(wrong_version) is None

    bool_version = tmp_path / "bool_version.json"
    doc = _hand_fix()
    doc["version"] = True
    bool_version.write_text(json.dumps(doc), encoding="utf-8")
    assert wa.load(bool_version) is None

    missing_input = tmp_path / "missing_input.json"
    doc = _hand_fix()
    del doc["inputs"]["rdps_day2"]
    missing_input.write_text(json.dumps(doc), encoding="utf-8")
    assert wa.load(missing_input) is None

    bad_method = tmp_path / "bad_method.json"
    doc = _hand_fix()
    doc["inputs"]["hrdps_day1"]["method"] = "linear"
    bad_method.write_text(json.dumps(doc), encoding="utf-8")
    assert wa.load(bad_method) is None

    missing_table = tmp_path / "missing_table.json"
    doc = _hand_fix()
    del doc["inputs"]["rdps_day1"]["table"]
    missing_table.write_text(json.dumps(doc), encoding="utf-8")
    assert wa.load(missing_table) is None

    valid = tmp_path / "valid.json"
    valid_doc = _hand_fix()
    valid.write_text(json.dumps(valid_doc), encoding="utf-8")
    loaded = wa.load(valid)
    assert loaded == valid_doc


def test_publish_with_tmp_fix_and_missing_fix_and_schema(tmp_path, monkeypatch):
    schema = json.loads(SCHEMA_PATH.read_bytes())

    def fake_grid():
        return {
            "latitude": 53.83,
            "longitude": -128.83,
            "hourly_units": {**dict(zip(ch.FIELDS, ch.UNITS)), "time": "unixtime"},
            "hourly": {
                **{k: [v] for k, v in zip(ch.FIELDS, (18.0, 200.0, 25.0, 0.0, None))},
                "time": [NOW],
            },
        }

    def fake_get(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": NOW - 600, "last_run_availability_time": NOW - 600}
        return fake_grid()

    def fake_read(url):
        return BUOY if "ndbc" in url else json.dumps(_feature())

    fix_path = tmp_path / "wind-fix.json"
    fix_path.write_text(json.dumps(_hand_fix("2026-12-06T07:05:00Z")), encoding="utf-8")
    monkeypatch.setattr(pub, "WIND_FIX", fix_path)

    state, output = tmp_path / "state", tmp_path / "public/marine"
    doc = pub.publish(state, output, now=NOW, get=fake_get, read_url=fake_read, sleep=lambda _: None)
    validate(doc, schema)

    assert doc["model"]["wind_fix"] == {
        "adjusted": True,
        "buoy": "46181",
        "fit_end": "2026-12-06T07:05:00Z",
    }
    assert all(g["wind_adjusted"] is True for g in doc["model"]["grids"])
    assert len(doc["model"]["hours"]) == 1
    row = doc["model"]["hours"][0]
    assert row["wind_model"] == 18.0
    assert row["wind"] > row["wind_model"]
    assert row["wind"] >= row["wind_model"]
    assert row["gust"] >= row["wind"]
    assert row["gust_model"] == 25.0

    # Saved state keeps raw grids untouched so hourly publishes never double-apply the fix.
    for model in ch.MODELS:
        saved = json.loads((state / ch.AREA["id"] / f"{model}.json").read_bytes())
        assert "wind_adjusted" not in saved
        assert saved["hours"][0]["wind"] == 18.0
        assert "wind_model" not in saved["hours"][0]

    # With missing fix file: adjusted is False, fit_end is None, winds equal raw.
    monkeypatch.setattr(pub, "WIND_FIX", tmp_path / "missing-wind-fix.json")
    state2, output2 = tmp_path / "state2", tmp_path / "public2/marine"
    raw_doc = pub.publish(state2, output2, now=NOW, get=fake_get, read_url=fake_read, sleep=lambda _: None)
    validate(raw_doc, schema)

    assert raw_doc["model"]["wind_fix"] == {
        "adjusted": False,
        "buoy": "46181",
        "fit_end": None,
    }
    assert all(g["wind_adjusted"] is False for g in raw_doc["model"]["grids"])
    raw_row = raw_doc["model"]["hours"][0]
    assert raw_row["wind"] == 18.0
    assert raw_row["wind_model"] == 18.0
    assert raw_row["gust"] == 25.0
    assert raw_row["gust_model"] == 25.0

    # With fix present but no active model grids: adjusted is False.
    monkeypatch.setattr(pub, "WIND_FIX", fix_path)

    def refuse(*_args, **_kwargs):
        raise OSError("models unavailable")

    empty_doc = pub.publish(tmp_path / "state3", tmp_path / "public3/marine", now=NOW, get=refuse,
                            read_url=fake_read, sleep=lambda _: None)
    validate(empty_doc, schema)
    assert empty_doc["model"]["grids"] == []
    assert empty_doc["model"]["wind_fix"]["adjusted"] is False


def test_shipped_fix_is_monotonic_for_hrdps_and_rdps():
    fix = wa.load(SHIPPED_FIX)
    assert fix is not None

    cases = [
        ("gem_hrdps_continental", 3600),       # hrdps_day1
        ("gem_regional", 3600),                # rdps_day1
        ("gem_regional", 48 * 3600),           # rdps_day2
    ]
    for model_id, lead_s in cases:
        for direction in range(0, 360, 5):
            grid = {
                "id": model_id,
                "run": NOW,
                "lat": 53.83,
                "lon": -128.83,
                "hours": [
                    {
                        "time": NOW + lead_s,
                        "wind": float(w),
                        "direction": float(direction),
                        "gust": float(w),
                        "rain": 0.0,
                        "visibility": None,
                    }
                    for w in range(0, 101)
                ],
            }
            adjusted = wa.adjust_grid(grid, fix)
            assert adjusted["wind_adjusted"] is True
            prev = -1.0
            for raw_w, row in enumerate(adjusted["hours"]):
                corr = row["wind"]
                assert corr >= raw_w, (model_id, lead_s, direction, raw_w, corr)
                assert corr >= prev, (model_id, lead_s, direction, raw_w, prev, corr)
                prev = corr
