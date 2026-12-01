"""The forecast fit (spec: Detection and forecast; ADR-0003): per feature window, least squares of
log10 peak shaking on the log10 features, and a spread from the training errors."""
import math
import random

import pytest

import export_c
import features
import train_forecast


def synthetic_rows(n, noise, seed=1, earthquakes=8):
    """Rows whose log10 peak is exactly 0.5 + 0.8 log10 pa_g + 0.3 log10 pd_cm, plus Gaussian noise
    of the given standard deviation, in every window."""
    rnd = random.Random(seed)
    rows = []
    for i in range(n):
        f = {"pa_g": 10 ** rnd.uniform(-4, -1), "pv_cm_s": 10 ** rnd.uniform(-3, 0),
             "pd_cm": 10 ** rnd.uniform(-4, -1), "tau_c_s": 10 ** rnd.uniform(-1, 0.5),
             "cav_cm_s": 10 ** rnd.uniform(-2, 1)}
        log_peak = 0.5 + 0.8 * math.log10(f["pa_g"]) + 0.3 * math.log10(f["pd_cm"])
        for w in features.WINDOW_S:
            rows.append({"earthquake_id": f"eq{i % earthquakes}", "recording_id": f"eq/{i}",
                         "window_s": w, **f, "peak_g": 10 ** (log_peak + rnd.gauss(0, noise))})
    return rows


def test_an_exact_relation_is_recovered_with_a_tiny_spread():
    model = train_forecast.fit(synthetic_rows(60, noise=0.0))
    export_c.check_model(model)
    for w in range(len(features.WINDOW_S)):
        assert model["coef"][w] == pytest.approx([0.5, 0.8, 0.0, 0.3, 0.0, 0.0], abs=1e-6)
        assert 0 < model["sigma_log10"][w] < 1e-6


def test_the_spread_is_the_size_of_the_scatter():
    model = train_forecast.fit(synthetic_rows(2000, noise=0.3))
    assert model["sigma_log10"] == pytest.approx([0.3] * 4, rel=0.06)


def test_rows_without_a_label_or_from_the_held_out_earthquake_do_not_count():
    rows = synthetic_rows(60, noise=0.0)
    for r in rows:
        if r["earthquake_id"] == "eq3":
            r["peak_g"] = 1.0  # far off the relation: it would bend the fit if it counted
    unlabelled = [dict(r, earthquake_id="eqX", peak_g=None) for r in rows[:40]]
    model = train_forecast.fit(rows + unlabelled, held_out="eq3")
    assert model["coef"][0] == pytest.approx([0.5, 0.8, 0.0, 0.3, 0.0, 0.0], abs=1e-6)


def test_a_feature_below_its_floor_counts_as_the_floor():
    rows = synthetic_rows(60, noise=0.0)
    for r in rows:
        r["cav_cm_s"] = 0.0  # below every floor: log10 would be -inf without it
    model = train_forecast.fit(rows)
    assert all(math.isfinite(c) for row in model["coef"] for c in row)
