"""Check 2 on the host (spec: Acceptance checks): no quiet noise, door slam or footsteps starts an
Event, and no disturbance fires an action.

Replays every committed quiet-noise and disturbance replay file through detectd's and actiond's
C code (model/noise_test.py). The synthetic trucks' confirmed triggers are a known limit: the
trigger confirms a rumble that keeps building in its band (spec: Detection and forecast)."""
import os

import pytest

import noise_test

REPLAY = os.path.join(os.path.dirname(__file__), "..", "..", "data", "replay")


@pytest.fixture(scope="module")
def tallies():
    quiet, synthetic = noise_test.run(REPLAY)
    return quiet, {t.recording.split("/")[1]: t for t in synthetic}


def test_quiet_noise_has_ten_armed_device_hours_and_no_confirmed_trigger(tallies):
    quiet, _ = tallies
    assert sum(t.armed_s for t in quiet) / 3600 >= 10.0
    assert [t.recording for t in quiet if t.confirmed or t.strong] == []


@pytest.mark.parametrize("name", ["door-slam-10gal", "door-slam-40gal", "door-slam-100gal",
                                  "footsteps-2gal"])
def test_a_short_disturbance_has_its_trigger_withdrawn(tallies, name):
    t = tallies[1][name]
    assert t.triggers == t.withdrawn == 1 and t.confirmed == 0 and not t.strong


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="known limit, reported by check 2: a 2-7 Hz rumble that keeps "
                          "building passes the 0.5 s confirmation like a P wave")
@pytest.mark.parametrize("name", ["truck-2gal", "truck-5gal", "truck-10gal"])
def test_a_truck_starts_no_event(tallies, name):
    assert tallies[1][name].confirmed == 0


def test_no_disturbance_fires_an_action_or_reaches_the_strong_level(tallies):
    quiet, synthetic = tallies
    assert len(synthetic) == 7
    assert [name for name, t in synthetic.items() if t.fired or t.strong] == []
    assert [t.recording for t in quiet if t.fired] == []
