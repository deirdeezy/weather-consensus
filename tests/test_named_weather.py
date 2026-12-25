"""Weather Environment Canada's forecast names, as the app's extra words (wxc.citypage.words_block)."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from wxc import citypage as cp  # noqa: E402

NOW = int(dt.datetime(2026, 12, 25, 13, tzinfo=dt.timezone.utc).timestamp())
SAVED = {"site": "s0000757", "name": "Terrace", "issued_at": "2026-12-25T12:00:00Z", "fetched_at": "2026-12-25T12:20:00Z", "utc_offset_h": -8,
         "periods": [{"name": "Today", "label": "Friday", "text": "Rain. Risk of a thunderstorm late this afternoon. High plus 3."},
                     {"name": "Tonight", "label": "Friday night", "text": "60 percent chance of rain showers or freezing rain this evening and overnight."}]}


@pytest.mark.parametrize("text, night, want", [  # sentences as logged from the real forecasts, except the last three
    ("Risk of a thunderstorm late this evening and overnight.", True, [("thunderstorm", True, True, 18, 30)]),
    ("Risk of hail late this morning and this afternoon.", False, [("hail", True, True, 6, 18)]),
    ("Freezing rain ending early this morning then mainly cloudy.", False, [("freezing rain", True, False, 6, 7)]),
    ("Risk of freezing rain overnight.", True, [("freezing rain", True, True, 24, 30)]),
    ("Snow at times mixed with freezing rain changing to rain mixed with snow near midnight.", True, [("freezing rain", True, False, 18, 24)]),
    ("Periods of drizzle or rain changing to rain late in the afternoon.", False, [("drizzle", False, False, 6, 17)]),
    ("Periods of light snow beginning this morning then changing to 40 percent chance of flurries this afternoon.", False,
     [("flurries", False, True, 15, 18)]),
    ("Periods of rain ending near midnight then partly cloudy with 40 percent chance of showers.", True, [("showers", False, True, 24, 30)]),
    ("60 percent chance of showers late in the morning and in the afternoon.", False, [("showers", False, True, 6, 18)]),
    ("Rain showers becoming mixed with snow late in the afternoon.", False, [("showers", False, False, 6, 18)]),
    ("Showers.", False, [("showers", False, False, 6, 18)]),
    ("Rain.", False, []), ("A mix of sun and cloud.", False, []),
    ("Freezing drizzle.", False, [("freezing drizzle", True, False, 6, 18)]),
    ("Snow showers.", False, [("flurries", False, False, 6, 18)]),
    ("Local smoke. Hazy.", False, [("smoke", True, False, 6, 18), ("haze", True, False, 6, 18)]),
])
def test_what_a_sentence_names_and_when(text, night, want):
    assert cp.named_spans(text, night) == want


def test_block_keeps_the_sentence_as_issued_with_its_parts_of_the_day():
    b = cp.words_block(SAVED, NOW)
    assert [(m["kind"], m["safety"], m["risk"], m["period"], [p["part"] for p in m["parts"]]) for m in b["mentions"]] == [
        ("thunderstorm", True, True, "day", ["afternoon"]),
        ("freezing rain", True, True, "night", ["evening", "night"]), ("showers", False, True, "night", ["evening", "night"])]
    assert b["mentions"][1]["text"] == SAVED["periods"][1]["text"] and b["mentions"][1]["parts"][1]["date"] == "2026-12-26"
    assert b["verified"] is False


def test_old_missing_or_broken_forecasts_give_no_block(tmp_path):
    assert cp.words_block(SAVED, NOW + 25 * 3600) is None and cp.words_block(None, NOW) is None
    place = {"id": "terrace", "eccc_city_forecast": {"site": "s0000757"}}
    assert cp.load_words(tmp_path, place, NOW) is None and cp.load_words(tmp_path, {"id": "yuma"}, NOW) is None
    f = tmp_path / "terrace" / cp.SAVED
    f.parent.mkdir()
    f.write_text("{")
    assert cp.load_words(tmp_path, place, NOW) is None
    f.write_text(json.dumps(SAVED))
    assert len(cp.load_words(tmp_path, place, NOW)["mentions"]) == 3


def test_time_already_past_is_left_out_and_nothing_named_is_an_empty_list():
    late = int(dt.datetime(2026, 12, 26, 3, tzinfo=dt.timezone.utc).timestamp())  # 7 PM: the afternoon is over
    assert {m["kind"] for m in cp.words_block(SAVED, late)["mentions"]} == {"freezing rain", "showers"}
    calm = copy.deepcopy(SAVED)
    calm["periods"] = [{"name": "Today", "label": "Friday", "text": "Sunny. High plus 3."}]
    assert cp.words_block(calm, NOW)["mentions"] == []


def test_fog_block_is_unchanged_by_the_new_words():
    assert cp.fog_block(SAVED, NOW)["mentions"] == []
