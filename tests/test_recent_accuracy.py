"""Unit tests for backend/scripts/recent_accuracy.py using synthetic fixtures."""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import recent_accuracy as ra  # noqa: E402


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
        encoding="utf-8",
    )


ISSUES_HDR = [
    "slot", "slot_start", "issue_date", "issued_at", "lead", "target_date",
    "high", "obs_high", "low", "obs_low", "precip_mm", "precip_chance", "obs_precip", "certainty",
]
SCORES_HDR = [
    "issue_date", "fetched_at", "source", "kind", "lead", "target_date",
    "var", "forecast", "obs", "error",
]


def test_signed_error_direction_and_n_under_10(tmp_path: Path):
    """Positive signed error means too warm (ours minus seen); n < 10 sets too_few."""
    rows = []
    start = dt.date(2026, 12, 1)
    # 9 days at lead 1 (too few), all +1.5 C too warm for high, -2.0 C too cold for low.
    for i in range(9):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=1)
        rows.append([
            "morning", f"{id_}T13:00:00Z", id_.isoformat(), f"{id_}T13:10:00Z", 1, td.isoformat(),
            6.5, 5.0, -1.0, 1.0, 0.0, 10, 0.0, 85,
        ])
    # 10 days at lead 3 (enough), all +1.0 C too warm for high.
    for i in range(10):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=3)
        rows.append([
            "morning", f"{id_}T13:00:00Z", id_.isoformat(), f"{id_}T13:10:00Z", 3, td.isoformat(),
            6.0, 5.0, 0.0, 0.0, 0.0, 10, 0.0, 85,
        ])
    # Evening row must not affect morning.
    rows.append([
        "evening", "2026-12-01T01:00:00Z", "2026-11-30", "2026-12-01T01:10:00Z", 1, "2026-12-01",
        50.0, 5.0, 50.0, 1.0, 0.0, 10, 0.0, 85,
    ])
    _write_csv(tmp_path / "kitimat" / "live_issues.csv", ISSUES_HDR, rows)

    df, status = ra.load_live_issues(tmp_path, "kitimat")
    assert status == "ok"
    m = {(r["var"], r["lead"]): r for r in ra.temp_metrics(df, "morning")}

    assert m[("high", 1)]["n"] == 9
    assert m[("high", 1)]["too_few"] is True
    assert m[("high", 1)]["bias"] == pytest.approx(1.5)
    assert m[("high", 1)]["mae"] == pytest.approx(1.5)
    assert m[("low", 1)]["bias"] == pytest.approx(-2.0)

    assert m[("high", 3)]["n"] == 10
    assert m[("high", 3)]["too_few"] is False
    assert m[("high", 3)]["bias"] == pytest.approx(1.0)


