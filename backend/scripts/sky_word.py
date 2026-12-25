"""Offline four-word forecast. Weather data by Open-Meteo.com (CC BY 4.0).

predict(cloud_hourly, sky_truth, coordinates) accepts pandas frames in archive
format and {place: (lat, lon)}. Supply the donor forecasts as well as truth.
"""

import numpy as np
import pandas as pd

WORDS = np.array(["sunny", "partly", "breaks", "cloudy"])
KEY = ["place", "date", "lead"]


def _daylight(place, dates, lat, lon):
    # Vector form of wxc.sky.local_day_times, including the UTC date rollover.
    t = pd.DatetimeIndex(dates).repeat(24) + pd.to_timedelta(
        np.tile(np.arange(8, 32), len(dates)), unit="h"
    )
    h = t.hour.to_numpy() + 5 / 60
    g = 2 * np.pi / 365 * (t.day_of_year.to_numpy() - 1 + (h - 12) / 24)
    c, s = np.cos, np.sin
    eq = 229.18 * (
        0.000075
        + 0.001868 * c(g)
        - 0.032077 * s(g)
        - 0.014615 * c(2 * g)
        - 0.040849 * s(2 * g)
    )
    d = (
        0.006918
        - 0.399912 * c(g)
        + 0.070257 * s(g)
        - 0.006758 * c(2 * g)
        + 0.000907 * s(2 * g)
        - 0.002697 * c(3 * g)
        + 0.00148 * s(3 * g)
    )
    a = np.radians(lat)
    z = s(a) * s(d) + c(a) * c(d) * c(np.radians(h * 15 + eq / 4 + lon - 180))
    x = pd.DataFrame({"hour_utc": t, "place": place, "date": np.repeat(dates, 24)})
    x = x.loc[z >= s(np.radians(5))].copy()
    x["need"] = x.groupby("date").hour_utc.transform("size")
    return x


def _daily(hourly, coordinates):
    if isinstance(coordinates, pd.DataFrame):
        coordinates = coordinates.set_index("place")[["lat", "lon"]].to_dict("index")
    h = hourly.dropna(subset=["cloud"]).copy()
    h["hour_utc"] = pd.to_datetime(h.hour_utc, utc=True).dt.tz_localize(None)
    days = []
    for p, times in h.groupby("place").hour_utc:
        xy = coordinates[p]
        lat, lon = (xy["lat"], xy["lon"]) if isinstance(xy, dict) else xy
        dates = (times - pd.Timedelta(hours=8)).dt.normalize().unique()
        days.append(_daylight(p, dates, lat, lon))
    x = h.merge(pd.concat(days), on=["place", "hour_utc"])
    x["solid"] = x.cloud >= 95
    g = x.groupby(KEY + ["model"]).agg(
        avg=("cloud", "mean"),
        low=("cloud", "min"),
        solid=("solid", "mean"),
        n=("cloud", "size"),
        need=("need", "first"),
    )
    return g.loc[g.n * 2 >= g.need, ["avg", "low", "solid"]].unstack("model")


def _sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -35, 35)))


def _features(g):
    m = g["avg"]
    a = m.mean(axis=1)
    idx = g.index.to_frame(index=False)
    phase = idx.date.dt.day_of_year * (2 * np.pi / 365.25)
    return np.column_stack(
        [
            (a - 65) / 25,
            (m.median(axis=1) - 65) / 30,
            g["low"].mean(axis=1) / 35,
            g["solid"].mean(axis=1) * 3,
            m.std(axis=1, ddof=0) / 20,
            np.sin(phase),
            np.cos(phase),
            idx.lead - 2,
            m.sub(a, axis=0).fillna(0) / 30,
        ]
    )


def _fit(x, y, v, shared):
    # Cumulative logits via penalized binary composite likelihood.
    p = x.shape[1]
    out = []
    for cuts in [range(3)] if shared else [[j] for j in range(3)]:
        k = len(cuts)
        b = np.zeros(p + k)
        penalty = np.r_[np.full(k, 0.1), np.full(p, 10.0)]
        target = y[:, None] <= np.array(cuts)
        for _ in range(15):
            q = _sigmoid((x @ b[k:])[:, None] + b[:k])
            w = q * (1 - q)
            r = target - q
            cross = w.T @ x
            H = np.block(
                [[np.diag(w.sum(0)), cross], [cross.T, x.T @ (x * w.sum(1)[:, None])]]
            )
            grad = np.r_[r.sum(0), x.T @ r.sum(1)] - penalty * b
            step = np.linalg.solve(H + np.diag(penalty), grad)
            b += step
            if np.max(abs(step)) < 1e-7:
                break
        out.append(_sigmoid((v @ b[k:])[:, None] + b[:k]))
    f = np.sort(np.column_stack(out), axis=1)
    return np.diff(f, axis=1, prepend=0.0, append=1.0)


