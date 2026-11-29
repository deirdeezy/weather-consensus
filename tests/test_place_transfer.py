"""Regression checks for the station-to-station research pilot."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/research/places_location"))
import transfer


def test_donor_calibration_excludes_data_at_and_after_issue():
    idx = pd.Index(pd.date_range("2025-01-01", periods=110).date)
    truth = pd.Series(10.0, index=idx)
    f = pd.DataFrame({k: 12 + np.cos(np.arange(len(idx)) + i)
                      for i, k in enumerate("abcd")}, index=idx)
    lead = 4
    target = idx[102]
    issue = target - dt.timedelta(days=lead)
    revised = truth.copy()
    revised.loc[issue:] += 500
    initial = transfer.train(f, truth, lead)
    changed = transfer.train(f, revised, lead)
    for original, altered in zip(initial, changed):
        assert original.loc[target].notna().all()
        pd.testing.assert_series_equal(original.loc[target], altered.loc[target])


def test_comparison_uses_identical_models_and_days():
    idx = pd.Index([dt.date(2026, 8, 1), dt.date(2026, 8, 2)])
    f = pd.DataFrame([[10., 12., 14., 50.], [10., 12., None, 50.]], index=idx, columns=list("abcd"))
    own_bias = f * 0 + 2
    donor_bias = own_bias + 1
    own_mse = f * 0 + 1
    donor_mse = own_mse.copy()
    donor_mse["d"] = np.nan
    result = transfer.compare(f, pd.Series(9., index=idx), (own_bias, own_mse), (donor_bias, donor_mse))
    assert result["days"] == 1
    assert result["transfer_mae_c"] == pytest.approx(0)
    assert result["own_mae_c"] == pytest.approx(1)
    assert result["equal_mae_c"] == pytest.approx(3)


def test_daily_ingest_filters_partner_rows_quality_and_day_mismatch(tmp_path):
    station = transfer.STATIONS[-1]
    rows = [
        {"DATE": "2026-04-01", "STATION": station.id, "TMAX": 14, "TMIN": 1,
         "TMAX_ATTRIBUTES": ",,1", "TMIN_ATTRIBUTES": ",X,1"},
        {"DATE": "2026-04-02", "STATION": station.id, "TMAX": 15, "TMIN": 2,
         "TMAX_ATTRIBUTES": ",,d,0700", "TMIN_ATTRIBUTES": ",,N"},
    ]
    (tmp_path / "truth_us.json").write_text(json.dumps(rows))
    result = transfer.read_obs(tmp_path, station)
    assert list(result.tmax.dropna()) == [14.]
    assert result.tmin.isna().all()


def test_summary_weights_by_days_and_reports_independent_site_count():
    rows = []
    for target, days, mae in [("B", 1, 2.), ("C", 3, 0.)]:
        row = dict(donor="A", target=target, days=days, lead=1, variable="tmin", distance_km=26)
        row.update({f"{name}_mae_c": mae for name in
                    ["transfer", "own", "equal", "transfer_weights_only", "transfer_bias_only"]})
        rows.append(row)
    summary = transfer.summarize(pd.DataFrame(rows), "distance").iloc[0]
    assert (summary.band, summary.pair_days, summary.directed_pairs, summary.targets) == ("25-100", 4, 2, 2)
    assert summary.transfer == pytest.approx(.5)


def test_later_donor_utc_midnight_cannot_leak_across_target_issue():
    pacific = next(x for x in transfer.STATIONS if x.start_utc == 8)
    canada = next(x for x in transfer.STATIONS if x.start_utc == 6)
    frame = pd.DataFrame({"a": [1., 2., 3.]})
    at_target = transfer.donor_at_issue((frame, frame), pacific, canada)[0]
    assert at_target.iloc[2, 0] == 2
    previous = transfer.donor_at_issue((frame, frame), canada, pacific)[0]
    pd.testing.assert_frame_equal(previous, frame)


def test_date_chunks_resume_around_a_timeout_and_reconcile_cost_headers(tmp_path, monkeypatch):
    import io
    import urllib.parse

    station = transfer.STATIONS[0]
    start, end = transfer.START, transfer.START + dt.timedelta(days=2)
    calls = []
    refused = False
    def fake_urlopen(url, timeout):
        nonlocal refused
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        day = query["start_date"][0]
        calls.append(day)
        if day == str(start + dt.timedelta(days=1)) and not refused:
            refused = True
            raise TimeoutError()
        times = [f"{day}T{h:02d}:00" for h in range(24)]
        fields = {f"temperature_2m_previous_day{lead}_{model}": [1.0] * 24
                  for lead in transfer.LEADS for model in transfer.MODELS}
        payload = dict(hourly={"time": times, **fields},
                       hourly_units={"time": "iso8601", **dict.fromkeys(fields, "°C")},
                       latitude=station.lat, longitude=station.lon, elevation=station.height,
                       utc_offset_seconds=0, timezone="GMT", generationtime_ms=1)
        resp = io.BytesIO(json.dumps(payload).encode())
        resp.headers = {"X-RateLimit-Cost": "2.8"}
        return resp

    monkeypatch.setattr(transfer.time, "sleep", lambda _: None)
    monkeypatch.setattr(transfer.urllib.request, "urlopen", fake_urlopen)
    dest = tmp_path / f"models_{station.id}.json"
    with pytest.raises(TimeoutError):
        transfer.fetch_chunks(tmp_path, station, 1, 20, start, end)
    assert not dest.exists()
    with pytest.raises(SystemExit, match="exceed remaining budget"):
        transfer.fetch_chunks(tmp_path, station, 1, 6, start, end)
    transfer.fetch_chunks(tmp_path, station, 1, 20, start, end)
    assert calls == ["2026-04-01", "2026-04-02", "2026-04-02", "2026-04-03"]
    obj = json.loads(dest.read_text())
    assert len(obj["hourly"]["time"]) == 72
    used = sum(json.loads(line)["units"] for line in (tmp_path / "usage.jsonl").read_text().splitlines())
    assert used == pytest.approx(3.0 + 3 * 2.8)
    bad = next(key for key in obj["hourly"] if key != "time")
    obj["hourly_units"][bad] = "°F"
    with pytest.raises(ValueError, match="units"):
        transfer.validate_model(obj, station, start, end)
    obj["hourly_units"][bad] = "°C"
    obj["hourly"]["time"][24] = obj["hourly"]["time"][23]
    with pytest.raises(ValueError, match="UTC forecast hours"):
        transfer.validate_model(obj, station, start, end)


def test_bootstrap_retains_consecutive_target_dates_and_handles_whole_window():
    samples = transfer.block_indices(10, 4, repeats=20)
    assert samples.shape == (20, 10)
    for start, stop in ((0, 4), (4, 8), (8, 10)):
        assert np.all(np.diff(samples[:, start:stop], axis=1) % 10 == 1)
    full = transfer.block_indices(10, 10, repeats=20)
    assert np.all(np.sort(full, axis=1) == np.arange(10))
    with pytest.raises(ValueError, match="Block size"):
        transfer.block_indices(3, 4)
