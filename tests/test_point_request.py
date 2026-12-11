"""Tests for the single Open-Meteo point request and multi-model reply split."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import openmeteo as om  # noqa: E402

EXPECTED_SMITHERS_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=54.78"
    "&longitude=-127.17"
    "&hourly=temperature_2m%2Cprecipitation%2Ccloud_cover%2Csnowfall"
    "%2Crelative_humidity_2m%2Cwind_speed_10m%2Cwind_direction_10m"
    "&models=ecmwf_ifs%2Cecmwf_aifs025_single%2Cncep_gfs_seamless"
    "%2Ccmc_gem_seamless%2Cdwd_icon_seamless%2Cukmo_seamless"
    "%2Cjma_seamless%2Ccma_grapes_global%2Cmeteofrance_seamless"
    "&start_hour=2026-12-11T06%3A00"
    "&end_hour=2026-12-26T06%3A00"
    "&timezone=GMT"
)


def test_smithers_point_url_exact():
    cfg = pf.load_sources_config()
    meta = json.loads((pf.PARITY_DIR / "smithers-2026-12-11.meta.json").read_text())
    url = om.point_url(
        meta["lat"],
        meta["lon"],
        dt.date.fromisoformat(meta["issue_date"]),
        om.point_models(cfg),
    )
    assert url == EXPECTED_SMITHERS_URL


def test_split_smithers_has_nine_sources_361_hours_and_preserves_nulls():
    cfg = pf.load_sources_config()
    reply = json.loads((pf.PARITY_DIR / "smithers-2026-12-11.json").read_text())
    split = om.split_point_reply(reply, pf.models_by_source(cfg))

    assert list(split.keys()) == cfg["deterministic_pool"]
    assert len(split) == 9
    for series in split.values():
        assert len(series["time"]) == 361
        for var in om.MAIN_VARIABLES:
            assert len(series[var]) == 361

    # Shorter-horizon models contain trailing nulls in the raw reply; None must stay None.
    raw_gem_temps = reply["hourly"]["temperature_2m_cmc_gem_seamless"]
    assert any(v is None for v in raw_gem_temps)
    assert split["gem_seamless"]["temperature_2m"] == raw_gem_temps


def test_split_missing_model_variant_omits_ukmo_and_jma():
    cfg = pf.load_sources_config()
    reply = json.loads((pf.PARITY_DIR / "smithers-missing-model.json").read_text())
    split = om.split_point_reply(reply, pf.models_by_source(cfg))

    assert len(split) == 7
    assert "ukmo_seamless" not in split
    assert "jma_seamless" not in split
    for series in split.values():
        assert len(series["time"]) == 361
        for var in om.MAIN_VARIABLES:
            assert len(series[var]) == 361


def test_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 2

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        fresh = pf.build_request_expected(reply, meta, cfg)
        on_disk = json.loads(pf.request_expected_path_for(reply_path).read_text())
        assert on_disk == fresh, f"drift in {pf.request_expected_path_for(reply_path).name}"
