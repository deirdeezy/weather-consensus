"""NOAA HGEFS (ensemble mean) is recorded like the other ensembles, with no weight.

Pre-registered rule (docs/ALGORITHM.md, "Adding NOAA AI-GFS and NOAA HGEFS"):
HGEFS keeps being recorded and scored live; the locked ensemble rule gives it
no weight until 60+ days of our own record and a backtest show it helps.
Open-Meteo serves the HGEFS mean on the live forecast API, not the Ensemble
API (model list https://github.com/open-meteo/open-meteo-website/blob/main/src/routes/en/docs/options.ts),
and its update metadata on the api host (fetchMeta('ncep_hgefs025_ensemble_mean',
'forecast') in https://github.com/open-meteo/open-meteo-website/blob/main/src/routes/en/docs/model-updates/+page.svelte).
No network: a fake Open-Meteo answers.
"""
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import openmeteo as om  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc import score as sc  # noqa: E402

HG = "ncep_hgefs025_ensemble_mean"
CFG = json.loads((ROOT / "config" / "sources.json").read_text())
KITIMAT = {"id": "kitimat", "lat": 54.0536, "lon": -128.6336, "elevation_m": 98}
NOW = 1_800_000_000


class FakeAPI:
    """Metadata for any path on either host, and a valid answer to every pull."""

    def __init__(self):
        self.urls = []

    def __call__(self, url, tries=8, log=print):
        self.urls.append(url)
        if "/static/meta.json" in url:
            return {"last_run_initialisation_time": NOW - 6 * 3600, "last_run_availability_time": NOW - 3600}
        hourly = {"time": [f"2026-12-03T{h:02d}:00" for h in range(24)], "temperature_2m": [1.0] * 24,
                  "precipitation": [0.0] * 24}
        return {"hourly": hourly}


def test_config_records_hgefs_as_an_ensemble_with_no_weight():
    e = CFG["ensembles"][HG]
    assert e["label"] == "NOAA HGEFS" and e["meta_path"] == HG and e["api"] == "forecast"
    assert HG not in CFG["deterministic_pool"]
    # AI-GFS is not added anywhere (the lead ships after the owner sees the numbers).
    assert "ncep_aigfs025" not in CFG["deterministic_pool"] and "ncep_aigfs025" not in CFG["ensembles"]


def test_hgefs_is_an_ensemble_source_read_from_the_forecast_api():
    src = {s.id: s for s in rf.sources_from_config(CFG)}
    hg = src[HG]
    assert hg.ensemble and hg.api_model == HG and hg.meta_paths == (HG,)
    assert not hg.ensemble_api
    assert all(src[m].ensemble_api for m in ("ecmwf_ifs025_ensemble", "ncep_gefs05", "gem_global_ensemble"))


def test_refresh_reads_hgefs_metadata_on_the_api_host_and_pulls_it_from_the_forecast_api(tmp_path):
    api = FakeAPI()
    r = rf.refresh(KITIMAT, CFG, tmp_path, now=NOW, get=api, echo=lambda *a: None)
    assert HG in r["pulled"] and not r["failed"]
    assert "https://api.open-meteo.com/data/ncep_hgefs025_ensemble_mean/static/meta.json" in api.urls
    assert not any("ensemble-api.open-meteo.com/data/ncep_hgefs025" in u for u in api.urls)
    # the three existing ensembles keep the Ensemble API
    assert "https://ensemble-api.open-meteo.com/data/ncep_gefs05/static/meta.json" in api.urls
    pulls = [u for u in api.urls if "/static/" not in u and f"models={HG}" in u]
    assert len(pulls) == 1  # no shadow extra-variable call for an ensemble
    u = urlparse(pulls[0])
    q = parse_qs(u.query)
    assert f"{u.scheme}://{u.hostname}{u.path}" == om.FORECAST
    assert q["hourly"] == ["temperature_2m,precipitation"] and q["forecast_days"] == ["16"]
    saved = json.loads(next((tmp_path / "kitimat").glob(f"*/*_{HG}.json")).read_text())
    assert saved["kind"] == "ensemble" and saved["source"] == HG and saved["credit"] == om.CREDIT


def test_plain_places_do_not_pull_hgefs(tmp_path):
    api = FakeAPI()
    plain = {**KITIMAT, "id": "terrace", "status": "catalogue"}
    r = rf.refresh(plain, CFG, tmp_path, now=NOW, get=api, echo=lambda *a: None)
    assert HG not in r["pulled"] and not any(HG in u for u in api.urls)


def test_nightly_scores_stored_hgefs_pulls_as_an_ensemble(tmp_path):
    day = tmp_path / "kitimat" / "2026-12-03"
    day.mkdir(parents=True)
    times = [f"2026-12-{d:02d}T{h:02d}:00" for d in (4, 5, 6) for h in range(24)]
    rec = {"source": HG, "api_model": HG, "kind": "ensemble", "place": "kitimat",
           "fetched_at": "2026-12-03T12:00:00Z", "runs": {HG: "2026-12-03T06:00:00Z"},
           "url": "x", "credit": om.CREDIT,
           "response": {"hourly": {"time": times, "temperature_2m": [3.0] * len(times),
                                   "precipitation": [0.5] * len(times)}}}
    (day / f"120000Z_{HG}.json").write_text(json.dumps(rec))
    obs = pd.DataFrame({"tmax": [2.0], "tmin": [1.0], "pcp": [10.0]},
                       index=pd.Index([pd.Timestamp("2026-12-05").date()]))
    live = sc.live_scores(tmp_path, "kitimat", obs)
    rows = live[(live.source == HG)]
    assert set(rows.kind) == {"ensemble"} and set(rows["var"]) == {"tmax", "tmin", "pcp"}
    assert set(rows.lead) == {2}
    assert rows.set_index("var").loc["tmax", "error"] == 1.0
    # weights come from the deterministic record only: HGEFS gets none
    summary = sc.live_summary(tmp_path, "kitimat", live, pd.Timestamp("2026-12-06").date())
    assert all(HG not in L["sources"] for L in summary["leads"].values())
