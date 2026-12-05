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

Usage: python3 -I model/target_parity.py EVENT_LOG REPLAY_FILE
  EVENT_LOG    the target's event log, as QEMU wrote it (build/qemu/events.log)
  REPLAY_FILE  the replay file the target replayed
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
TARGET_ONLY = ("mono_ns",)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    parser.add_argument("replay_file", help="the replay file the target replayed")
    args = parser.parse_args()
    with open(args.event_log, encoding="utf-8") as f:
        target = [event_log.parse_line(line) for line in f if line.strip()]
    host = event_log.replay(args.replay_file)
    found = differences(target, host)
    for difference in found:
        print(f"FAIL {difference}")
    if found:
        return 1
    count = len(trusted_path(target, TARGET_ONLY))
    print(f"ok   the target's {count} trusted-path lines match the host replay of "
          f"{os.path.relpath(args.replay_file)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