def test_pairing_and_block_bootstrap(tmp_path: Path):
    """Pairing matches exact (place, lead, target_date), ignores ensembles, keeps
    last fetched_at per issue_date, and computes plain mean on the same dates."""
    start = dt.date(2026, 12, 1)
    issue_rows = []
    score_rows = []
    # 12 target dates for ours (days 0..11); source_a covers days 0..9 (10 paired days),
    # source_b covers days 0..9 + extra day 15 (unmatched).
    for i in range(12):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=1)
        # Ours: obs=10.0, fc=11.0 -> abs err = 1.0
        issue_rows.append([
            "morning", f"{id_}T13:00:00Z", id_.isoformat(), f"{id_}T13:10:00Z", 1, td.isoformat(),
            11.0, 10.0, 2.0, 2.0, 0.0, 0, 0.0, 80,
        ])
    for i in range(10):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=1)
        # Earlier stale pull for source_a (fc=20.0) should be superseded by later pull (fc=12.0, abs err=2.0).
        score_rows.append([id_.isoformat(), f"{id_}T06:00:00Z", "src_a", "deterministic", 1, td.isoformat(), "tmax", 20.0, 10.0, 10.0])
        score_rows.append([id_.isoformat(), f"{id_}T18:00:00Z", "src_a", "deterministic", 1, td.isoformat(), "tmax", 12.0, 10.0, 2.0])
        # source_b: fc=14.0 -> abs err=4.0; plain mean of src_a (12) and src_b (14) = 13.0 -> abs err=3.0
        score_rows.append([id_.isoformat(), f"{id_}T18:00:00Z", "src_b", "deterministic", 1, td.isoformat(), "tmax", 14.0, 10.0, 4.0])
        # Ensemble row must be ignored.
        score_rows.append([id_.isoformat(), f"{id_}T18:00:00Z", "ens_x", "ensemble", 1, td.isoformat(), "tmax", 10.0, 10.0, 0.0])
    # Unmatched target date in live_scores.csv (day 15) must not enter paired set.
    score_rows.append(["2026-12-15", "2026-12-15T18:00:00Z", "src_b", "deterministic", 1, "2026-12-16", "tmax", 10.0, 10.0, 0.0])

    _write_csv(tmp_path / "kitimat" / "live_issues.csv", ISSUES_HDR, issue_rows)
    _write_csv(tmp_path / "kitimat" / "live_scores.csv", SCORES_HDR, score_rows)

    issues_df, _ = ra.load_live_issues(tmp_path, "kitimat")
    scores_df = ra.load_live_scores(tmp_path, "kitimat")
    assert "ens_x" not in set(scores_df["source"])

    paired = ra.build_paired_rows(issues_df, scores_df, "morning", "kitimat", var="tmax")
    summary = {r["comparator"]: r for r in ra.summarize_paired(paired, ("comparator",))}

    assert summary["src_a"]["n_days"] == 10
    assert summary["src_a"]["ours_mae"] == pytest.approx(1.0)
    assert summary["src_a"]["other_mae"] == pytest.approx(2.0)
    assert summary["src_a"]["diff"] == pytest.approx(-1.0)
    assert summary["src_a"]["ci_lo"] == pytest.approx(-1.0)
    assert summary["src_a"]["ci_hi"] == pytest.approx(-1.0)

    assert summary["plain_mean"]["n_days"] == 10
    assert summary["plain_mean"]["other_mae"] == pytest.approx(3.0)
    assert summary["plain_mean"]["diff"] == pytest.approx(-2.0)


def test_warm_bias_split_and_dec16_exclusion(tmp_path: Path):
    """Warm bias splits at obs_high <= 2.0 C vs > 2.0 C, counts distinct days
    separately from rows, and checks exclusion of 2026-12-16."""
    rows = [
        # 2026-12-16 at leads 1 and 2 (1 distinct day, 2 rows), obs_high=0.1, very warm (+3.0)
        ["morning", "2026-12-15T13:00:00Z", "2026-12-15", "2026-12-15T13:10:00Z", 1, "2026-12-16", 3.1, 0.1, -1.0, -1.0, 0.0, 0, 0.0, 85],
        ["morning", "2026-12-14T13:00:00Z", "2026-12-14", "2026-12-14T13:10:00Z", 2, "2026-12-16", 3.1, 0.1, -1.0, -1.0, 0.0, 0, 0.0, 85],
        # 2026-12-17 at lead 1, obs_high=2.0 (exact boundary -> <= 2 C), bias +0.5
        ["morning", "2026-12-16T13:00:00Z", "2026-12-16", "2026-12-16T13:10:00Z", 1, "2026-12-17", 2.5, 2.0, -1.0, -1.0, 0.0, 0, 0.0, 85],
        # 2026-12-18 at lead 1, obs_high=2.1 (> 2 C), bias -0.5
        ["morning", "2026-12-17T13:00:00Z", "2026-12-17", "2026-12-17T13:10:00Z", 1, "2026-12-18", 1.6, 2.1, -1.0, -1.0, 0.0, 0, 0.0, 85],
    ]
    _write_csv(tmp_path / "kitimat" / "live_issues.csv", ISSUES_HDR, rows)
    df, _ = ra.load_live_issues(tmp_path, "kitimat")

    with_16 = {(r["lead_pool"], r["bucket"]): r for r in ra.warm_bias_check(df, "morning")}
    without_16 = {
        (r["lead_pool"], r["bucket"]): r
        for r in ra.warm_bias_check(df, "morning", exclude_date=dt.date(2026, 12, 16))
    }

    c_all = with_16[("1-3", "le_2c")]
    assert c_all["days"] == 2
    assert c_all["rows"] == 3
    assert c_all["bias"] == pytest.approx((3.0 + 3.0 + 0.5) / 3, abs=1e-4)
    assert c_all["too_few"] is True

    c_no16 = without_16[("1-3", "le_2c")]
    assert c_no16["days"] == 1
    assert c_no16["rows"] == 1
    assert c_no16["bias"] == pytest.approx(0.5)

    w_all = with_16[("1-3", "gt_2c")]
    assert w_all["days"] == 1
    assert w_all["bias"] == pytest.approx(-0.5)


