"""Regression checks for research-only cost model."""
import sys
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1] / "docs/research/places_location"
sys.path.insert(0, str(RESEARCH))
import place_scaling as cost


SIZES = cost.Sizes(25_000, 5_000, 40_000, 6_000, 13_000, 2_000, 26_000, 11_000)


def test_place_engine_reuses_the_station_forecast_across_users():
    a = cost.scenario("station places", 1_000, 100, SIZES)
    b = cost.scenario("station places", 1_000_000, 100, SIZES)
    assert a["api_day"] == b["api_day"] == 39_500
    assert a["actions_minutes_month"] == b["actions_minutes_month"]
    assert b["delivered_GB_month"] == a["delivered_GB_month"] * 1_000


def test_phone_queries_and_cell_cache_scale_differently():
    phone = cost.scenario("phone", 1_000, 100, SIZES)
    edge = cost.scenario("cell cache", 1_000, 100, SIZES)
    assert phone["api_day"] == 39_500 + 18_000
    assert edge["api_day"] == 39_500 + 7_200
    full = cost.scenario("full grid", 1_000_000, 100, SIZES)
    saturated = cost.scenario("cell cache", 1_000_000, 100, SIZES)
    assert full["api_day"] == saturated["api_day"]
    assert full["actions_minutes_month"] > saturated["actions_minutes_month"]


def test_monthly_volume_and_storage_billing_boundaries():
    assert cost.api_eur(300_000) == 0
    assert cost.api_eur(300_001) == 99
    assert cost.api_eur(5_000_001) == 160
    assert cost.api_eur(20_000_001) == 345
    assert cost.r2_standard(10e9, 10e6, 1e6) == 0
    assert cost.r2_standard(10e9 + 1, 10e6 + 1, 1e6 + 1) == 4.88
    assert cost.seed(100, SIZES)["weighted_api_seed"] == 198_000


def test_hybrid_keeps_cards_on_pages_and_charges_paid_worker_overage():
    edge = cost.scenario("cell cache", 1_000_000, 1_000, SIZES)
    assert edge["pages_GB_month"] == 2
    assert edge["delivered_GB_month"] == 302
    assert cost.worker_standard(10_000_000, 30_000_000) == 5
    assert cost.worker_standard(11_000_000, 31_000_000) == 5.32


def test_bulk_seed_limits_public_run_storage_to_three_months():
    seed = cost.seed(100, SIZES)
    assert seed["aws_recent_variable_runs"] == 90 * 9 * 2
    assert seed["api_older_110_days_plus_previous"] == 100 * 9 * (20 + 110)
    assert seed["http_forecast_requests"] == 100 * 9 * 201
    assert seed["min_days_at_5000"] == 40
    assert seed["aws_GB_at_64KiB_point_range"] == 10.617
