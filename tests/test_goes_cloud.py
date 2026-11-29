"""Research-only cloud sampling and matching tests with synthetic measurements."""

import datetime as dt
import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/research/goes_cloud"))
import goes_cloud as goes
import score_goes_cloud as score

PROJ = {"sweep_angle_axis": b"x", "semi_major_axis": 6378137,
        "semi_minor_axis": 6356752.31414, "longitude_of_projection_origin": -137,
        "perspective_point_height": 35786023}


def test_sampling_is_seasonal_and_respects_bounds():
    hours = list(goes.schedule(dt.date(2024, 5, 18), dt.date(2024, 8, 4)))
    assert sorted(set(h.day for h in hours if h.month == 5)) == [18]
    assert sorted(set(h.day for h in hours if h.month == 7)) == [4, 11, 18, 25]
    assert all(h.tzinfo == dt.UTC and h.hour % 3 == 0 for h in hours)
    assert len(set(hours)) == len(hours)
    with pytest.raises(ValueError):
        list(goes.schedule(dt.date(2023, 5, 16), dt.date(2023, 8, 1)))


def test_projection_axes_and_visibility():
    assert goes.scan_angles(0, -137, PROJ) == (0., 0.)
    x, y = goes.scan_angles(54, -128, PROJ)
    assert 0 < x < y < 0.1519
    with pytest.raises(ValueError, match="visible"):
        goes.scan_angles(0, 43, PROJ)


@pytest.mark.parametrize(("limit", "scale", "raw"),
                         [(100, 1., 50), (10000, 0.0001, 5000)])
def test_hdf_packing_descending_y_and_quality(limit, scale, raw):
    h5py = pytest.importorskip("h5py")
    out = io.BytesIO()
    with h5py.File(out, "w") as h:
        h.create_dataset("goes_imager_projection", data=0).attrs.update(PROJ)
        h.create_dataset("x", data=[-0.1, 0, .1])
        h.create_dataset("y", data=[.15, 0, -.15])
        quality = h.create_dataset("DQF", data=np.ones((3, 3), dtype="u1"))
        tcf = h.create_dataset("TCF", data=np.zeros((3, 3), dtype="u2"))
        tcf.attrs.update({"valid_range": [0, limit], "scale_factor": scale, "_FillValue": 65535})
        quality[1, 1] = 0
        tcf[1, 1] = raw
    sites = [{"id": "center", "lat": 0, "lon": -137}, {"id": "north", "lat": 54, "lon": -128}]
    result = goes.pixels(out.getvalue(), sites)
    assert result["center"]["cloud_pct"] == 50
    assert [result["north"][k] for k in ("cloud_pct", "dqf", "x", "y")] == [None, 1, 1, 0]


def test_select_first_scan_and_latest_revision(monkeypatch):
    hour = dt.datetime(2024, 7, 18, 12, tzinfo=dt.UTC)
    prefix = "ABI-L2-CCLF/2024/200/12/OR_ABI-L2-CCLF-M6_G18_s"
    keys = [prefix + "20242001200226_e20242001209534_c" + commit + ".nc"
            for commit in ["20242001216344", "20242001217344"]]
    listing = "<ListBucketResult>" + "".join("<Contents><Key>" + k + "</Key></Contents>" for k in keys) + "</ListBucketResult>"
    urls = []

    def fetch(url):
        urls.append(url)
        return listing.encode() if len(urls) == 1 else b"mock"

    monkeypatch.setattr(goes, "fetch", fetch)
    monkeypatch.setattr(goes, "pixels", lambda content, places: {})
    assert goes.fetch_scan(hour, [])["key"] == keys[-1]
    assert urls[-1].endswith(keys[-1])


