"""A sample that is not finite is a sensor fault (spec: Data; ticket 09): the replay logs a FAULT
line for it, never feeds it to the detector, and replays the rest. build/host/replay_scan shares
sensord's line code, so its lines here are the target's, without mono_ns. The replay file is the
three-sample fixture (model/tests/fixture.py) with one value made not finite."""
import struct
import subprocess

import event_log
import replay_file
from fixture import fixture_recording

HEADER_BYTES, ROW_BYTES = 104, 16


def fixture_with(row, value_offset, value):
    """The fixture's bytes with one float32 in one row replaced."""
    data = bytearray(replay_file.encode(fixture_recording()))
    struct.pack_into("<f", data, HEADER_BYTES + row * ROW_BYTES + value_offset, value)
    return bytes(data)


def host_replay(tmp_path, data):
    path = tmp_path / "replay.hsr"
    path.write_bytes(data)
    return subprocess.run([event_log.REPLAY_SCAN, str(path)], capture_output=True, text=True)


def test_a_value_that_is_not_finite_is_skipped_with_a_fault_line(tmp_path):
    # Row 1's first horizontal axis, which holds 980 gal (about 1 g), becomes NaN.
    run = host_replay(tmp_path, fixture_with(1, 8, float("nan")))
    assert run.returncode == 0, run.stderr
    lines = [event_log.parse_line(line) for line in run.stdout.splitlines()]
    assert [line["kind"] for line in lines] == ["REPLAY", "FAULT", "END", "PEAK"]
    fault = lines[1]
    assert (fault["process"], fault["t"], fault["sample"]) == ("sensord", 0.032, 1)
    assert lines[2]["samples"] == 3  # the replay went on to the last row


def test_the_skipped_sample_never_counts_as_shaking(tmp_path):
    # Row 1's other values (980 gal on one horizontal axis) stay, but its vertical becomes
    # infinite: had the row reached the detector, the peak would be near 0.5 g.
    run = host_replay(tmp_path, fixture_with(1, 4, float("inf")))
    lines = [event_log.parse_line(line) for line in run.stdout.splitlines()]
    peak = next(line for line in lines if line["kind"] == "PEAK")
    assert peak["measured_g"] < 0.01
    assert peak["sample"] != 1


def test_a_time_that_is_not_finite_ends_the_replay(tmp_path):
    run = host_replay(tmp_path, fixture_with(1, 0, float("nan")))
    assert run.returncode == 2
    lines = [event_log.parse_line(line) for line in run.stdout.splitlines()]
    assert [line["kind"] for line in lines] == ["REPLAY", "END"]
    assert lines[1]["samples"] == 1
