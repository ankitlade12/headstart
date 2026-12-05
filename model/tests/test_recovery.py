"""Check 6 (spec: Testing and acceptance criteria; ADR-0006): killing any one process except the
supervisor during a replay loses nothing. Every action that fires in the uninterrupted replay
still fires, none fires twice, the replay reaches its end, and the killed process is back within
1 s, with no other process restarted. The kill must fall between two firings, so it tests both the
latches that stand and the restarted path. The target logs here are written by hand; the
uninterrupted replay is the host replay's lines."""
import recovery
from log_text import parse, without

HOST = """\
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 origin_t=59.983
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311
t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1
t=299.956   sensord  END        samples=9017
"""

START = 24_200_000_000


def target(restart, resume=""):
    """A target log of the replay with one RESTART line, and a resumed REPLAY if given."""
    return f"""\
t=0.000     supervisor SPAWN    process=actiond mono_ns=20000000000
t=0.000     supervisor SPAWN    process=detectd mono_ns=20000100000
t=0.000     supervisor SPAWN    process=sensord mono_ns=23950000000
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 origin_t=59.983 start_ns={START} mono_ns=23960000000
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311 mono_ns={START + 71_680_000_000}
{restart}
{resume}t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429 mono_ns={START + 80_800_000_000}
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1 mono_ns={START + 80_802_000_000}
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1 mono_ns={START + 80_803_000_000}
t=299.956   sensord  END        samples=9017 mono_ns={START + 299_960_000_000}
"""


def restart_line(process, down_ms, at_s=74.8):
    return (f"t={at_s:<9.3f} supervisor RESTART  process={process} down_ms={down_ms} "
            f"mono_ns={START + int(at_s * 1e9)}")


ACTIOND_KILLED = target(restart_line("actiond", 4.2))
SENSORD_RESUME = (f"t=74.806    sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 "
                  f"samples=9017 origin_t=59.983 start_ns={START} mono_ns={START + 74_806_000_000}\n")
SENSORD_KILLED = target(restart_line("sensord", 3.2), SENSORD_RESUME)


def test_a_run_that_lost_nothing_passes():
    assert recovery.problems(parse(ACTIOND_KILLED), parse(HOST), "actiond") == []
    assert recovery.problems(parse(SENSORD_KILLED), parse(HOST), "sensord") == []


def test_a_killed_process_that_never_came_back_fails():
    found = recovery.problems(parse(without(ACTIOND_KILLED, "RESTART")), parse(HOST), "actiond")
    assert len(found) == 1 and "actiond" in found[0]


def test_a_restart_that_took_a_second_or_more_fails():
    slow = target(restart_line("actiond", 1000.0))
    found = recovery.problems(parse(slow), parse(HOST), "actiond")
    assert len(found) == 1 and "1000" in found[0]


def test_another_process_restarting_too_fails():
    cascade = target(restart_line("actiond", 4.2) + "\n" + restart_line("detectd", 6.0, 74.81))
    found = recovery.problems(parse(cascade), parse(HOST), "actiond")
    assert len(found) == 1 and "detectd" in found[0]


def test_a_process_restarted_twice_fails():
    twice = target(restart_line("actiond", 4.2) + "\n" + restart_line("actiond", 3.0, 76.0))
    found = recovery.problems(parse(twice), parse(HOST), "actiond")
    assert len(found) == 1 and "2" in found[0]


def test_a_kill_before_the_first_firing_tests_no_latch_and_fails():
    early = without(ACTIOND_KILLED, "RESTART").replace(
        "t=71.670    actiond  FIRE", restart_line("actiond", 4.2, 50.0) + "\nt=71.670    actiond  FIRE")
    found = recovery.problems(parse(early), parse(HOST), "actiond")
    assert len(found) == 1 and "between" in found[0]


def test_a_resumed_sensord_more_than_a_second_after_its_death_fails():
    late = target(restart_line("sensord", 3.2), SENSORD_RESUME.replace(
        f"mono_ns={START + 74_806_000_000}", f"mono_ns={START + 75_900_000_000}"))
    found = recovery.problems(parse(late), parse(HOST), "sensord")
    assert len(found) == 1 and "REPLAY" in found[0]


def test_an_action_that_fired_twice_fails():
    twice = ACTIOND_KILLED.replace(
        "t=80.796    detectd  STRONG",
        f"t=74.900    actiond  FIRE       action=alarm cause=forecast p=0.311 "
        f"mono_ns={START + 74_900_000_000}\nt=80.796    detectd  STRONG")
    found = recovery.problems(parse(twice), parse(HOST), "actiond")
    assert len(found) == 1 and "alarm" in found[0] and "2" in found[0]


def test_an_action_that_never_fired_fails():
    found = recovery.problems(parse(without(ACTIOND_KILLED, "action=exits")), parse(HOST),
                              "actiond")
    assert len(found) == 1 and "exits" in found[0]


def test_an_action_the_uninterrupted_replay_never_fires_fails():
    extra = ACTIOND_KILLED.replace("t=299.956", "t=95.000    actiond  FIRE       action=gas "
                                   f"cause=override measured_g=0.15 mono_ns={START + 95_000_000_000}"
                                   "\nt=299.956", 1)
    found = recovery.problems(parse(extra), parse(HOST), "actiond")
    assert len(found) == 1 and "gas" in found[0]


def test_a_replay_that_never_reached_its_end_fails():
    found = recovery.problems(parse(without(ACTIOND_KILLED, "END")), parse(HOST), "actiond")
    assert len(found) == 1 and "END" in found[0]