def test_wet_threshold_and_rain_baselines(tmp_path: Path):
    """Wet = obs_precip >= 0.2 mm; wet call = precip_chance >= 50%."""
    # 4 cases:
    # day 0: obs=0.20 (wet), chance=50 (wet call) -> TP
    # day 1: obs=0.19 (dry), chance=50 (wet call) -> FP
    # day 2: obs=1.00 (wet), chance=49 (dry call) -> FN
    # day 3: obs=0.00 (dry), chance=0  (dry call) -> TN
    cases = [(0.20, 50), (0.19, 50), (1.00, 49), (0.00, 0)]
    start = dt.date(2026, 12, 1)
    rows = []
    for i, (obs_p, ch) in enumerate(cases):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=1)
        rows.append([
            "morning", f"{id_}T13:00:00Z", id_.isoformat(), f"{id_}T13:10:00Z", 1, td.isoformat(),
            5.0, 5.0, 1.0, 1.0, 1.0, ch, obs_p, 80,
        ])
    _write_csv(tmp_path / "kitimat" / "live_issues.csv", ISSUES_HDR, rows)
    df, _ = ra.load_live_issues(tmp_path, "kitimat")
    r1 = next(r for r in ra.rain_metrics(df, "morning") if r["lead"] == 1)

    assert r1["n"] == 4
    assert r1["wet_days"] == 2
    assert r1["hit_rate"] == pytest.approx(0.5)   # 1 / 2
    assert r1["far"] == pytest.approx(0.5)        # 1 / 2
    expected_brier = ((0.5 - 1.0) ** 2 + (0.5 - 0.0) ** 2 + (0.49 - 1.0) ** 2 + (0.0 - 0.0) ** 2) / 4
    assert r1["brier"] == pytest.approx(expected_brier, abs=1e-4)
    assert r1["always_wet_hit"] == pytest.approx(1.0)
    assert r1["always_wet_far"] == pytest.approx(0.5)
    assert r1["always_wet_brier"] == pytest.approx(0.5)
    assert r1["always_dry_hit"] == pytest.approx(0.0)
    assert r1["always_dry_far"] is None
    assert r1["always_dry_brier"] == pytest.approx(0.5)


