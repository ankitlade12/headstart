"""Checks 1, 2, 3 and 5 on the target's evidence logs (spec: Testing and acceptance criteria;
ticket 15). docs/evidence holds one target event log per recording, a whole boot's log named after
the recording (scripts/evidence.sh). Every replay file in data/replay must have one, and each
log's trusted-path lines must equal the host replay's (model/target_parity.py), so the host
results hold on the target too. Then:
  check 1  every earthquake recording that reaches the strong level confirms its trigger before
           its first STRONG line; the time between them is given for each earthquake
  check 2  at least 10 armed device-hours of quiet noise; no confirmed trigger on quiet noise, door
           slams or footsteps, and no action fired on any of them or on any truck; the trucks'
           confirmed triggers are counted, a known limit
  check 3  every action fired within 100 ms of its sample's due time, and every replay kept its
           pace (model/latency.py)
  check 5  no gas valve line on any recording whose peak shaking stays below the strong level
  rerun    every earthquake replayed a second time, in docs/evidence/rerun, logs the same lines
           as the first time apart from their timestamps, mono_ns and start_ns, each process's
           lines in their order
A recording's peak shaking is the host replay's PEAK line; the strong level is the compiled
policy's. Quiet noise and the disturbances (GLOSSARY.md) are the recordings in data/replay/quiet
and data/replay/synthetic; the rest are earthquakes.

Usage: python3 -I model/evidence.py [EVIDENCE_DIR [REPLAY_DIR]]   (docs/evidence, data/replay)
           [--readme | --check-readme]
Prints each check's result with the numbers behind it, and exits 1 if one fails. --readme also
writes them into the README, between its evidence markers; --check-readme fails if the README's
section differs from what --readme would write. Standard library only.
"""
import argparse
import dataclasses
import glob
import itertools
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import event_log  # noqa: E402
import latency  # noqa: E402
import target_parity  # noqa: E402

ROOT = os.path.join(HERE, "..")
RERUN = "rerun"  # the evidence folder's folder for the earthquakes' second run
README = os.path.join(ROOT, "README.md")
README_START = "<!-- headstart:evidence:start -->"
README_END = "<!-- headstart:evidence:end -->"
QUIET_NOISE_HOURS = 10.0  # the spec's check 2 runs over at least this much quiet noise


@dataclasses.dataclass
class Evidence:
    recording: str
    target: list  # the target's event log, parsed
    host: list    # the host replay of the same replay file, parsed


@dataclasses.dataclass
class Result:
    """One check's outcome: each problem found, none if it passed, and the numbers behind it."""
    title: str
    problems: list
    numbers: str


def of_kind(lines, kind):
    return [line for line in lines if line["kind"] == kind]


def count(evidences, kind):
    """How many lines of this kind the target logged over these recordings."""
    return sum(len(of_kind(ev.target, kind)) for ev in evidences)


def counted(n, noun):
    """'no trigger', '1 trigger' or '3 triggers'."""
    return f"no {noun}" if n == 0 else f"{n} {noun}" + ("s" if n > 1 else "")


def peak_g(ev):
    return of_kind(ev.host, "PEAK")[0]["measured_g"]


# What a recording is (GLOSSARY.md), from its folder in data/replay.
def is_quiet_noise(ev):
    return ev.recording.startswith("quiet/")


def is_disturbance(ev):
    return ev.recording.startswith("synthetic/")


def is_earthquake(ev):
    return not is_quiet_noise(ev) and not is_disturbance(ev)


def is_truck(ev):
    return is_disturbance(ev) and "/truck-" in ev.recording


def earthquake_name(earthquake_id):
    """'Oaxaca 2020' for 2020-06-23-oaxaca-m7.4."""
    parts = earthquake_id.split("-")
    return " ".join(part.capitalize() for part in parts[3:-1]) + f" {parts[0]}"


def files(folder, extension, leave_out=()):
    """(recording, path) for each file with this extension under folder, the recording named by
    its path there, leaving out the folders in leave_out."""
    for path in sorted(glob.glob(os.path.join(folder, "**", "*" + extension), recursive=True)):
        recording = os.path.relpath(path, folder)[:-len(extension)]
        if recording.split(os.sep)[0] not in leave_out:
            yield recording, path