def test_scores_require_colocated_good_truth_and_future_valid_time(tmp_path, monkeypatch):
    store, cache = tmp_path / "store", tmp_path / "points"
    directory = store / "kitimat"
    directory.mkdir(parents=True)
    hours = ["2024-07-18T12:00:00Z", "2024-07-18T13:00:00Z"]
    record = {"issued_at": "2024-07-18T11:05:00Z", "method": "published_beta_v1",
              "by_source_fields": ["cloud_pct"],
              "strip": [{"valid": t, "h": h, "by_source": {"one_model": [50.]}, "cloud": 50.,
                         "condition": "partly"} for h, t in enumerate(hours, 1)]}
    (directory / "now_log.jsonl").write_text(json.dumps(record) + "\n" + json.dumps(record))
    for i, (hour, q) in enumerate(zip(hours, (0, 1))):
        goes.save_scan(cache / "2024-07" / f"scan{i}.json", {"hour": hour, "pixels": {
            "kitimat": {"cloud_pct": 60, "dqf": q}, "terrace": {"cloud_pct": 100, "dqf": 0}}})
    import pandas as pd
    monkeypatch.setattr(score.nowcast, "truth", lambda *_: pd.DataFrame(
        [{"valid": hours[0], "wet": False, "phase": None}]).set_index("valid"))
    result = score.analyze(cache, store)
    assert result["forecast_inputs"]["kitimat"]["forecast_rows"] == 4
    cloud = result["scores"]["model_cloud/kitimat/JJA/one_model/1h"]
    assert (cloud["n"], cloud["mae_percentage_points"]) == (1, 10.)
    assert result["scores"]["condition/kitimat/JJA/logged_published_beta_v1/1h"]["agreement_pct"] == 100.
    assert all("2h" not in key for key in result["scores"])
    assert result["airport_hours_supplied"] == 0


def test_full_cloud_boundary_is_sensitivity_only(tmp_path):
    hour = "2024-07-18T12:00:00+00:00"
    yes = {"dqf": 0, "cloud_pct": None, "tcf_raw": 65531, "tcf_valid_max": 65530,
           "tcf_fill": 65535, "tcf_decoded": 1.0000031}
    no = dict(yes, dqf=2)
    goes.save_scan(tmp_path / "month/file.json", {"hour": hour, "pixels": {"kitimat": yes, "terrace": no}})
    strict, quality = score.read_points(tmp_path)
    sensitivity, _ = score.read_points(tmp_path, rounded_full=True)
    key = dt.datetime.fromisoformat(hour)
    assert strict[key] == {"kitimat": None, "terrace": None}
    assert sensitivity[key] == {"kitimat": 100., "terrace": None}
    assert quality["JJA/kitimat/rounded_full"] == 1


def test_supplemental_hours_get_frozen_cutoff(tmp_path):
    day = dt.date(2024, 7, 17)
    log = tmp_path / "log"
    log.write_text(json.dumps({"strip": [{"valid": "2024-07-17T01:00:00Z"}, {"valid": "2024-07-17T02:00:00Z"}]}))
    cutoff = dt.datetime(2024, 7, 17, 1, tzinfo=dt.UTC)
    assert goes.sample_hours(day, day, False, log, cutoff) == [cutoff]
    with pytest.raises(ValueError, match="cutoff"):
        goes.sample_hours(day, day, False, log)


def test_point_bundle_reproduces_scores_and_drops_unrelated_data(tmp_path):
    hour = dt.datetime(2024, 7, 18, 12, tzinfo=dt.UTC)
    pixel = {"x": 5, "y": 3, "dqf": 0, "cloud_pct": 60., "ignored": 1}
    row = {"hour": hour.isoformat(), "key": "public-scan-key",
           "pixels": {"kitimat": pixel, "terrace": pixel}, "unused": False}
    goes.save_scan(tmp_path / "2024-07/18-12.json", row)
    bundle = tmp_path / "public.jsonl.gz"
    goes.pack(tmp_path, [hour], bundle)
    assert score.read_points(bundle) == score.read_points(tmp_path)
    import gzip
    record = json.loads(gzip.decompress(bundle.read_bytes()))
    assert set(record) == {"hour", "key", "pixels"}
    assert "ignored" not in record["pixels"]["kitimat"]


def test_sky_categories_preserve_obscuration_and_broken_ambiguity():
    from airport_cloud import sky_amount
    assert sky_amount(["M", " "]) is None
    assert sky_amount(["VV ", "M"]) is None
    assert sky_amount(["FEW", "BKN"]) == (75., False)
    assert sky_amount(["FEW", "BKN", "OVC"]) == (100., True)


def test_missing_raw_metadata_never_enters_sensitivity(tmp_path):
    hour = dt.datetime(2024, 7, 18, 12, tzinfo=dt.UTC)
    pixel = {"x": 1, "y": 2, "dqf": 0, "cloud_pct": None}
    row = {"hour": hour.isoformat(), "key": "public-scan-key", "pixels": {"kitimat": pixel, "terrace": pixel}}
    goes.save_scan(tmp_path / "2024-07/18-12.json", row)
    bundle = tmp_path / "points.gz"
    goes.pack(tmp_path, [hour], bundle)
    points, counts = score.read_points(bundle, rounded_full=True)
    assert points[hour]["kitimat"] is None
    assert counts["JJA/kitimat/missing_value"] == 1
