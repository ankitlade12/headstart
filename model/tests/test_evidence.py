"""Checks 1, 2, 3 and 5 on the target's evidence logs (spec: Testing and acceptance criteria;
ticket 15), from evidence written by hand: each recording's target log beside its host replay's
lines, whose PEAK line gives the recording's peak shaking."""
import os

import common
import evidence
from log_text import parse

STRONG_G = 0.085
START = 24_000_000_000
ARMED_T = 9.962


def target(recording, body="", end_t=290.0):
    """A target log of one replay, after a RESET, with these lines, and its END."""
    return parse(f"""\
t=0.000     actiond  RESET      mono_ns={START - 300_000_000}
t=0.000     sensord  REPLAY     recording={recording} samples=9000 start_ns={START} mono_ns={START - 1}
{body}t={end_t:<9.3f} sensord  END        samples=9000 mono_ns={START + round(end_t * 1e9) + 2_000_000}
""")


def host(recording, peak_g, body="", end_t=290.0):
    return parse(f"""\
t=0.000     sensord  REPLAY     recording={recording} samples=9000
{body}t={end_t:<9.3f} sensord  END        samples=9000
t={end_t:<9.3f} detectd  PEAK       measured_g={peak_g} sample=100
""")


def fire(t, action, cause="override", value="measured_g=0.1"):
    return (f"t={t:<9.3f} actiond  FIRE       action={action} cause={cause} {value} "
            f"mono_ns={START + round(t * 1e9) + 3_000_000}\n")


def mark(t, process, kind, fields=""):
    return f"t={t:<9.3f} {process:<8} {kind:<10} {fields} mono_ns={START + round(t * 1e9) + 1_000_000}\n"


STRONG_LINES = (mark(68.54, "detectd", "TRIGGER", "sample=2060") + mark(69.052, "detectd", "CONFIRMED", "sample=2076")
                + mark(80.796, "detectd", "STRONG", "measured_g=0.1 sample=2429") + fire(80.796, "alarm"))
ARMED = mark(ARMED_T, "detectd", "ARMED")


def ev(recording, target_body, peak_g, host_body=None, end_t=290.0):
    return evidence.Evidence(recording, target(recording, target_body, end_t),
                             host(recording, peak_g, target_body if host_body is None else host_body, end_t))


def quiet_noise(recording, hours, body=""):
    """Quiet noise armed for this many hours."""
    return ev(recording, ARMED + body, 0.001, end_t=ARMED_T + hours * 3600)


TEN_QUIET_HOURS = quiet_noise("quiet/001-x", 10.0)


def strong(recording, confirmed_t, strong_t):
    """A recording that reaches the strong level, its trigger confirmed at confirmed_t."""
    return ev(recording, mark(confirmed_t - 0.512, "detectd", "TRIGGER", "sample=1")
              + mark(confirmed_t, "detectd", "CONFIRMED", "sample=17")
              + mark(strong_t, "detectd", "STRONG", "measured_g=0.1 sample=2429"), 0.14)


def test_a_strong_recording_that_confirms_before_strong_shaking_passes_check_1():
    found, _ = evidence.check_1([ev("2018-x/006", STRONG_LINES, 0.14)], STRONG_G)
    assert found == []


def test_a_strong_recording_confirmed_only_after_strong_shaking_fails_check_1():
    late = (mark(80.796, "detectd", "STRONG", "measured_g=0.1 sample=2429")
            + mark(81.0, "detectd", "TRIGGER", "sample=2431") + mark(81.5, "detectd", "CONFIRMED", "sample=2447"))
    found, _ = evidence.check_1([ev("2018-x/009", late, 0.12)], STRONG_G)
    assert len(found) == 1 and "2018-x/009" in found[0]


def test_check_1_gives_each_earthquakes_numbers_on_their_own():
    _, numbers = evidence.check_1([strong("2018-02-16-pinotepa-m7.2/006", 69.0, 80.7),
                                   strong("2020-06-23-oaxaca-m7.4/001", 67.0, 73.5),
                                   strong("2020-06-23-oaxaca-m7.4/002", 60.0, 78.8)], STRONG_G)
    assert numbers == ("3 of 3 recordings that reach the strong level confirmed a trigger before "
                       "strong shaking: Pinotepa 2018, 1 of 1, 11.7 s before it; Oaxaca 2020, 2 of 2, "
                       "6.5 to 18.8 s before it")


def test_quiet_noise_with_a_confirmed_trigger_fails_check_2():
    confirmed = mark(100.0, "detectd", "TRIGGER", "sample=3125") + mark(100.512, "detectd", "CONFIRMED", "sample=3141")
    found, _ = evidence.check_2([quiet_noise("quiet/001-x", 10.0, confirmed)])
    assert found == ["quiet/001-x: 1 confirmed trigger(s)"]