def missing_logs(evidence_dir, replay_dir):
    """Each replay file without an evidence log, and each evidence log without a replay file, one
    sentence each."""
    logs = {recording for recording, _ in files(evidence_dir, ".log", leave_out=(RERUN,))}
    replays = {recording for recording, _ in files(replay_dir, ".hsr")}
    return ([f"{recording} has no evidence log" for recording in sorted(replays - logs)]
            + [f"{recording} has an evidence log but no replay file"
               for recording in sorted(logs - replays)])


def parity(evidences, replays):
    """(problems, numbers): each recording's target lines equal its host replay's; replays is how
    many replay files there are."""
    found, matching = [], 0
    for ev in evidences:
        differences = target_parity.replay_differences(ev.target, [ev.host])
        found += [f"{ev.recording}: {difference}" for difference in differences]
        matching += not differences
    return found, (f"{matching} of {replays} recordings: every trusted-path line matches the host "
                   "replay tool's")


def seconds_before(times):
    low, high = f"{min(times):.1f}", f"{max(times):.1f}"
    return f"{low} s before it" if low == high else f"{low} to {high} s before it"


def check_1(evidences, strong_g):
    """(problems, numbers): each earthquake recording that reaches the strong level confirms its
    trigger before its first STRONG line; the numbers are given for each earthquake."""
    strong = [ev for ev in evidences if is_earthquake(ev) and peak_g(ev) >= strong_g]
    found, before_s = [], {}
    for ev in strong:
        confirmed, first_strong = of_kind(ev.target, "CONFIRMED"), of_kind(ev.target, "STRONG")
        if not first_strong or not confirmed or confirmed[0]["t"] >= first_strong[0]["t"]:
            found.append(f"{ev.recording} reaches the strong level but did not confirm a trigger "
                         "before its first strong sample")
        else:
            before_s[ev.recording] = first_strong[0]["t"] - confirmed[0]["t"]
    each = []
    for earthquake, group in itertools.groupby(sorted(ev.recording for ev in strong),
                                               key=lambda recording: recording.split("/")[0]):
        group = list(group)
        times = [before_s[recording] for recording in group if recording in before_s]
        each.append(f"{earthquake_name(earthquake)}, {len(times)} of {len(group)}"
                    + (f", {seconds_before(times)}" if times else ""))
    return found, (f"{len(before_s)} of {len(strong)} recordings that reach the strong level "
                   "confirmed a trigger before strong shaking"
                   + (": " + "; ".join(each) if each else ""))


def quiet_noise_hours(evidences):
    """The armed device-hours of quiet noise: each quiet-noise replay's time from ARMED to END."""
    return sum(of_kind(ev.target, "END")[0]["t"] - of_kind(ev.target, "ARMED")[0]["t"]
               for ev in evidences if is_quiet_noise(ev)
               and of_kind(ev.target, "END") and of_kind(ev.target, "ARMED")) / 3600


def check_2(evidences):
    """(problems, numbers): enough quiet noise; no confirmed trigger on it or on a door slam or
    footsteps; no action fired on any of them or on a truck; the trucks' confirmed triggers
    counted."""
    quiet = [ev for ev in evidences if is_quiet_noise(ev)]
    disturbances = [ev for ev in evidences if is_disturbance(ev)]
    trucks = [ev for ev in disturbances if is_truck(ev)]
    others = [ev for ev in disturbances if not is_truck(ev)]  # the door slams and footsteps
    found = [f"{ev.recording}: {len(of_kind(ev.target, 'FIRE'))} action(s) fired"
             for ev in quiet + disturbances if of_kind(ev.target, "FIRE")]
    found += [f"{ev.recording}: {len(of_kind(ev.target, 'CONFIRMED'))} confirmed trigger(s)"
              for ev in quiet + others if of_kind(ev.target, "CONFIRMED")]
    hours = quiet_noise_hours(quiet)
    if hours < QUIET_NOISE_HOURS:
        found.append(f"{hours:.1f} armed device-hours of quiet noise, short of the "
                     f"{QUIET_NOISE_HOURS:g} the check needs")
    every = quiet + disturbances
    numbers = (f"{counted(count(quiet + others, 'CONFIRMED'), 'trigger')} confirmed in "
               f"{len(quiet)} recordings of quiet noise ({hours:.1f} armed device-hours) or "
               f"{len(others)} door slams and footsteps, {count(every, 'WITHDRAWN')} triggers "
               f"withdrawn, and {counted(count(every, 'FIRE'), 'action')} fired on any of them or "
               f"on the trucks; the trucks confirmed {count(trucks, 'CONFIRMED')} of their "
               f"{count(trucks, 'TRIGGER')} triggers, a known limit")
    return found, numbers


