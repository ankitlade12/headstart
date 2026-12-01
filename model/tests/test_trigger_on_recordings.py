"""The C trigger on the committed M7 recordings (data/replay), through build/host/replay_scan.

These pin ticket 01's checks on real recordings and acceptance check 1, so a change to the
trigger, the converter or the replay format that breaks them fails CI. The expected values come
from sources independent of the trigger: P-wave picks by model/pick_p.py, and the strong level
from ADR-0002.
"""
import glob
import os

import numpy as np

import event_log
import replay_file

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
REPLAY = os.path.join(ROOT, "data", "replay")
STRONG_GAL = 0.085 * 980.665  # ADR-0002

# The recordings whose measured shaking reaches the strong level (the census of Nov 30, 2026).
STRONG = {"2018-02-16-pinotepa-m7.2/006", "2020-06-23-oaxaca-m7.4/001",
          "2020-06-23-oaxaca-m7.4/002", "2020-06-23-oaxaca-m7.4/005",
          "2020-06-23-oaxaca-m7.4/007", "2021-09-08-acapulco-m7.0/011",
          "2021-09-08-acapulco-m7.0/014"}


def scan(recording_id):
    return event_log.replay(os.path.join(REPLAY, recording_id + ".hsr"))


def first_strong_s(rec):
    """Seconds after the origin of the first sample whose measured shaking (the larger
    horizontal axis, resting offset removed) reaches the strong level; None if none does."""
    t = rec.start_unix + rec.times.astype(float) - rec.origin_unix
    horizontal = rec.samples[:, 1:].astype(float)
    shaking = np.abs(horizontal - horizontal[t < 0].mean(axis=0)).max(axis=1)
    strong = np.flatnonzero(shaking >= STRONG_GAL)
    return t[strong[0]] if strong.size else None


def test_2018_device_006_triggers_within_half_a_second_of_its_p_wave():
    pick_s = 8.29  # model/pick_p.py on the raw recording
    on = event_log.first(scan("2018-02-16-pinotepa-m7.2/006"), "TRIGGER")
    assert on is not None and 0.0 <= on - pick_s <= 0.5


def test_2020_device_015_never_triggers():
    """The old trigger setting fired here 10 s before the earthquake, on the noise before it."""
    assert event_log.first(scan("2020-06-23-oaxaca-m7.4/015"), "TRIGGER") is None


def test_check_1_every_strong_recording_is_confirmed_before_strong_shaking():
    strong = {}
    for path in sorted(glob.glob(os.path.join(REPLAY, "*", "*.hsr"))):
        rec = replay_file.read(path)
        if rec.origin_unix == 0.0:
            continue  # quiet noise and disturbances: no earthquake
        at = first_strong_s(rec)
        if at is not None:
            strong[rec.recording_id] = at
    assert set(strong) == STRONG
    for recording_id, strong_s in strong.items():
        confirmed = event_log.first(scan(recording_id), "CONFIRMED")
        assert confirmed is not None and confirmed < strong_s, recording_id
