"""The trusted path's timing with statusd busy or hung, against baseline runs with statusd idle
(spec: ticket 13, "actiond's timing is unchanged while statusd is busy or dead"). Each run's
slowest action and its replays' largest END lag must be within the tolerance of the largest seen
in the baseline runs. The runs here are written by hand."""
import unchanged
from log_text import parse

START = 24_000_000_000


def run(alarm_ms, exits_ms, end_ms):
    """A replay's lines with the given latencies, from each sample's due time."""
    due = lambda t: START + round(t * 1e9) - 500_000  # noqa: E731 - latency.py's due time
    return parse(f"""\
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 start_ns={START} mono_ns={START - 1}
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311 mono_ns={due(71.670) + int(alarm_ms * 1e6)}
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1 mono_ns={due(80.796) + int(exits_ms * 1e6)}
t=299.956   sensord  END        samples=9017 mono_ns={due(299.956) + int(end_ms * 1e6)}
""")


BASELINE = [run(2.5, 2.7, 3.1), run(2.4, 3.0, 2.9)]


def test_loaded_runs_within_the_tolerance_of_the_baseline_are_unchanged():
    assert unchanged.problems(BASELINE, [run(2.6, 7.9, 3.0), run(3.0, 2.8, 7.5)]) == []


def test_a_slower_action_under_load_is_a_change():
    found = unchanged.problems(BASELINE, [run(2.6, 36.1, 3.0)])
    assert len(found) == 1 and "exits" in found[0]


def test_a_replay_falling_behind_under_load_is_a_change():
    found = unchanged.problems(BASELINE, [run(2.6, 2.8, 40.0)])
    assert len(found) == 1 and "END" in found[0]