def firing_latencies_ms(evidences):
    """Each action's decision time in ms: from its sample being due to its FIRE line."""
    return [f.latency_ms for ev in evidences for f in latency.firings(ev.target)]


def check_3(evidences):
    """(problems, numbers): every action within 100 ms of its sample's due time, and every
    replay kept its pace."""
    found, measured = [], []
    for ev in evidences:
        try:
            found += [f"{ev.recording}: {problem}" for problem
                      in latency.problems(latency.firings(ev.target), latency.end_lags(ev.target))]
            measured.append(ev)
        except ValueError as e:
            found.append(f"{ev.recording}: the decision time cannot be measured: {e}")
    all_ms = firing_latencies_ms(measured)
    lags = [lag for ev in measured for lag in latency.end_lags(ev.target)]
    numbers = (f"{len(all_ms)} actions fired a median {statistics.median(all_ms):.1f} ms after "
               f"their sample was due, the slowest {max(all_ms):.1f} ms" if all_ms
               else "no action fired")
    return found, numbers + (f", and every replay ended within {max(lags):.1f} ms of its due time"
                             if lags else "")


def closed_gas(ev):
    return any(line["action"] == "gas" for line in of_kind(ev.target, "FIRE"))


def check_5(evidences, strong_g):
    """(problems, numbers): no gas valve line where the peak stays below the strong level."""
    weak = [ev for ev in evidences if peak_g(ev) < strong_g]
    found = [f"{ev.recording}: the gas valve closed though the peak shaking was "
             f"{peak_g(ev):.3f} g" for ev in weak if closed_gas(ev)]
    return found, (f"the gas valve closed on {sum(1 for ev in evidences if closed_gas(ev))} "
                   f"recordings, {len(found) or 'none'} of the {len(weak)} whose peak stays below "
                   "the strong level")


def rerun_differences(first, rerun):
    """Where a rerun's log differs from the first run's apart from their timestamps, one sentence
    for each process whose lines differ: its first line that does. Each process's lines are
    compared in order, as model/target_parity.py compares them, since the lines of processes
    that run at once may interleave differently from one boot to the next."""
    def text(line):
        return " ".join(f"{key}={value}" for key, value in line.items()
                        if key not in target_parity.TARGET_ONLY)

    def said(line_text):
        return "no line" if line_text is None else repr(line_text)

    found = []
    for process in sorted({line["process"] for line in first + rerun}):
        pairs = itertools.zip_longest(*([text(line) for line in lines if line["process"] == process]
                                        for lines in (first, rerun)))
        for number, (a, b) in enumerate(pairs, 1):
            if a != b:
                found.append(f"{process} line {number} is {said(a)} in the first run, {said(b)} in "
                             "the rerun")
                break
    return found


def check_rerun(evidence_dir, earthquakes):
    """(problems, numbers): each of these earthquake recordings has a log in the rerun folder,
    and each rerun log matches its first run's apart from timestamps."""
    folder = os.path.join(evidence_dir, RERUN)
    reruns = dict(files(folder, ".log"))
    if not reruns:
        shown = os.path.relpath(folder, ROOT)  # no local path in the README
        return [f"no rerun logs in {shown} (scripts/evidence.sh --rerun)"], ""
    found = [f"{recording} has no rerun log" for recording in earthquakes
             if recording not in reruns]
    same = 0
    for recording, path in reruns.items():
        first = os.path.join(evidence_dir, recording + ".log")
        if not os.path.exists(first):
            found.append(f"{recording} was rerun, but its first run's log is missing")
            continue
        differences = rerun_differences(event_log.read(first), event_log.read(path))
        found += [f"{recording}: {difference}" for difference in differences]
        same += not differences
    return found, (f"{same} of {len(earthquakes)} earthquake recordings, replayed twice, log the "
                   "same lines apart from their timestamps")


