"""Regression checks for the station-to-station research pilot."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts/research"))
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