def test_quiet_noise_short_of_ten_armed_hours_fails_check_2():
    found, numbers = evidence.check_2([quiet_noise("quiet/001-x", 9.9)])
    assert found == ["9.9 armed device-hours of quiet noise, short of the 10 the check needs"]
    assert "(9.9 armed device-hours)" in numbers


def test_a_truck_that_confirms_is_counted_as_the_known_limit_not_a_failure():
    confirmed = mark(60.0, "detectd", "TRIGGER", "sample=1875") + mark(60.512, "detectd", "CONFIRMED", "sample=1891")
    found, numbers = evidence.check_2([TEN_QUIET_HOURS, ev("synthetic/truck-5gal", confirmed, 0.01)])
    assert found == [] and numbers.endswith("the trucks confirmed 1 of their 1 triggers, a known limit")


def test_the_trucks_triggers_are_counted_not_the_trucks():
    twice = (mark(40.0, "detectd", "TRIGGER", "sample=1250") + mark(40.512, "detectd", "WITHDRAWN", "sample=1266")
             + mark(60.0, "detectd", "TRIGGER", "sample=1875") + mark(60.512, "detectd", "CONFIRMED", "sample=1891"))
    _, numbers = evidence.check_2([TEN_QUIET_HOURS, ev("synthetic/truck-5gal", twice, 0.01)])
    assert numbers.endswith("the trucks confirmed 1 of their 2 triggers, a known limit")


def test_a_disturbance_that_fires_an_action_fails_check_2():
    found, _ = evidence.check_2([TEN_QUIET_HOURS, ev("synthetic/door-slam-100gal", fire(30.0, "alarm"), 0.11)])
    assert found == ["synthetic/door-slam-100gal: 1 action(s) fired"]


def test_a_gas_firing_where_the_peak_stays_below_the_strong_level_fails_check_5():
    found, _ = evidence.check_5([ev("2020-x/002", fire(80.0, "gas"), 0.07)], STRONG_G)
    assert len(found) == 1 and "2020-x/002" in found[0]


def test_a_failed_check_5_still_gives_its_numbers():
    _, numbers = evidence.check_5([ev("2020-x/002", fire(80.0, "gas"), 0.07),
                                   ev("2021-x/011", fire(80.0, "gas"), 0.45)], STRONG_G)
    assert numbers == "the gas valve closed on 2 recordings, 1 of the 1 whose peak stays below the strong level"


def test_a_gas_firing_on_a_strong_recording_passes_check_5():
    found, _ = evidence.check_5([ev("2021-x/011", fire(80.0, "gas"), 0.45)], STRONG_G)
    assert found == []


def test_a_target_log_unlike_its_host_replay_is_a_parity_problem():
    found, numbers = evidence.parity([ev("2018-x/006", STRONG_LINES, 0.14, host_body="")], 1)
    assert found and all(problem.startswith("2018-x/006") for problem in found)
    assert numbers.startswith("0 of 1 recordings")


def test_a_slow_firing_fails_check_3():
    slow = fire(80.796, "alarm").replace(f"mono_ns={START + 80_796_000_000 + 3_000_000}",
                                         f"mono_ns={START + 80_796_000_000 + 150_000_000}")
    found, _ = evidence.check_3([ev("2018-x/006", slow, 0.14)])
    assert len(found) == 1 and "2018-x/006" in found[0]


def test_a_firing_whose_decision_time_cannot_be_measured_is_a_check_3_problem():
    no_replay = parse(fire(80.796, "alarm"))
    found, _ = evidence.check_3([evidence.Evidence("2018-x/006", no_replay, no_replay)])
    assert len(found) == 1 and found[0].startswith("2018-x/006: ")


def later_boot(lines, ns=7_000_000_000):
    """The same lines as a later boot logs them: every timestamp ns later."""
    return [{key: value + ns if key in ("mono_ns", "start_ns") else value
             for key, value in line.items()} for line in lines]


def test_a_rerun_that_differs_only_in_its_timestamps_matches_the_first_run():
    first = target("2018-x/006", STRONG_LINES)
    assert evidence.rerun_differences(first, later_boot(first)) == []


def test_a_rerun_that_fires_another_action_differs_from_the_first_run():
    first = target("2018-x/006", STRONG_LINES)
    rerun = later_boot(target("2018-x/006", STRONG_LINES + fire(80.796, "elevator")))
    found = evidence.rerun_differences(first, rerun)
    assert len(found) == 1 and "actiond line 3" in found[0] and "elevator" in found[0]


def test_a_rerun_with_another_forecast_value_differs_from_the_first_run():
    first = target("2018-x/006", fire(71.67, "alarm", "forecast", "p=0.311"))
    rerun = later_boot(target("2018-x/006", fire(71.67, "alarm", "forecast", "p=0.312")))
    assert len(evidence.rerun_differences(first, rerun)) == 1


