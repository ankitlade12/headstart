"""Python and C parity for measured shaking, the window features and the forecast (the agreed TDD
seam): build/host/replay_scan runs detectd's C detector over every committed replay file, and
model/features.py recomputes the same quantities from the same samples, with the trigger samples
the C trigger chose. The forecast runs twice: with the compiled header, which is what detectd
uses, and with a random model, whose forecasts vary more widely."""
import collections
import glob
import math
import os

import pytest

import event_log
import export_c
import features
import replay_file

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
REPLAY_FILES = sorted(glob.glob(os.path.join(ROOT, "data", "replay", "*", "*.hsr")))
RELATIVE = 1e-4


def close(c_value, py_value):
    return math.isclose(c_value, py_value, rel_tol=RELATIVE, abs_tol=1e-9)


def expected_window_samples(lines_by_kind, n, rate_hz):
    """Where each feature window of each confirmed trigger ends, among the n samples."""
    trigger_samples = [e["sample"] for e in lines_by_kind["TRIGGER"]]
    ends = []
    for confirmed in lines_by_kind["CONFIRMED"]:
        start = max(s for s in trigger_samples if s <= confirmed["sample"])
        ends += [start + features.window_samples(w, rate_hz) for w in range(len(features.WINDOW_S))
                 if start + features.window_samples(w, rate_hz) < n]
    return ends


@pytest.mark.parametrize("which", ["compiled", "random"])
@pytest.mark.parametrize("path", REPLAY_FILES, ids=lambda p: os.path.relpath(p, ROOT))
def test_measured_shaking_features_and_forecasts_match(path, which, random_model_file):
    if which == "compiled":  # the committed header is what export_c writes for this file
        model, model_path = export_c.read_model(export_c.MODEL_JSON), None
    else:
        model, model_path = random_model_file
    lines = event_log.replay(path, model_path)
    rec = replay_file.read(path)
    vertical = [float(x) for x in rec.samples[:, 0]]
    lines_by_kind = collections.defaultdict(list)
    for e in lines:
        lines_by_kind[e["kind"]].append(e)
    hold = features.hold_mask(len(vertical), lines)
    measured = features.measured_shaking(rec.samples[:, 1], rec.samples[:, 2], hold,
                                         rec.nominal_rate_hz)
    peak = lines_by_kind["PEAK"][0]
    assert close(peak["measured_g"], max(measured))
    assert peak["sample"] == measured.index(max(measured))
    if lines_by_kind["CONFIRMED"]:  # the label: the largest from the Event's trigger sample on
        confirmed = lines_by_kind["CONFIRMED"][0]["sample"]
        start = max(e["sample"] for e in lines_by_kind["TRIGGER"] if e["sample"] <= confirmed)
        assert close(peak["event_peak_g"], max(measured[start:]))
    else:
        assert "event_peak_g" not in peak
    # Every window of every confirmed trigger, and nothing else, has its features and forecast.
    feature_lines, forecast_lines = lines_by_kind["FEATURES"], lines_by_kind["FORECAST"]
    assert ([e["sample"] for e in feature_lines]
            == expected_window_samples(lines_by_kind, len(vertical), rec.nominal_rate_hz))
    assert [e["window"] for e in forecast_lines] == [e["window"] for e in feature_lines]
    trigger_samples = [e["sample"] for e in lines_by_kind["TRIGGER"]]
    for feats, fc in zip(feature_lines, forecast_lines):
        start = max(s for s in trigger_samples if s <= feats["sample"])
        window = features.WINDOW_S.index(feats["window"])
        py = features.window_features(vertical, measured, start, window, rec.nominal_rate_hz)
        for name in features.FEATURE_NAMES:
            assert close(feats[name], py[name]), (name, feats[name], py[name])
        median, sigma = features.forecast(model, window, feats)
        assert close(fc["median_g"], 10.0 ** median) and close(fc["sigma"], sigma)


def test_the_scan_compares_something():
    """The parity checks above must cover confirmed triggers, windows and forecasts, not only
    recordings."""
    scans = [event_log.replay(p) for p in REPLAY_FILES[:12]]
    kinds = {e["kind"] for lines in scans for e in lines}
    assert {"TRIGGER", "CONFIRMED", "FEATURES", "FORECAST", "PEAK"} <= kinds