def test_certainty_bands_and_scopes(tmp_path: Path):
    """Certainty groups into 10-point bands and computes share within 2.0 C."""
    assert ra.certainty_band(0) == "0 to 9%"
    assert ra.certainty_band(79.9) == "70 to 79%"
    assert ra.certainty_band(80.0) == "80 to 89%"
    assert ra.certainty_band(95.0) == "90 to 100%"
    assert ra.certainty_band(100.0) == "90 to 100%"

    kit_rows = [
        # band 80 to 89%: 2 rows on 2 days, 1 within 2.0 C (err=2.0), 1 outside (err=2.1)
        ["morning", "2026-12-01T13:00:00Z", "2026-12-01", "2026-12-01T13:10:00Z", 1, "2026-12-02", 7.0, 5.0, 0.0, 0.0, 0.0, 0, 0.0, 85],
        ["morning", "2026-12-02T13:00:00Z", "2026-12-02", "2026-12-02T13:10:00Z", 1, "2026-12-03", 7.1, 5.0, 0.0, 0.0, 0.0, 0, 0.0, 89],
    ]
    vic_rows = [
        # band 80 to 89%: 1 row on same date 2026-12-02, within 2.0 C (err=0.5)
        ["morning", "2026-12-01T13:00:00Z", "2026-12-01", "2026-12-01T13:10:00Z", 1, "2026-12-02", 8.5, 8.0, 0.0, 0.0, 0.0, 0, 0.0, 82],
    ]
    _write_csv(tmp_path / "kitimat" / "live_issues.csv", ISSUES_HDR, kit_rows)
    _write_csv(tmp_path / "victoria" / "live_issues.csv", ISSUES_HDR, vic_rows)
    df_k, _ = ra.load_live_issues(tmp_path, "kitimat")
    df_v, _ = ra.load_live_issues(tmp_path, "victoria")
    by_place = {"kitimat": df_k, "victoria": df_v}

    four = ra.certainty_calibration(by_place, "morning", ["kitimat"])
    assert len(four) == 1
    assert four[0]["band"] == "80 to 89%"
    assert four[0]["days"] == 2
    assert four[0]["rows"] == 2
    assert four[0]["within_2c"] == pytest.approx(0.5)

    pooled = ra.certainty_calibration(by_place, "morning", ["kitimat", "victoria"])
    assert pooled[0]["days"] == 2  # distinct target dates across both places
    assert pooled[0]["rows"] == 3
    assert pooled[0]["within_2c"] == pytest.approx(2.0 / 3.0, abs=1e-4)


def test_missing_files_sky_word_and_yuma_empty(tmp_path: Path):
    """Missing live_issues.csv -> no_station_truth (still scores sky); header-only -> empty."""
    # Place with no station truth: no live_issues.csv, but has sky files.
    df_none, st_none = ra.load_live_issues(tmp_path, "lakelse-lake", has_truth_cfg=False)
    assert df_none is None
    assert st_none == "no_station_truth"

    # Yuma: header-only live_issues.csv -> empty.
    _write_csv(tmp_path / "yuma" / "live_issues.csv", ISSUES_HDR, [])
    _, st_yuma = ra.load_live_issues(tmp_path, "yuma", has_truth_cfg=True)
    assert st_yuma == "empty"

    # Sky word for lakelse-lake: 2 dry rows (1 right, 1 wrong), 1 wet row (ignored),
    # 1 non-goes truth row (ignored).
    _write_jsonl(tmp_path / "lakelse-lake" / "sky" / "issued.jsonl", [
        {"issue_date": "2026-12-10", "date": "2026-12-11", "lead": 1, "condition": "cloudy", "sky_breaks": True, "dry": True},
        {"issue_date": "2026-12-11", "date": "2026-12-12", "lead": 1, "condition": "clear", "sky_breaks": False, "dry": True},
        {"issue_date": "2026-12-12", "date": "2026-12-13", "lead": 1, "condition": "rain", "sky_breaks": False, "dry": False},
    ])
    _write_jsonl(tmp_path / "lakelse-lake" / "sky" / "truth.jsonl", [
        {"date": "2026-12-11", "source": "goes", "word": "breaks"},
        {"date": "2026-12-12", "source": "goes", "word": "cloudy"},
        {"date": "2026-12-12", "source": "observer", "word": "sunny"},
        {"date": "2026-12-13", "source": "goes", "word": "cloudy"},
    ])
    sky = {r["lead"]: r for r in ra.sky_word_metrics(tmp_path, "lakelse-lake")}
    assert sky["1"]["n"] == 2
    assert sky["1"]["share_right"] == pytest.approx(0.5)
    assert sky["1"]["baseline_share"] == pytest.approx(0.5)
    assert sky["1"]["too_few"] is True

    # Missing sky files handled cleanly.
    sky_missing = {r["lead"]: r for r in ra.sky_word_metrics(tmp_path, "yuma")}
    assert sky_missing["1-3"]["n"] == 0
    assert sky_missing["1-3"]["too_few"] is True


