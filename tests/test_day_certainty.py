"""Pure functions of backend/scripts/day_certainty.py."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import day_certainty as dc  # noqa: E402


@pytest.mark.parametrize("word, sky, wet, right", [
    ("wet", None, True, True), ("wet", "sunny", False, False), ("wet", "cloudy", None, None),
    ("sunny", "partly", False, True), ("sunny", "breaks", False, False), ("cloudy", "breaks", False, True),
    ("cloudy", "cloudy", True, False), ("partly", None, False, None), ("partly", None, True, False)])
def test_general_weather(word, sky, wet, right):
    assert dc.general_right(word, sky, wet) is right


def test_corrections_recover_the_true_chances():
    rng = np.random.default_rng(1)
    q = rng.uniform(0.2, 0.95, 40000)
    p = 1 / (1 + np.exp(-(0.6 * dc.logit(q) + 0.3)))
    y = (rng.random(len(q)) < p).astype(float)
    a, b = dc.stretch(q, y)
    assert a == pytest.approx(0.6, abs=0.05) and b == pytest.approx(0.3, abs=0.05)
    moved = 1 / (1 + np.exp(-(dc.logit(q) + dc.shift(q, y))))
    assert moved.mean() == pytest.approx(y.mean(), abs=1e-3)
