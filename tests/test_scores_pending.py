"""A scored place whose first nightly scoring has not run yet (4 Dec 2026).

Terrace became a scored place (to-do #71) and the hourly job ran before any
scores.json existed: publish.py stopped with "no scores.json", the whole run
failed and no place was deployed for about 3 hours. Now such a place is
published exactly as a plain place (model average, no Certainty), with a
refusal line and a GitHub Actions warning, and the run goes on. No saved
pulls is still an error that fails the run. No network."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import places  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import score as sc  # noqa: E402
import publish as publish_script  # noqa: E402
import test_publish as tp  # noqa: E402

# Terrace's shape (config/places.json) under the fixture's id, so the fixture store fits.
TOWN = {**tp.PLACE, "status": "catalogue",
        "truth": {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A (airport)"},
        "town_blend": {"airport": {"lat": 54.4686, "lon": -128.5783, "elevation_m": 217},
                       "town_station": {"network": "BC-ENV-AQ", "id": "E300350",
                                        "name": "Terrace Skeena Middle School"}},
        "eccc_city_forecast": {"site": "s0000757", "province": "BC", "name": "Terrace"}}
PLAIN = {k: v for k, v in TOWN.items() if k != "town_blend"} | {"truth": None}
MORNING = int(dt.datetime(2026, 11, 25, 13, 10, tzinfo=dt.timezone.utc).timestamp())  # a ledger slot opens


def quiet(*a, **k):
    pass


def refusals(store: Path) -> list[dict]:
    p = store / "refusals.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def store_without_scores(tmp_path):
    store = tp.make_store(tmp_path)
    (store / tp.PLACE["id"] / "scores.json").unlink()
    return store


# --- wxc.publish.publish ----------------------------------------------------------

@pytest.mark.parametrize("place", [TOWN, tp.PLACE], ids=["town_blend", "station_place"])
def test_scored_place_without_scores_publishes_a_plain_file(tmp_path, place):
    store = store_without_scores(tmp_path)
    doc = pb.publish(place, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert doc["weights_as_of"] is None and doc["scores_computed_at"] is None
    assert doc["place"]["truth_station"] is None and doc["place"]["consensus_only"] is True
    assert doc["place"]["verification_note"] == places.UNVERIFIED
    for d in doc["days"]:
        assert d["certainty"] is None and d["tier"] is None and "scored" not in d and "normal" not in d
        ws = [w["weight"] for w in d["weights"]]
        assert len(set(ws)) == 1 and all(w["id"] != "normal" for w in d["weights"])  # equal: a plain average
    assert "track_record" not in doc and "normals" not in doc
    assert doc["hourly"]["method"] == "plain_average_beta_v1"  # to-do #75: plain hourly too
    on_disk = json.loads((tmp_path / "out" / f"{place['id']}.json").read_text())
    assert on_disk == json.loads(json.dumps(doc))
    r = refusals(store)[-1]
    assert (r["place"], r["source"], r["kind"]) == (place["id"], "publish", "publish")
    assert r["detail"] == "no scores.json yet: published as a plain average until scoring runs"


def test_fallback_is_exactly_the_plain_place_file(tmp_path):
    """Byte for byte what the same place would get as a plain catalogue place."""
    a = pb.publish(TOWN, tp.CFG, store_without_scores(tmp_path / "a"), tmp_path / "a" / "out",
                   now=tp.NOW, echo=quiet)
    b = pb.publish(PLAIN, tp.CFG, store_without_scores(tmp_path / "b"), tmp_path / "b" / "out",
                   now=tp.NOW, echo=quiet)
    assert a == b
    assert ((tmp_path / "a" / "out" / f"{TOWN['id']}.json").read_bytes()
            == (tmp_path / "b" / "out" / f"{TOWN['id']}.json").read_bytes())


def test_fallback_keeps_the_live_record_clean(tmp_path):
    """A plain average is not the scored method: no issue ledger line and no
    consensus log line for it, so the place's live record (score.py) only ever
    scores what the scored method published."""
    store = store_without_scores(tmp_path)
    held: list = []
    pb.publish(TOWN, tp.CFG, store, tmp_path / "out", now=MORNING, echo=quiet, ledger_out=held)
    assert held == []
    pb.publish(TOWN, tp.CFG, store, tmp_path / "out", now=MORNING, echo=quiet)  # direct write path too
    assert not (store / TOWN["id"] / sc.LEDGER).exists()
    assert not (store / TOWN["id"] / pb.CONSENSUS_LOG).exists()


def test_scored_place_with_scores_is_unchanged(tmp_path):
    store = tp.make_store(tmp_path)
    held: list = []
    doc = pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "out", now=MORNING, echo=quiet, ledger_out=held)
    assert doc["weights_as_of"] == "2026-11-25"
    assert doc["place"]["truth_station"]["name"] == "Test Station" and doc["place"]["consensus_only"] is False
    assert "verification_note" not in doc["place"]
    assert doc["days"][0]["certainty"] is not None
    assert len(held) == 1 and held[0][2]["weights_as_of"] == "2026-11-25"
    assert (store / tp.PLACE["id"] / pb.CONSENSUS_LOG).exists()
    assert refusals(store) == []


def test_pending_only_for_a_scored_place_without_scores(tmp_path):
    assert not pb.scores_pending(tp.PLACE, tp.make_store(tmp_path / "a"))
    store = store_without_scores(tmp_path / "b")
    assert pb.scores_pending(TOWN, store) and pb.scores_pending(tp.PLACE, store)
    assert not pb.scores_pending(PLAIN, store)


@pytest.mark.parametrize("place", [TOWN, PLAIN, tp.PLACE], ids=["town_blend", "plain", "station_place"])
def test_no_saved_pulls_still_fails(tmp_path, place):
    store = store_without_scores(tmp_path)
    (store / tp.PLACE["id"] / "state.json").unlink()
    with pytest.raises(RuntimeError, match="no saved pulls"):
        pb.publish(place, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    assert not (tmp_path / "out" / f"{place['id']}.json").exists()


# --- backend/scripts/publish.py ---------------------------------------------------

OTHER = {**tp.PLACE, "id": "otherplace", "name": "Other Place"}


def run_script(tmp_path, monkeypatch, town_pulls=True):
    """Two places: a scored station place with scores.json (OTHER) and a town
    blend whose first scoring has not run (TOWN, no scores.json)."""
    store = tp.make_store(tmp_path)
    for f in (store / tp.PLACE["id"]).rglob("*"):
        if f.is_file():
            dest = store / OTHER["id"] / f.relative_to(store / tp.PLACE["id"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(f.read_bytes().replace(tp.PLACE["id"].encode(), OTHER["id"].encode()))
    (store / TOWN["id"] / "scores.json").unlink()
    if not town_pulls:
        (store / TOWN["id"] / "state.json").unlink()
    real = pb.publish

    def publish(place, cfg, store_, out, **kw):
        return real(place, tp.CFG, store_, out, now=MORNING, echo=quiet, **kw)
    monkeypatch.setattr(publish_script, "publish", publish)
    monkeypatch.setattr(publish_script, "STORE", store)
    monkeypatch.setattr(publish_script, "OUT", tmp_path / "public")
    monkeypatch.setattr(publish_script.catalogue_places, "selected", lambda pid=None: [OTHER, TOWN])
    monkeypatch.setattr(sys, "argv", ["publish.py"])
    return publish_script.main(), store


def test_script_publishes_every_place_and_warns(tmp_path, monkeypatch, capsys):
    rc, store = run_script(tmp_path, monkeypatch)
    out = capsys.readouterr().out
    assert rc == 0
    for pid in (OTHER["id"], TOWN["id"]):
        assert (tmp_path / "public" / f"{pid}.json").exists()
    warnings = [x for x in out.splitlines() if x.startswith("::warning::")]
    assert len(warnings) == 1 and TOWN["name"] in warnings[0] and "plain average" in warnings[0]
    assert "Certainty None" not in out and places.UNVERIFIED in out
    # the scored place's ledger line is recorded, not held; the fallback place has none
    assert len((store / OTHER["id"] / sc.LEDGER).read_text().splitlines()) == 1
    assert not (store / TOWN["id"] / sc.LEDGER).exists()
    assert not any(r["kind"] == "ledger_held" for r in refusals(store))
    doc = json.loads((tmp_path / "public" / f"{TOWN['id']}.json").read_text())
    assert doc["weights_as_of"] is None and all(d["certainty"] is None for d in doc["days"])


def test_script_still_fails_without_pulls(tmp_path, monkeypatch, capsys):
    rc, store = run_script(tmp_path, monkeypatch, town_pulls=False)
    assert rc == 1
    assert "not published: no saved pulls" in capsys.readouterr().out
    assert not (store / OTHER["id"] / sc.LEDGER).exists()  # held, as before
    assert any(r["kind"] == "ledger_held" for r in refusals(store))
