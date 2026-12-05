"""The target's event lines against the host replay of the same replay file (spec: Dashboard;
ADR-0005): on QNX, sensord, detectd and actiond write the lines that build/host/replay_scan writes
for the trusted path, each with mono_ns added. The target log here is written by hand in the
target's form, from the 2018 M7.2 device 006 lines that replay_scan printed when ticket 09 was
built."""
import target_parity
from log_text import parse as lines, without

HOST = """\
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 origin_t=59.983
t=10.390    detectd  ARMED
t=68.540    detectd  TRIGGER    sample=2060
t=69.052    detectd  CONFIRMED  sample=2076
t=69.052    detectd  FEATURES   window=0.5 sample=2076 pa_g=0.0047 pv_cm_s=0.08 pd_cm=0.004 tau_c_s=0.9 cav_cm_s=3.1
t=69.052    detectd  FORECAST   window=0.5 median_g=0.0312865 sigma=0.373899
t=71.670    detectd  FORECAST   window=3 median_g=0.0607403 sigma=0.296402
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311
t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1
t=299.956   sensord  END        samples=9017
t=299.956   detectd  PEAK       measured_g=0.138632 sample=2603 event_peak_g=0.138632
"""

TARGET = """\
t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 origin_t=59.983 start_ns=31250000000 mono_ns=31000000000
t=10.390    detectd  ARMED      mono_ns=41390000000
t=68.540    detectd  TRIGGER    sample=2060 mono_ns=99540000000
t=69.052    detectd  CONFIRMED  sample=2076 mono_ns=100052000000
t=69.052    detectd  FORECAST   window=0.5 median_g=0.0312865 sigma=0.373899 mono_ns=100052100000
t=71.670    detectd  FORECAST   window=3 median_g=0.0607403 sigma=0.296402 mono_ns=102670000000
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311 mono_ns=102670200000
t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429 mono_ns=111796000000
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1 mono_ns=111796100000
t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1 mono_ns=111796150000
t=299.956   sensord  END        samples=9017 mono_ns=330956000000
"""


def test_a_target_log_with_the_host_replays_lines_matches():
    assert target_parity.differences(lines(TARGET), lines(HOST)) == []


def test_a_missing_line_is_a_difference():
    found = target_parity.differences(lines(without(TARGET, "action=exits")), lines(HOST))
    assert found and any("FIRE" in difference for difference in found)


def test_a_line_the_host_replay_does_not_write_is_a_difference():
    extra = TARGET.replace("t=299.956", "t=95.000    actiond  FIRE       action=gas cause=override "
                           "measured_g=0.15 mono_ns=126000000000\nt=299.956", 1)
    assert target_parity.differences(lines(extra), lines(HOST))


def test_a_changed_value_is_a_difference():
    changed = TARGET.replace("median_g=0.0607403", "median_g=0.0613477")  # 1% higher
    found = target_parity.differences(lines(changed), lines(HOST))
    assert len(found) == 1 and "median_g" in found[0]


def test_a_value_rounded_differently_in_its_last_digit_is_not_a_difference():
    rounded = TARGET.replace("sigma=0.373899", "sigma=0.3739")
    assert target_parity.differences(lines(rounded), lines(HOST)) == []


def test_a_different_time_is_a_difference():
    later = TARGET.replace("t=68.540    detectd  TRIGGER", "t=68.572    detectd  TRIGGER")
    assert target_parity.differences(lines(later), lines(HOST))


def test_lines_of_different_processes_may_interleave_in_any_order():
    # sensord writes END right after sending its last sample, while detectd and actiond, on the
    # other CPU, may still be writing that sample's lines.
    target = TARGET.splitlines()
    end = target.pop()  # sensord's END
    target.insert(len(target) - 3, end)  # ahead of the STRONG and FIRE lines of t=80.796
    shuffled = "".join(line + "\n" for line in target)
    assert target_parity.differences(lines(shuffled), lines(HOST)) == []


def test_lines_of_one_process_out_of_order_are_a_difference():
    target = TARGET.splitlines()
    i = next(n for n, line in enumerate(target) if "window=0.5" in line)
    target[i], target[i + 1] = target[i + 1], target[i]  # the two FORECAST lines swapped
    swapped = "".join(line + "\n" for line in target)
    assert target_parity.differences(lines(swapped), lines(HOST))


