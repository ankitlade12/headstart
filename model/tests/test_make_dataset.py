"""The dataset comes from detectd's own C code (spec: Data, pipeline step 4): features at the
sample where the C trigger fires, and labels only where the peak shaking is known."""
import os

import pytest

import event_log
import features
import make_dataset

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
STRONG_G = 0.085


def replay_path(recording_id):
    return os.path.join(ROOT, "data", "replay", recording_id + ".hsr")


def rows_for(recording_id):
    return make_dataset.recording_rows(replay_path(recording_id),
                                       {"earthquake_id": recording_id.split("/")[0]})


def test_a_confirmed_recording_gives_one_labelled_row_per_window():
    rows = rows_for("2018-02-16-pinotepa-m7.2/006")
    assert [r["window_s"] for r in rows] == list(features.WINDOW_S)
    peak = rows[0]["peak_g"]
    assert peak >= STRONG_G and all(r["peak_g"] == peak for r in rows)
    # pa is the peak measured shaking inside the window: it grows with the window, never past
    # the peak of the Event that follows.
    pa = [r["pa_g"] for r in rows]
    assert pa == sorted(pa) and pa[-1] <= peak


def test_the_label_is_the_peak_from_the_trigger_on_not_before_it():
    # On this recording the largest measured shaking of the file comes about 0.5 s before the
    # trigger; the label is the largest from the trigger sample on.
    path = os.path.join(ROOT, "data", "cache", "replay", "2017-12-21-corralero-m5.1", "008.hsr")
    if not os.path.exists(path):
        pytest.skip("training-only data: present where model/convert.py has run")
    peak = event_log.first(event_log.replay(path), "PEAK", key="measured_g")
    rows = make_dataset.recording_rows(path, {"earthquake_id": "2017-12-21-corralero-m5.1"})
    assert rows and rows[0]["peak_g"] < peak


def test_a_recording_that_stops_early_has_features_but_no_label():
    rows = rows_for("2021-09-08-acapulco-m7.0/014")
    assert len(rows) == len(features.WINDOW_S)
    assert all(r["peak_g"] is None and r["ends_early"] for r in rows)


def test_a_recording_without_a_confirmed_trigger_gives_no_rows():
    assert rows_for("2020-06-23-oaxaca-m7.4/015") == []
