"""To-do #75: places without station scores get the hourly beta blocks too.

Lakelse Lake and MK Bay (plain catalogue places) and Terrace (a town blend, scored
on days only) published daily values only, so the app had no right now, Next 24
hours, hour by hour or day icons there. They now get the same blocks as Kitimat,
built as a plain average of the models (equal weights, no habit fix, nothing
nudged to a station), marked with their own method and unverified like every
beta block."""
import datetime as dt

import test_publish as tp
from wxc import hourly as hr
from wxc import nowcast
from wxc import publish as pb

PLAIN_PLACE = {**tp.PLACE, "status": "catalogue", "truth": None}


def quiet(*a, **k):
    pass


def plain_doc(tmp_path):
    store = tp.make_store(tmp_path)
    (store / tp.PLACE["id"] / "scores.json").unlink()
    doc = pb.publish(PLAIN_PLACE, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    return store, doc


def test_plain_place_publishes_the_hourly_blocks(tmp_path):
    _, doc = plain_doc(tmp_path)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert len(doc["hourly"]["time"]) == 48 and len(doc["blocks"]["time"]) == 16
    assert doc["hourly"]["method"] == doc["blocks"]["method"] == hr.PLAIN_METHOD
    assert doc["hourly"]["verified"] is False and doc["today"]["verified"] is False
    assert set(doc["verification"]["unverified"]) >= {"days.condition", "hourly", "blocks", "today"}
    assert all(x is not None for x in doc["hourly"]["temp"])
    assert doc["today"]["high"] is not None and doc["today"]["low"] is not None
    assert all("condition" in d for d in doc["days"])


def test_plain_hour_is_the_plain_average_of_the_sources(tmp_path):
    store, doc = plain_doc(tmp_path)
    sources = nowcast.load_sources(store, tp.PLACE["id"], tp.POOL, tp.NOW)
    for i in (0, 5, 30):
        t = dt.datetime.fromisoformat(doc["hourly"]["time"][i].replace("Z", "+00:00")).replace(tzinfo=None)
        key = hr.hour_key(t)
        temps = [s["temp"][key] for s in sources.values() if key in s["temp"]]
        rain = [s["precip"][key] for s in sources.values() if key in s["precip"]]
        assert doc["hourly"]["temp"][i] == round(sum(temps) / len(temps), 1)
        assert doc["hourly"]["precip_mm"][i] == round(max(sum(rain) / len(rain), 0.0), 1)


def test_scored_place_keeps_its_weighted_method(tmp_path):
    store = tp.make_store(tmp_path)
    doc = pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    assert doc["hourly"]["method"] == hr.METHOD != hr.PLAIN_METHOD


def test_plain_weights_are_equal_whatever_the_sources():
    w = hr.temp_weights(hr.PLAIN, 1, ["a", "b"])
    assert list(w.round(6)) == [0.5, 0.5]
    w = hr.precip_weights(hr.PLAIN, 3, ["a", "b", "c", "d"])
    assert list(w.round(6)) == [0.25] * 4


def test_plain_today_spans_the_whole_climate_day(tmp_path):
    """No station, so no "so far": today's high and low come from the forecast for all 24 hours
    of the climate day, the hours already past included."""
    store, doc = plain_doc(tmp_path)
    sources = nowcast.load_sources(store, tp.PLACE["id"], tp.POOL, tp.NOW)
    start = dt.datetime.fromisoformat(doc["today"]["hours"]["from"].replace("Z", "+00:00")).replace(tzinfo=None)
    hours = [start + dt.timedelta(hours=k) for k in range(24)]
    means = []
    for t in hours:
        temps = [s["temp"][hr.hour_key(t)] for s in sources.values() if hr.hour_key(t) in s["temp"]]
        if temps:
            means.append(sum(temps) / len(temps))
    now_hour = dt.datetime.fromtimestamp(tp.NOW, dt.timezone.utc).replace(tzinfo=None)
    assert start < now_hour  # the fixture's day has past hours
    assert doc["today"]["high"] == round(max(means), 1) and doc["today"]["low"] == round(min(means), 1)
    assert doc["today"]["high_from"] == doc["today"]["low_from"] == "forecast"


def test_earlier_hours_come_from_the_day_befores_pull(tmp_path):
    """A pull starts at 00 UTC of its fetch day: the hours before come from the day before's pull,
    and hours the newest pull has are never replaced."""
    import json
    store = tp.make_store(tmp_path)
    pid, m = tp.PLACE["id"], tp.POOL[0]
    now_day = dt.datetime.fromtimestamp(tp.NOW, dt.timezone.utc)
    prev = (now_day - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    (store / pid / prev).mkdir(parents=True, exist_ok=True)
    times = [f"{prev}T{h:02d}:00" for h in range(24)] + [now_day.strftime("%Y-%m-%dT00:00")]
    rec = {"fetched_at": f"{prev}T12:00:00Z",
           "response": {"hourly": {"time": times, "temperature_2m": [99.0] * len(times)}}}
    (store / pid / prev / f"120000Z_{m}.json").write_text(json.dumps(rec))
    sources = nowcast.load_sources(store, pid, tp.POOL, tp.NOW)
    before = dict(sources[m]["temp"])
    nowcast.fill_earlier_hours(store, pid, sources, tp.NOW)
    assert sources[m]["temp"][f"{prev}T07:00"] == 99.0
    assert all(sources[m]["temp"][k] == v for k, v in before.items())