FAULT_HOST = """\
t=0.000     sensord  REPLAY     recording=fixture/000 samples=3 origin_t=60.000
t=0.032     sensord  FAULT      sample=1
t=0.105     sensord  END        samples=3
t=0.105     detectd  PEAK       measured_g=0.00414 sample=2
"""


def test_a_sensor_fault_on_the_host_must_be_on_the_target_too():
    missing = ("t=0.000     sensord  REPLAY     recording=fixture/000 samples=3 origin_t=60.000 "
               "mono_ns=23477797017\n"
               "t=0.105     sensord  END        samples=3 mono_ns=23478697828\n")
    found = target_parity.differences(lines(missing), lines(FAULT_HOST))
    assert found and any("FAULT" in difference for difference in found)


def test_lines_of_other_kinds_on_the_target_are_left_out():
    spawned = "t=0.000     supervisor SPAWN   process=detectd mono_ns=30000000000\n" + TARGET
    assert target_parity.differences(lines(spawned), lines(HOST)) == []


RESET = "t=0.000     actiond  RESET      mono_ns=30000000000\n"


def later(target):
    """The same replay, started later: each replay has its own start."""
    return target.replace("start_ns=31250000000", "start_ns=331250000000")


def two_replays(first, second):
    return RESET + first + RESET.replace("t=0.000  ", "t=299.956") + later(second)


def test_each_replay_of_a_boot_matches_its_own_host_replay():
    log = two_replays(TARGET, TARGET)
    assert target_parity.replay_differences(lines(log), [lines(HOST), lines(HOST)]) == []


def test_a_difference_in_the_second_replay_names_it():
    log = two_replays(TARGET, without(TARGET, "action=exits"))
    found = target_parity.replay_differences(lines(log), [lines(HOST), lines(HOST)])
    assert found and all(difference.startswith("replay 2") for difference in found)


def test_a_replay_without_a_reset_before_it_is_a_difference():
    log = RESET + TARGET + later(TARGET)  # the second replay started with the first one's latches
    found = target_parity.replay_differences(lines(log), [lines(HOST), lines(HOST)])
    assert any("RESET" in difference and "replay 2" in difference for difference in found)


def test_a_log_with_a_replay_missing_is_a_difference():
    found = target_parity.replay_differences(lines(RESET + TARGET), [lines(HOST), lines(HOST)])
    assert any("2 replays" in difference for difference in found)


def test_a_resumed_replay_belongs_to_the_replay_it_resumes():
    resumed = TARGET.replace(
        "t=80.796    detectd  STRONG",
        "t=75.012    sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
        "origin_t=59.983 start_ns=31250000000 mono_ns=106000000000\nt=80.796    detectd  STRONG")
    found = target_parity.replay_differences(lines(RESET + resumed), [lines(HOST)])
    # The resume cannot match an uninterrupted replay, but it is not a second replay.
    assert found and all(difference.startswith("replay 1:") for difference in found)


def test_a_sensord_resumed_before_its_first_sample_stays_in_its_replay():
    # Killed during the quarter second before the replay's start, it resumes at t=0, with the
    # same start: still the same replay.
    resumed = TARGET.replace(
        "t=10.390    detectd  ARMED",
        "t=0.000     sensord  REPLAY     recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
        "origin_t=59.983 start_ns=31250000000 mono_ns=31100000000\nt=10.390    detectd  ARMED")
    found = target_parity.replay_differences(lines(RESET + resumed), [lines(HOST)])
    assert found and all(difference.startswith("replay 1:") for difference in found)


def test_a_reset_during_the_replay_before_does_not_count_for_the_next():
    mid_reset = TARGET.replace("t=80.796    detectd  STRONG", "t=75.000    actiond  RESET      "
                               "mono_ns=105000000000\nt=80.796    detectd  STRONG")
    found = target_parity.replay_differences(lines(RESET + mid_reset + later(TARGET)),
                                             [lines(HOST), lines(HOST)])
    assert any("replay 2 has no RESET line before it" in difference for difference in found)

