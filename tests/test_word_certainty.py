"""Weather-word Certainty test (docs/ALGORITHM.md, pre-registered 11 Dec 2026):
the scoring and estimate functions in backend/scripts/word_certainty.py."""
import datetime as dt
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import word_certainty as wc  # noqa: E402


@pytest.mark.parametrize("word,truth,wet,expected", [
    ("sunny", "sunny", False, True),
    ("sunny", "partly", False, False),
    ("sunny", "sunny", True, False),        # a dry word on a wet day is wrong
    ("sunny", "sunny", None, True),         # no station: sky only
    ("partly", "partly", False, True),
    ("partly", "breaks", False, False),
    ("breaks", "breaks", False, True),
    ("breaks", "cloudy", False, False),
    ("cloudy", "cloudy", False, True),
    ("cloudy", "breaks", False, False),
    ("cloudy", "cloudy", True, False),
    ("wet", "cloudy", True, True),
    ("wet", "sunny", True, True),           # wet is judged on the gauge only
    ("wet", "cloudy", False, False),
    ("wet", "cloudy", None, None),          # no station: not scored yet
    ("wet", None, True, True),
    ("sunny", None, False, None),           # no sky truth: not scored
])
def test_word_came_true(word, truth, wet, expected):
    assert wc.word_came_true(word, truth, wet) is expected


def test_word_came_true_rejects_unknown_word():
    with pytest.raises(ValueError):
        wc.word_came_true("fog", "cloudy", False)


def test_forecast_word_follows_the_app_rules():
    dry = [0.0] * 9
    assert wc.forecast_word([10] * 9, dry, False) == "sunny"
    assert wc.forecast_word([50] * 9, dry, False) == "partly"
    assert wc.forecast_word([90] * 9, dry, False) == "cloudy"
    assert wc.forecast_word([90] * 9, dry, True) == "breaks"
    assert wc.forecast_word([90] * 9, [1.0] * 5 + [0.0] * 4, False) == "wet"   # 5 of 9 at 1 mm
    assert wc.forecast_word([90] * 9, [1.0] * 4 + [0.9] * 5, False) == "cloudy"  # 4 of 9
    assert wc.forecast_word([90] * 4, dry, False) is None                     # fewer than 5 models


def test_agreement_and_bins():
    own = [(10, 0), (20, 0), (50, 0), (90, 2.0)]
    assert wc.agreement("sunny", own) == 0.5
    assert wc.agreement("wet", own) == 0.25
    assert wc.agreement("breaks", [(80, 0), (90, 0)]) == 1.0
    assert wc.agreement("sunny", []) is None
    assert [wc.agree_bin(x) for x in (0.49, 0.5, 0.79, 0.8)] == ["lt50", "50to79", "50to79", "80plus"]
    assert [wc.season(dt.date(2026, m, 1)) for m in (12, 3, 6, 9)] == ["DJF", "MAM", "JJA", "SON"]


def test_cells_shrink_toward_the_parent():
    rows = [{"place": "a", "lead": 1, "word": "sunny", "agree": "80plus", "season": "JJA", "w1": 1.0}] * 20 + \
           [{"place": "a", "lead": 1, "word": "wet", "agree": "80plus", "season": "JJA", "w1": 0.0}] * 20
    cells = wc.fit_cells(pd.DataFrame(rows), "w1")
    assert cells[(("lead",), (1,))] == 0.5
    # 20 hits in 20 days, shrunk with 20 pseudo-days toward 0.5: 30 / 40
    assert cells[(("place", "lead", "word"), ("a", 1, "sunny"))] == pytest.approx(0.75)
    p = wc.predict(cells, {"place": "a", "lead": 1, "word": "sunny", "agree": "80plus", "season": "JJA"})
    assert 0.75 < p < 1.0
    # an unseen cell falls back to the last known parent
    q = wc.predict(cells, {"place": "a", "lead": 1, "word": "partly", "agree": "lt50", "season": "DJF"})
    assert q == pytest.approx(0.5)


def test_brier_reliability_and_tiers():
    assert wc.brier([1.0, 0.0], [1, 0]) == 0.0
    assert wc.brier([0.5, 0.5], [1, 0]) == 0.25
    R = wc.reliability([0.25] * 100 + [0.85] * 10, [1] * 25 + [0] * 75 + [1] * 10)
    r2 = R[R.bin == 2].iloc[0]
    assert r2.days == 100 and r2.judged and r2.ok
    r8 = R[R.bin == 8].iloc[0]
    assert not r8.judged and r8.ok   # 10 days: reported, not judged
    assert [wc.tier(x) for x in (0.75, 0.74, 0.5, 0.49)] == ["High", "Medium", "Medium", "Low"]


def test_climatology_by_place_lead_month():
    rows = [{"place": "a", "lead": 1, "month": 1, "w1": 1.0}] * 20 + [{"place": "a", "lead": 1, "month": 2, "w1": 0.0}] * 5
    clim = wc.climatology(pd.DataFrame(rows), "w1")
    assert wc.clim_predict(clim, {"place": "a", "lead": 1, "month": 1}) == 1.0
    assert wc.clim_predict(clim, {"place": "a", "lead": 1, "month": 2}) == pytest.approx(0.8)  # under 20 days