def test_two_processes_lines_in_another_order_are_no_rerun_difference():
    """Processes run at once, so their lines may interleave differently from boot to boot."""
    first = target("2018-x/006", STRONG_LINES)
    reordered = (mark(68.54, "detectd", "TRIGGER", "sample=2060") + mark(69.052, "detectd", "CONFIRMED", "sample=2076")
                 + fire(80.796, "alarm") + mark(80.796, "detectd", "STRONG", "measured_g=0.1 sample=2429"))
    assert evidence.rerun_differences(first, later_boot(target("2018-x/006", reordered))) == []


def write_log(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG = f"""\
t=0.000     actiond  RESET      mono_ns={START - 300_000_000}
t=0.000     sensord  REPLAY     recording=2018-x/006 samples=9000 start_ns={START} mono_ns={START - 1}
t=290.000   sensord  END        samples=9000 mono_ns={START + 290_002_000_000}
"""


def test_the_rerun_check_passes_when_each_rerun_log_matches_its_first_run(tmp_path):
    write_log(tmp_path / "2018-x" / "006.log", LOG)
    write_log(tmp_path / "rerun" / "2018-x" / "006.log", LOG.replace(str(START), str(START + 5)))
    found, numbers = evidence.check_rerun(str(tmp_path), ["2018-x/006"])
    assert found == [] and numbers.startswith("1 of 1 ")


def test_the_rerun_check_fails_for_an_earthquake_without_a_rerun_log(tmp_path):
    write_log(tmp_path / "2018-x" / "006.log", LOG)
    write_log(tmp_path / "2018-x" / "007.log", LOG.replace("2018-x/006", "2018-x/007"))
    write_log(tmp_path / "rerun" / "2018-x" / "006.log", LOG)
    found, numbers = evidence.check_rerun(str(tmp_path), ["2018-x/006", "2018-x/007"])
    assert found == ["2018-x/007 has no rerun log"] and numbers.startswith("1 of 2 ")


def test_the_rerun_check_fails_without_a_rerun(tmp_path):
    write_log(tmp_path / "2018-x" / "006.log", LOG)
    found, _ = evidence.check_rerun(str(tmp_path), ["2018-x/006"])
    assert len(found) == 1 and "rerun" in found[0]


def test_the_rerun_logs_are_not_recordings_of_their_own(tmp_path):
    write_log(tmp_path / "rerun" / "2018-x" / "006.log", LOG)
    assert evidence.load(str(tmp_path), str(tmp_path / "no-replays")) == []


def test_a_replay_file_without_an_evidence_log_is_a_problem(tmp_path):
    write_log(tmp_path / "evidence" / "2018-x" / "006.log", LOG)
    write_log(tmp_path / "evidence" / "rerun" / "2018-x" / "006.log", LOG)
    for recording in ("2018-x/006", "quiet/001-x"):
        write_log(tmp_path / "replay" / f"{recording}.hsr", "")
    assert evidence.missing_logs(str(tmp_path / "evidence"), str(tmp_path / "replay")) == [
        "quiet/001-x has no evidence log"]


def test_an_evidence_log_without_a_replay_file_is_a_problem_not_a_recording(tmp_path):
    write_log(tmp_path / "evidence" / "2018-x" / "009.log", LOG)
    (tmp_path / "replay").mkdir()
    assert evidence.missing_logs(str(tmp_path / "evidence"), str(tmp_path / "replay")) == [
        "2018-x/009 has an evidence log but no replay file"]
    assert evidence.load(str(tmp_path / "evidence"), str(tmp_path / "replay")) == []


def test_the_readme_block_says_a_failed_check_failed():
    block = evidence.readme_block(3, [evidence.Result(
        "Check 1: confirmed before strong shaking",
        ["2018-x/009 reaches the strong level but did not confirm",
         "2018-x/010 reaches the strong level but did not confirm"], "1 of 3 recordings")])
    assert "| Check 1: confirmed before strong shaking | Failed: 2018-x/009 reaches the strong level " \
           "but did not confirm (and 1 more) |" in block


def test_the_readme_block_gives_a_passed_checks_numbers():
    block = evidence.readme_block(3, [evidence.Result("Check 3: decision time", [], "3 actions, median 8.2 ms")])
    assert "| Check 3: decision time | 3 actions, median 8.2 ms |" in block


def test_the_readme_block_goes_between_the_readmes_evidence_markers():
    text = f"# Headstart\n\nBefore.\n\n{evidence.README_START}\nold numbers\n{evidence.README_END}\n\nAfter.\n"
    new = common.replace_between(text, evidence.README_START, evidence.README_END, "new numbers")
    assert new == text.replace("old numbers", "new numbers")


def test_the_rerun_check_names_the_repos_folder_without_the_local_path():
    """Its message goes into the README, so it names the folder from the repo's root."""
    found, _ = evidence.check_rerun(os.path.join(evidence.ROOT, "no-such-evidence"), [])
    assert found == ["no rerun logs in no-such-evidence/rerun (scripts/evidence.sh --rerun)"]
