"""Decision latency on the target (spec: How it works, timing targets; Testing and acceptance
criteria, check 3): for each FIRE line, the time from the sample that fired the action being due to
the line's mono_ns, which log.c stamps as the line is formatted, just before it is written. So the
trusted path's work counts: sensord's timer, the message to detectd, the detector, the message to
actiond and the action policy.

A sample is due at the replay's start plus its replay time t. sensord takes the replay's start
just after it writes the REPLAY line, and t is printed to the millisecond, so the due time is taken
from the REPLAY line's mono_ns plus t, less half a millisecond: each latency is an upper bound.

Usage: python3 -I model/latency.py EVENT_LOG
  EVENT_LOG  the target's event log, as QEMU wrote it (build/qemu/events.log)
Prints each FIRE line's latency, and exits 1 if any reaches 100 ms, or is negative, which would mean
the replay's start is wrong. Standard library only.
"""
import argparse
import dataclasses
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402

LIMIT_MS = 100.0  # the spec's target, from the firing sample to the action's line
T_ROUNDING_NS = 500_000  # t is printed to the millisecond


@dataclasses.dataclass(frozen=True)
class Firing:
    action: str
    t: float           # replay time of the sample that fired the action
    latency_ms: float  # from that sample's due time to the FIRE line


def firings(lines):
    """A Firing for each FIRE line, in order. lines are a target event log, parsed
    (event_log.parse_line); each REPLAY line starts a replay. Raises ValueError for a FIRE line
    with no REPLAY line before it, or a line without mono_ns."""
    start_ns = None  # no later than the replay's start: its REPLAY line's stamp
    found = []
    for line in lines:
        if line["kind"] not in ("REPLAY", "FIRE"):
            continue
        if "mono_ns" not in line:
            raise ValueError(f"the {line['kind']} line at t={line['t']} has no mono_ns: "
                             "this is not the target's event log")
        if line["kind"] == "REPLAY":
            start_ns = line["mono_ns"]
            continue
        if start_ns is None:
            raise ValueError(f"the FIRE line at t={line['t']} has no REPLAY line before it")
        due_ns = start_ns + round(line["t"] * 1e9) - T_ROUNDING_NS
        found.append(Firing(line["action"], line["t"], (line["mono_ns"] - due_ns) / 1e6))
    return found


def problems(found):
    """What is wrong with these firings' latencies, one sentence each; [] if nothing."""
    return ([f"{f.action} at t={f.t:.3f} took {f.latency_ms:.1f} ms, not under {LIMIT_MS:.0f} ms"
             for f in found if f.latency_ms >= LIMIT_MS]
            + [f"{f.action} at t={f.t:.3f} fired {-f.latency_ms:.1f} ms before its sample was due:"
               " the replay's start is wrong" for f in found if f.latency_ms < 0])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    args = parser.parse_args()
    with open(args.event_log, encoding="utf-8") as f:
        try:
            found = firings([event_log.parse_line(line) for line in f if line.strip()])
        except ValueError as e:
            print(f"FAIL the decision latency cannot be measured: {e}")
            return 1
    if not found:
        print("ok   no action fired, so there is no decision latency to measure")
        return 0
    for firing in found:
        print(f"     {firing.action} at t={firing.t:.3f}: {firing.latency_ms:.1f} ms")
    wrong = problems(found)
    for problem in wrong:
        print(f"FAIL {problem}")
    if not wrong:
        slowest = max(found, key=lambda firing: firing.latency_ms)
        print(f"ok   every action fired within {LIMIT_MS:.0f} ms of its sample's due time "
              f"(the slowest: {slowest.action}, {slowest.latency_ms:.1f} ms)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
