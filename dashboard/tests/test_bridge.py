"""The dashboard bridge (spec: Dashboard; ADR-0005): it paces a captured event log like the live
one, follows the serial log across reboots, starts every stream with the compiled policy, streams
each line once, and serves only replay files under the replay root."""
import os

import bridge

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
REPLAY_ROOT = os.path.join(ROOT, "data", "replay")


class FakeClock:
    def __init__(self):
        self.now = 100.0
        self.slept = []

    def clock(self):
        return self.now

    def sleep(self, s):
        self.slept.append(round(s, 6))
        self.now += s


def test_a_played_log_keeps_the_gaps_between_replay_times():
    lines = ["t=0.000     sensord  REPLAY     recording=x/1 samples=3",
             "t=8.420     detectd  TRIGGER    sample=263",
             "not an event line",
             "t=8.932     detectd  CONFIRMED  sample=279"]
    c = FakeClock()
    out = list(bridge.paced(lines, speed=2.0, clock=c.clock, sleep=c.sleep))
    assert out == [lines[0], lines[1], lines[3]]
    assert c.slept == [4.21, 0.256]  # 8.42 s and 0.512 s at twice the speed


def test_a_new_replay_line_restarts_the_clock():
    lines = ["t=0.000     sensord  REPLAY     recording=x/1 samples=3",
             "t=5.000     sensord  END        samples=3",
             "t=0.000     sensord  REPLAY     recording=x/2 samples=3",
             "t=1.000     detectd  ARMED"]
    c = FakeClock()
    list(bridge.paced(lines, clock=c.clock, sleep=c.sleep))
    assert c.slept == [5.0, 1.0]


def test_the_live_log_is_awaited_and_followed_across_a_reboot_that_truncates_it(tmp_path):
    path = tmp_path / "serial.log"
    first = "t=0.000     sensord  REPLAY     recording=x/1 samples=3\n"
    after_reboot = "t=0.000     sensord  REPLAY     recording=x/2 samples=3\n"
    steps = [lambda: None,                              # QEMU has not created the file yet
             lambda: path.write_text(first),            # the first boot writes a line
             lambda: path.write_text(""),               # a reboot truncates the file
             lambda: path.write_text(after_reboot)]     # and the new boot writes again

    def sleep(_):
        if steps:
            steps.pop(0)()

    lines = bridge.followed(str(path), sleep=sleep)
    assert next(lines) == first.rstrip("\n")
    assert next(lines) == after_reboot.rstrip("\n")


def test_every_stream_starts_with_the_compiled_policy():
    line = bridge.policy_line()
    assert line.startswith("t=0.000") and " POLICY " in line
    assert "strong_level_g=0.085" in line and "gas=0.9/0.15" in line


def test_only_a_replay_file_under_the_root_is_served():
    assert bridge.replay_file_path(REPLAY_ROOT, "2018-02-16-pinotepa-m7.2/006").endswith("006.hsr")
    assert bridge.replay_file_path(REPLAY_ROOT, "synthetic/truck-10gal") is not None
    for bad in ("../LICENSE", "2018-02-16-pinotepa-m7.2/../../README", "/etc/passwd",
                "2018-02-16-pinotepa-m7.2/999", "a/b/c"):
        assert bridge.replay_file_path(REPLAY_ROOT, bad) is None, bad


def test_each_line_streams_once_with_its_index_as_the_message_id():
    log = bridge.LogLines()
    log.add("t=0.000     sensord  REPLAY     recording=x/1 samples=3")
    log.add("t=9.960     detectd  ARMED")
    assert log.after(1, timeout_s=0.01) == ["t=9.960     detectd  ARMED"]
    assert log.after(2, timeout_s=0.01) == []
    assert bridge.sse_message(1, "t=9.960     detectd  ARMED") == (
        b"id: 1\ndata: t=9.960     detectd  ARMED\n\n")
