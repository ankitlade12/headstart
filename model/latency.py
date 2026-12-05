"""Decision latency on the target (spec: How it works, timing targets; Testing and acceptance
criteria, check 3): for each FIRE line, the time from the sample that fired the action being due to
the line's mono_ns, which log.c stamps as the line is formatted, just before it is written. So the
trusted path's work counts: sensord's timer, the message to detectd, the detector, the message to
actiond and the action policy.

A sample is due at the replay's start plus its replay time t. The REPLAY line gives the start as
start_ns, and a REPLAY line a restarted sensord writes gives the same one. t is printed to the
millisecond, so the due time is taken as start_ns plus t less half a millisecond: each latency is
an upper bound.

Each replay's END line is checked the same way, from the due time of its last row: a replay that
keeps its pace ends within milliseconds of it. One that fell behind (the host slept, and the
guest's clock jumped on wake, so every sample left fell due at once) is reported as such, rather
than as slow actions.

Usage: python3 -I model/latency.py EVENT_LOG
  EVENT_LOG  the target's event log, as QEMU wrote it (build/qemu/events.log)
Prints each FIRE line's latency, and exits 1 if any reaches 100 ms or is negative, which would mean
the replay's start is wrong, or if a replay fell behind. Standard library only.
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
    (event_log.parse_line); each REPLAY line gives the replay's start. Raises ValueError for a
    FIRE line with no REPLAY line before it, or a line without the target's times."""
    start_ns = None
    found = []
    for line in lines:
        if line["kind"] not in ("REPLAY", "FIRE"):
            continue
        times = ("start_ns", "mono_ns") if line["kind"] == "REPLAY" else ("mono_ns",)
        missing = [key for key in times if key not in line]
        if missing:
            raise ValueError(f"the {line['kind']} line at t={line['t']} has no "
                             f"{' or '.join(missing)}: this is not the target's event log")
        if line["kind"] == "REPLAY":
            start_ns = line["start_ns"]
            continue
        if start_ns is None:
            raise ValueError(f"the FIRE line at t={line['t']} has no REPLAY line before it")
        due_ns = start_ns + round(line["t"] * 1e9) - T_ROUNDING_NS
        found.append(Firing(line["action"], line["t"], (line["mono_ns"] - due_ns) / 1e6))
    return found


def end_lags(lines):
    """For each replay's END line, how long after its last row was due it was written, in ms."""
    start_ns, lags = None, []
    for line in lines:
        if line["kind"] == "REPLAY":
            start_ns = line.get("start_ns")
        elif line["kind"] == "END" and start_ns is not None and "mono_ns" in line:
            due_ns = start_ns + round(line["t"] * 1e9) - T_ROUNDING_NS
            lags.append((line["mono_ns"] - due_ns) / 1e6)
    return lags


def problems(found, lags):
    """What is wrong with these firings' latencies and the replays' pace, one sentence each; []
    if nothing."""
    behind = [lag for lag in lags if lag >= LIMIT_MS]
    if behind:  # the actions' latencies say nothing about the trusted path then
        return [f"a replay fell behind: its END came {lag / 1e3:.1f} s after it was due, so the "
                "guest stalled (did the host sleep?)" for lag in behind]
    return ([f"{f.action} at t={f.t:.3f} took {f.latency_ms:.1f} ms, not under {LIMIT_MS:.0f} ms"
             for f in found if f.latency_ms >= LIMIT_MS]
            + [f"{f.action} at t={f.t:.3f} fired {-f.latency_ms:.1f} ms before its sample was due:"
               " the replay's start is wrong" for f in found if f.latency_ms < 0])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    args = parser.parse_args()
    lines = event_log.read(args.event_log)
    try:
        found = firings(lines)
    except ValueError as e:
        print(f"FAIL the decision latency cannot be measured: {e}")
        return 1
    for firing in found:
        print(f"     {firing.action} at t={firing.t:.3f}: {firing.latency_ms:.1f} ms")
    lags = end_lags(lines)
    wrong = problems(found, lags)
    for problem in wrong:
        print(f"FAIL {problem}")
    if wrong:
        return 1
    if lags:
        print(f"ok   every replay kept its pace: each END within {max(lags):.1f} ms of its due time")
    if not found:
        print("ok   no action fired, so there is no decision latency to measure")
    else:
        slowest = max(found, key=lambda firing: firing.latency_ms)
        print(f"ok   every action fired within {LIMIT_MS:.0f} ms of its sample's due time "
              f"(the slowest: {slowest.action}, {slowest.latency_ms:.1f} ms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