def _rolling(g, truth, shared=False):
    d = g.index.to_frame(index=False)
    if truth is None or truth.empty:
        truth = pd.DataFrame(columns=["place", "date", "word"])
    t = truth.copy()
    t["date"] = pd.to_datetime(t.date)
    y = pd.Categorical(
        d.merge(t, how="left", on=["place", "date"], validate="m:1").word,
        categories=WORDS,
        ordered=True,
    ).codes
    x = _features(g)
    # Place effects with stronger shrinkage than weather predictors.
    x = np.column_stack([x, pd.get_dummies(d.place, dtype=float) * 0.5])
    month = (d.date - pd.to_timedelta(d.lead, unit="D")).dt.to_period("M").dt.start_time
    m = g["avg"]
    med = m.median(axis=1)
    cold = np.select(
        [med < 30, med <= 70, (m.le(70).sum(axis=1) >= 2) & (m.count(axis=1) >= 5)],
        [0, 1, 2],
        3,
    )
    prob = np.eye(4)[cold]
    ok = m.count(axis=1).to_numpy() >= 5
    # Freeze for an issue month. Even the earliest issue in the batch
    # can see every training target, at every lead and every donor.
    for origin in sorted(month.unique()):
        train = (d.date < origin).to_numpy() & (y >= 0) & ok
        test = (month == origin).to_numpy() & ok
        if train.sum() >= 300 and test.any():
            prob[test] = _fit(x[train], y[train], x[test], shared)
    return prob


def predict(cloud_hourly, sky_truth, coordinates):
    """Return place, date (Timestamp), lead and word (archive codes).

    Dates with no usable daylight model are omitted. No precipitation
    filtering here: the caller decides whether to show the sky word.
    """
    if cloud_hourly.cloud.dropna().empty:
        return pd.DataFrame(columns=KEY + ["word"])
    g = _daily(cloud_hourly, coordinates)
    if g.empty:
        return pd.DataFrame(columns=KEY + ["word"])
    d = g.index.to_frame(index=False)
    # Lower posterior median minimizes expected absolute word distance.
    prob = _rolling(g, sky_truth)
    d["word"] = WORDS[(prob[:, :3].cumsum(1) < 0.5).sum(1)]
    return d


def _tests():
    """Run with python backend/scripts/sky_word.py. No files or network."""
    import unittest
    from unittest.mock import patch

    class SkyTest(unittest.TestCase):
        def test_boundaries(self):
            days = pd.date_range("2025-06-01", periods=5)
            h = pd.MultiIndex.from_product(
                [days, range(6, 30), range(5)], names=["date", "hour", "model"]
            ).to_frame(index=False)
            h["cloud"] = np.repeat([29, 30, 70, 90, 100], 120)
            h.loc[(h.date == days[3]) & (h.model < 2), "cloud"] = 60
            h["hour_utc"] = h.date + pd.to_timedelta(h.hour, unit="h")
            h["place"], h["lead"] = "new", 1
            h = h[["place", "lead", "model", "cloud", "hour_utc"]]
            out = predict(h, None, {"new": (54, -128)})
            self.assertEqual(
                list(out.word), ["sunny", "partly", "partly", "breaks", "cloudy"]
            )
            self.assertTrue(predict(h.iloc[:0], None, {}).empty)

        def test_issue_cutoff(self):
            issue = pd.Timestamp("2025-06-01")
            days = pd.date_range(issue - pd.Timedelta(days=110), periods=120)
            idx = pd.MultiIndex.from_product(
                [["donor", "other", "new"], days, [1, 2, 3]], names=KEY
            )
            g = pd.DataFrame(
                50.0,
                index=idx,
                columns=pd.MultiIndex.from_product([["avg", "low", "solid"], range(5)]),
            )
            g["solid"] = 0.3
            t = idx.to_frame(index=False)[["place", "date"]].drop_duplicates()
            t = t[t.place != "new"].copy()
            t["word"] = WORDS[t.date.dt.day_of_year % 4]
            d = idx.to_frame(index=False)
            take = (d.date - pd.to_timedelta(d.lead, unit="D") == issue) & (
                d.place == "new"
            )
            self.assertEqual(take.sum(), 3)
            with patch.dict(globals(), {"_fit": unittest.mock.Mock(wraps=_fit)}):
                original = _rolling(g, t)[take]
                # Last batch is June. Two donors, 110 prior days, three leads.
                self.assertEqual(len(_fit.call_args.args[1]), 2 * 110 * 3)
                altered = t.copy()
                altered.loc[t.date >= issue, "word"] = "sunny"
                np.testing.assert_array_equal(original, _rolling(g, altered)[take])
                before = t[t.date < issue]
                np.testing.assert_array_equal(original, _rolling(g, before)[take])
                _rolling(g, before[before.date < issue - pd.Timedelta(days=1)])
                self.assertEqual(len(_fit.call_args.args[1]), 2 * 109 * 3)
                sun = _rolling(g, before.assign(word="sunny"))[take]
                self.assertTrue((sun[:, 0] > 0.9).all())

    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(SkyTest)
    )
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    _tests()
