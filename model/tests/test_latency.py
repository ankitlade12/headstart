"""Decision latency on the target (spec: How it works, timing targets; check 3), from a target
event log written by hand. A sample is due at the REPLAY line's start_ns plus its replay time,
less the half millisecond t is rounded to; each FIRE line's latency runs from its sample's due time
to the line's own mono_ns."""
import pytest

import latency
from log_text import parse, without

START_NS = 24_200_821_246

LOG = f"""\
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 start_ns={START_NS} mono_ns={START_NS - 249_000_000}
t=71.670    detectd  FORECAST   window=3 median_g=0.0607403 sigma=0.296402 mono_ns={START_NS + 71_673_529_059}
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311 mono_ns={START_NS + 71_675_748_725}
t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429 mono_ns={START_NS + 80_799_381_815}
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1 mono_ns={START_NS + 80_801_626_488}
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1 mono_ns={START_NS + 80_802_375_713}
t=299.956   sensord  END        samples=9017 mono_ns={START_NS + 299_964_143_243}
"""


def test_each_fire_lines_latency_runs_from_its_samples_due_time():
    found = latency.firings(parse(LOG))
    assert [(f.action, f.t) for f in found] == [("alarm", 71.670), ("elevator", 80.796),
                                                ("exits", 80.796)]
    assert [round(f.latency_ms, 3) for f in found] == [6.249, 6.126, 6.876]
    assert latency.problems(found, []) == []


def test_a_log_without_firings_has_no_latencies():
    assert latency.firings(parse(without(LOG, "FIRE"))) == []


def test_each_replay_in_a_log_has_its_own_start():
    second_start = START_NS + 400_000_000_000
    second = (f"t=0.000     sensord  REPLAY     recording=2021-09-08-acapulco-m7.0/011 "
              f"samples=7000 start_ns={second_start} mono_ns={second_start - 249_000_000}\n"
              f"t=50.000    actiond  FIRE       action=gas cause=override measured_g=0.2 "
              f"mono_ns={second_start + 50_003_000_000}\n")
    found = latency.firings(parse(LOG + second))
    assert (found[-1].action, round(found[-1].latency_ms, 3)) == ("gas", 3.5)


def test_a_resumed_replay_keeps_its_start():
    # sensord, killed at t=75 and restarted, writes REPLAY again with the same start.
    resumed = LOG.replace(
        "t=80.796    detectd  STRONG",
        f"t=75.012    sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
        f"start_ns={START_NS} mono_ns={START_NS + 75_012_000_000}\n"
        "t=80.796    detectd  STRONG")
    assert ([round(f.latency_ms, 3) for f in latency.firings(parse(resumed))]
            == [6.249, 6.126, 6.876])


def test_a_firing_at_100_ms_or_more_is_a_problem():
    slow = LOG.replace(f"mono_ns={START_NS + 71_675_748_725}", f"mono_ns={START_NS + 71_769_600_000}")
    found = latency.problems(latency.firings(parse(slow)), [])
    assert len(found) == 1 and "alarm" in found[0] and "100 ms" in found[0]


def test_a_firing_before_its_sample_was_due_is_a_problem():
    early = LOG.replace(f"mono_ns={START_NS + 71_675_748_725}", f"mono_ns={START_NS + 71_660_000_000}")
    found = latency.problems(latency.firings(parse(early)), [])
    assert len(found) == 1 and "before its sample was due" in found[0]


def test_a_fire_line_before_any_replay_cannot_be_measured():
    with pytest.raises(ValueError, match="REPLAY"):
        latency.firings(parse("t=1.000     actiond  FIRE       action=alarm cause=override "
                              "measured_g=0.1 mono_ns=5\n"))


def test_a_host_replays_lines_cannot_be_measured():
    with pytest.raises(ValueError, match="start_ns"):
        latency.firings(parse("t=0.000     sensord  REPLAY     recording=fixture/000 samples=3\n"))


def test_a_replay_that_kept_its_pace_ends_on_time():
    assert [round(lag, 3) for lag in latency.end_lags(parse(LOG))] == [8.643]
    assert latency.problems(latency.firings(parse(LOG)), latency.end_lags(parse(LOG))) == []


def test_a_replay_that_fell_behind_is_a_problem():
    # The host slept for 17 minutes: the guest's clock jumped, and the replay's last 230 s of
    # samples all fell due at once.
    stalled = LOG.replace(f"mono_ns={START_NS + 299_964_143_243}",
                          f"mono_ns={START_NS + 1_352_000_000_000}")
    found = latency.problems(latency.firings(parse(stalled)), latency.end_lags(parse(stalled)))
    assert len(found) == 1 and "fell behind" in found[0]