def test_window_last_30_vs_all_and_idempotent_report(tmp_path: Path):
    """last_30 trims 35 truth dates to 30; running twice writes identical files;
    report stays under 120 lines with no em dash, double hyphen, or 'blend'."""
    store = tmp_path / "store"
    out_dir = tmp_path / "out"
    start = dt.date(2026, 11, 10)

    # Create 35 days for kitimat (so last_30 != all).
    k_rows = []
    s_rows = []
    for i in range(35):
        td = start + dt.timedelta(days=i)
        id_ = td - dt.timedelta(days=1)
        # First 5 days have huge error (+10 C), last 30 days have +1 C error.
        fc = 15.0 if i < 5 else 6.0
        k_rows.append([
            "morning", f"{id_}T13:00:00Z", id_.isoformat(), f"{id_}T13:10:00Z", 1, td.isoformat(),
            fc, 5.0, 0.0, 0.0, 2.0, 80, 1.0 if i % 2 == 0 else 0.0, 85,
        ])
        s_rows.append([
            id_.isoformat(), f"{id_}T18:00:00Z", "ecmwf_ifs", "deterministic", 1, td.isoformat(),
            "tmax", 7.0, 5.0, 2.0,
        ])
    _write_csv(store / "kitimat" / "live_issues.csv", ISSUES_HDR, k_rows)
    _write_csv(store / "kitimat" / "live_scores.csv", SCORES_HDR, s_rows)
    _write_csv(store / "yuma" / "live_issues.csv", ISSUES_HDR, [])

    places_cfg = {
        "places": [
            {"id": "kitimat", "name": "Kitimat", "truth": {"network": "ECCC"}},
            {"id": "terrace", "name": "Terrace", "truth": {"network": "ECCC"}},
            {"id": "lakelse-lake", "name": "Lakelse Lake", "truth": None},
            {"id": "mk-bay-marina", "name": "MK Bay Marina", "truth": None},
            {"id": "victoria", "name": "Victoria", "truth": {"network": "ECCC"}},
            {"id": "powell-river", "name": "Powell River", "truth": {"network": "ECCC"}},
            {"id": "squamish", "name": "Squamish", "truth": {"network": "ECCC"}},
            {"id": "burnaby", "name": "Burnaby", "truth": {"network": "ECCC"}},
            {"id": "vancouver", "name": "Vancouver", "truth": {"network": "ECCC"}},
            {"id": "tsawwassen", "name": "Tsawwassen", "truth": None},
            {"id": "ottawa", "name": "Ottawa", "truth": {"network": "ECCC"}},
            {"id": "yuma", "name": "Yuma", "truth": {"network": "NOAA"}},
        ]
    }
    sources_cfg = {"labels": {"ecmwf_ifs": "ECMWF IFS"}}
    places_path = tmp_path / "places.json"
    sources_path = tmp_path / "sources.json"
    places_path.write_text(json.dumps(places_cfg), encoding="utf-8")
    sources_path.write_text(json.dumps(sources_cfg), encoding="utf-8")

    res1 = ra.run(store, places_path, sources_path, out_dir, snapshot="72c7e33b6")
    md1 = (out_dir / "results.md").read_text(encoding="utf-8")
    csv1 = (out_dir / "summary.csv").read_text(encoding="utf-8")

    # Verify windowing difference between last_30 and all.
    k_30 = next(r for r in res1["windows"]["last_30"]["temp"]["morning"]["kitimat"] if r["var"] == "high" and r["lead"] == 1)
    k_all = next(r for r in res1["windows"]["all"]["temp"]["morning"]["kitimat"] if r["var"] == "high" and r["lead"] == 1)
    assert k_30["n"] == 30
    assert k_30["mae"] == pytest.approx(1.0)
    assert k_all["n"] == 35
    assert k_all["mae"] > 2.0

    # Second run must produce byte-for-byte identical outputs.
    ra.run(store, places_path, sources_path, out_dir, snapshot="72c7e33b6")
    md2 = (out_dir / "results.md").read_text(encoding="utf-8")
    csv2 = (out_dir / "summary.csv").read_text(encoding="utf-8")
    assert md1 == md2
    assert csv1 == csv2

    # Report style and line-count checks.
    assert len(md1.splitlines()) < 120
    assert "\u2014" not in md1
    assert "--" not in md1
    assert "blend" not in md1.lower()
    assert "no station truth" in md1
    assert "empty" in md1
    assert "not independent" in md1
    assert "72c7e33b6" in md1
