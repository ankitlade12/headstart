"""The target's event lines against the host replay of the same replay file (spec: Dashboard;
ADR-0005).

On QNX, sensord, detectd and actiond write, for the trusted path, the lines that
build/host/replay_scan writes for the same replay file, each with the guest's mono_ns added. This
compares the two, process by process: each process's lines on the target must be the host
replay's lines for that process, in the same order, with the same text and numbers equal to within
a relative 1e-4, since the target's compiler may round a float differently in its last digit.
Lines of different processes are not compared by their order: the processes run at once on two
CPUs, so sensord's END, written as soon as its last sample is sent, can come before that sample's
detectd and actiond lines.

Usage: python3 -I model/target_parity.py EVENT_LOG REPLAY_FILE...
  EVENT_LOG    the target's event log, as QEMU wrote it (build/qemu/events.log)
  REPLAY_FILE  each replay file the target replayed in that boot, in order; each replay must start
               with a RESET line, as run_demo's do
Exits 1 if the lines differ. Standard library only.
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402

# The trusted path's lines: what sensord, detectd and actiond write on the target. The host replay
# also writes FEATURES, PEAK and POLICY, which only training and the dashboard's scan source read.
TRUSTED_PATH_KINDS = ("REPLAY", "FAULT", "END", "ARMED", "TRIGGER", "CONFIRMED", "WITHDRAWN",
                      "FORECAST", "STRONG", "FIRE")
REL_TOL = 1e-4
TARGET_ONLY = ("mono_ns", "start_ns")
HOST_ONLY = ("after_origin_s",)


def trusted_path(lines, leave_out):
    """The trusted path's lines, without the fields the other side does not write."""
    return [{key: value for key, value in line.items() if key not in leave_out}
            for line in lines if line["kind"] in TRUSTED_PATH_KINDS]


def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return (isinstance(a, (int, float)) and isinstance(b, (int, float))
                and math.isclose(a, b, rel_tol=REL_TOL))
    return a == b


def describe(line):
    fields = " ".join(f"{key}={value}" for key, value in line.items()
                      if key not in ("t", "process", "kind"))
    return f"t={line['t']:.3f} {line['process']} {line['kind']} {fields}".rstrip()


def process_differences(process, target, host):
    """How one process's lines on the target differ from the host replay's."""
    found = []
    for i, (on_target, on_host) in enumerate(zip(target, host)):
        if on_target["t"] != on_host["t"] or on_target.keys() != on_host.keys():
            found.append(f"{process} line {i + 1}: the target wrote `{describe(on_target)}`, "
                         f"the host replay `{describe(on_host)}`")
            continue
        for key in on_host:
            if not same(on_target[key], on_host[key]):
                found.append(f"{process} line {i + 1}, {on_host['kind']} {key}: the target wrote "
                             f"{on_target[key]}, the host replay {on_host[key]}")
    for line in host[len(target):]:
        found.append(f"missing on the target: `{describe(line)}`")
    for line in target[len(host):]:
        found.append(f"on the target only: `{describe(line)}`")
    return found


def differences(target, host):
    """The ways the target's lines differ from the host replay's, one sentence each; [] if none.
    target and host are parsed event lines (event_log.parse_line)."""
    target = trusted_path(target, TARGET_ONLY)
    host = trusted_path(host, HOST_ONLY)
    processes = sorted({line["process"] for line in target + host})
    return [difference for process in processes
            for difference in process_differences(
                process, [line for line in target if line["process"] == process],
                [line for line in host if line["process"] == process])]


def replays(lines):
    """The lines before the first replay, and each replay's lines. A REPLAY line with a new
    start_ns starts a replay; one with the replay's own start_ns is a restarted sensord resuming
    it, and stays in it."""
    before, segments, start_ns = [], [], None
    for line in lines:
        if line["kind"] == "REPLAY" and line.get("start_ns") != start_ns:
            start_ns = line.get("start_ns")
            segments.append([])
        (segments[-1] if segments else before).append(line)
    return before, segments


def reset_after_end(lines):
    """Whether these lines, the boot's start or the replay before, end with a RESET after their
    END line, if they hold one."""
    kinds = [line["kind"] for line in lines]
    end = len(kinds) - 1 - kinds[::-1].index("END") if "END" in kinds else -1
    return "RESET" in kinds[end + 1:]


def replay_differences(target, hosts):
    """How a boot's event log of several replays differs from the host replays of the same replay
    files, in order, one sentence each; [] if not at all. Each replay must start with a RESET
    line after the replay before it ended, since run_demo resets before each replay (ADR-0004)."""
    before, segments = replays(target)
    found = []
    if len(segments) != len(hosts):
        found.append(f"{len(hosts)} replays were asked for, and the log holds {len(segments)}")
    previous = before
    for i, (segment, host) in enumerate(zip(segments, hosts), start=1):
        if not reset_after_end(previous):
            found.append(f"replay {i} has no RESET line before it")
        found += [f"replay {i}: {difference}" for difference in differences(segment, host)]
        previous = segment
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    parser.add_argument("replay_files", nargs="+", metavar="replay_file",
                        help="each replay file the target replayed, in order")
    args = parser.parse_args()
    target = event_log.read(args.event_log)
    found = replay_differences(target, [event_log.replay(path) for path in args.replay_files])
    for difference in found:
        print(f"FAIL {difference}")
    if found:
        return 1
    count = len(trusted_path(target, TARGET_ONLY))
    files = ", ".join(os.path.relpath(path) for path in args.replay_files)
    print(f"ok   the target's {count} trusted-path lines match the host replays of {files}, "
          "each replay after a RESET")
    return 0


if __name__ == "__main__":
    sys.exit(main())