def readme_block(recordings, results):
    """The README's evidence section, between its markers: one row per check, its numbers, or
    the first problem found."""
    rows = []
    for result in results:
        if result.problems:
            more = f" (and {len(result.problems) - 1} more)" if len(result.problems) > 1 else ""
            outcome = f"Failed: {result.problems[0]}{more}"
        else:
            outcome = result.numbers[:1].upper() + result.numbers[1:]
        rows.append(f"| {result.title} | {outcome} |")
    return "\n".join([
        "<!-- Written by `python3 -I model/evidence.py --readme` from the logs in docs/evidence; "
        "`--check-readme` fails when it differs. Do not edit by hand. -->",
        "",
        f"_{recordings} recordings, each replayed in real time in its own boot of QNX 8.0._",
        "",
        "| Check | Result on QNX 8.0 |",
        "|---|---|",
        *rows])


def strong_level_g():
    """The compiled policy's strong level, from build/host/replay_scan --policy."""
    out = subprocess.run([event_log.REPLAY_SCAN, "--policy"], capture_output=True, text=True,
                         check=True).stdout
    return event_log.parse_line(out.splitlines()[0])["strong_level_g"]


def load(evidence_dir, replay_dir):
    """An Evidence for each log in evidence_dir whose replay file is in replay_dir, with the host
    replay of that file; the rerun's logs are left out, and missing_logs names the rest."""
    found = []
    for recording, path in files(evidence_dir, ".log", leave_out=(RERUN,)):
        replay_file = os.path.join(replay_dir, recording + ".hsr")
        if os.path.exists(replay_file):
            found.append(Evidence(recording, event_log.read(path), event_log.replay(replay_file)))
    return found


def checks(evidence_dir, replay_dir, evidences, strong_g):
    """Each check's Result, in the README's order."""
    found, numbers = parity(evidences, len(list(files(replay_dir, ".hsr"))))
    earthquakes = [ev.recording for ev in evidences if is_earthquake(ev)]
    return [Result("The same lines as the host replay",
                   missing_logs(evidence_dir, replay_dir) + found, numbers),
            Result("Check 1: confirmed before strong shaking", *check_1(evidences, strong_g)),
            Result("Check 2: quiet noise and disturbances", *check_2(evidences)),
            Result("Check 3: decision time", *check_3(evidences)),
            Result("Check 5: no gas valve on weak shaking", *check_5(evidences, strong_g)),
            Result("Repeatable", *check_rerun(evidence_dir, earthquakes))]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("evidence_dir", nargs="?", default=os.path.join(ROOT, "docs", "evidence"))
    parser.add_argument("replay_dir", nargs="?", default=os.path.join(ROOT, "data", "replay"))
    readme = parser.add_mutually_exclusive_group()
    readme.add_argument("--readme", action="store_true", help="write the README's evidence section")
    readme.add_argument("--check-readme", action="store_true",
                        help="fail if the README's evidence section is out of date")
    args = parser.parse_args()
    evidences = load(args.evidence_dir, args.replay_dir)
    if not evidences:
        print(f"FAIL no evidence logs in {args.evidence_dir} with a replay file in "
              f"{args.replay_dir}")
        return 1
    results = checks(args.evidence_dir, args.replay_dir, evidences, strong_level_g())
    for result in results:
        for problem in result.problems:
            print(f"FAIL {result.title}: {problem}")
        if result.numbers:  # a failed check's numbers too, below its problems
            print(f"{'    ' if result.problems else 'ok  '} {result.title}: {result.numbers}")
    failed = any(result.problems for result in results)
    if args.readme or args.check_readme:
        with open(README, encoding="utf-8") as f:
            text = f.read()
        new = common.replace_between(text, README_START, README_END,
                                     readme_block(len(evidences), results))
        if args.readme and new != text:
            common.write_atomically(README, new)
            print("wrote the README's evidence section")
        elif args.check_readme and new != text:
            print("FAIL the README's evidence section is out of date: run "
                  "model/evidence.py --readme")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
