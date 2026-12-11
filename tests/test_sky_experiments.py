"""Scoring helpers of the sky phase 2 experiments (backend/scripts/sky_experiments.py)."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import sky_experiments as se  # noqa: E402


def test_brier_multi():
    P = np.array([[1.0, 0, 0], [0, 0.5, 0.5]])
    assert se.brier_multi(P, ["clear", "cloudy"]) == pytest.approx((0 + 0.5) / 2)


def test_confusion_and_report():
    y = ["clear", "partly", "cloudy", "cloudy"]
    pred = ["clear", "cloudy", "cloudy", "cloudy"]
    r, right = se.class_report(y, pred)
    assert right == [True, False, True, True]
    assert r["hit3"] == 0.75
    assert r["confusion"]["partly"]["cloudy"] == 1
    assert r["recall"]["partly"] == [0, 1] and r["recall"]["cloudy"] == [2, 2]


def test_reliability_bins():
    rel = se.reliability([0.05, 0.05, 0.95, 1.0], [0, 1, 1, 1])
    assert rel[0] == {"bin": "0.0-0.1", "n": 2, "mean_p": 0.05, "observed": 0.5}
    assert rel[-1]["n"] == 2 and rel[-1]["observed"] == 1.0


def test_boot_diff_is_zero_for_identical_methods():
    a = [True, False, True, True]
    assert se.boot_diff(a, a, n=50) == [0.0, 0.0]


def test_log_loss_and_proba_alignment():
    class M:
        classes_ = np.array(["cloudy", "clear"])

        def predict_proba(self, X):
            return np.array([[0.75, 0.25]] * len(X))
    P = se.proba(M(), np.zeros((2, 1)), se.CLS)
    assert P.tolist() == [[0.25, 0.0, 0.75]] * 2
    assert se.log_loss(P, ["cloudy", "clear"], se.CLS) == pytest.approx(-(np.log(0.75) + np.log(0.25)) / 2)
