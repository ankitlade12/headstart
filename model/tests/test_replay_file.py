"""The replay file is the contract between the converter (Python) and sensord (C)."""
import math
import os

import numpy as np
import pytest

import fixture
import replay_file

FIXTURE = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "fixtures", "tiny.hsr")


def recording(rows=100):
    return replay_file.Recording(
        recording_id="2018-02-16-pinotepa-m7.2/006", nominal_rate_hz=31.25,
        start_unix=1518824319.28, origin_unix=1518824379.28, axes="xyz", ends_early=False,
        times=[0.032 * i + (0.041 if i >= 32 else 0.0) for i in range(rows)],
        samples=[(0.001 * i, -0.5 * i, float(i)) for i in range(rows)])


def test_a_written_recording_reads_back_exactly():
    original = recording()
    back = replay_file.decode(replay_file.encode(original))
    assert back.recording_id == original.recording_id
    assert back.nominal_rate_hz == original.nominal_rate_hz
    assert back.start_unix == original.start_unix
    assert back.origin_unix == original.origin_unix
    assert back.axes == original.axes
    assert back.ends_early is False
    # float32 on disk: each time and sample comes back as the float32 nearest the original
    np.testing.assert_allclose(back.times, original.times, rtol=0, atol=1e-6)
    np.testing.assert_allclose(back.samples, original.samples, rtol=1e-6, atol=1e-6)


def test_each_sample_keeps_its_own_time():
    back = replay_file.decode(replay_file.encode(recording(rows=40)))
    steps = np.diff(back.times)
    assert steps[30] == pytest.approx(0.032, abs=1e-6)
    assert steps[31] == pytest.approx(0.073, abs=1e-6)  # the row boundary keeps its longer gap


def test_the_header_and_rows_have_the_fixed_layout_c_reads():
    raw = replay_file.encode(recording(rows=3))
    assert raw[:4] == b"HSR1"
    assert len(raw) == replay_file.HEADER_BYTES + 3 * replay_file.ROW_BYTES
    assert replay_file.HEADER_BYTES == 104 and replay_file.ROW_BYTES == 16


def test_the_c_readers_fixture_is_exactly_what_the_writer_writes():
    """If this fails after a deliberate format change, regenerate the fixture (fixture.py) and
    update the C reader to match."""
    with open(FIXTURE, "rb") as f:
        assert f.read() == replay_file.encode(fixture.fixture_recording())


@pytest.mark.parametrize("bad", [
    {"samples": [(0.0, math.nan, 0.0)] + [(0.0, 0.0, 0.0)] * 2},
    {"times": [0.0, math.inf, 0.2]},
    {"times": [0.0, 0.032, 0.032]},  # not increasing
    {"times": [0.0, 0.05, 0.032]},   # going back
    {"times": [0.01, 0.032, 0.064]},  # the first sample is the start: time 0
])
def test_a_recording_a_reader_could_not_trust_is_refused(bad):
    rec = recording(rows=3)
    for field, value in bad.items():
        setattr(rec, field, value)
    with pytest.raises(ValueError):
        replay_file.encode(rec)


def test_a_file_that_is_not_a_replay_file_is_refused():
    with pytest.raises(ValueError):
        replay_file.decode(b"NOPE" + bytes(200))


def test_a_file_shorter_or_longer_than_its_header_says_is_refused():
    raw = replay_file.encode(recording(rows=3))
    with pytest.raises(ValueError):
        replay_file.decode(raw[:-1])
    with pytest.raises(ValueError):
        replay_file.decode(raw + b"\0")
