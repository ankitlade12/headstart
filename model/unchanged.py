"""The trusted path's timing under a load, against baseline runs without it (spec: ticket 13,
"actiond's timing is unchanged while statusd is busy or dead"). For each run: its slowest action,
from the firing sample's due time to the FIRE line (model/latency.py), and its replays' largest END
lag, how late the last row went out. A run under load is unchanged if both are within 5 ms of the
largest seen in the baseline runs: about the timer jitter the emulator shows on its own.

Usage: python3 -I model/unchanged.py --baseline LOG... --loaded LOG...
  each LOG a target event log of one boot (build/qemu/events-*.log)
Exits 1 if a loaded run changed. Standard library only.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402
import latency  # noqa: E402

TOLERANCE_MS = 5.0


def slowest(lines):
    """(action, latency_ms) of a run's slowest action, or None if no action fired."""
    found = latency.firings(lines)
    return max(((f.action, f.latency_ms) for f in found), key=lambda pair: pair[1], default=None)


def largest_end_lag(lines):
    return max(latency.end_lags(lines), default=0.0)


def problems(baseline, loaded):
    """How the loaded runs' timing changed from the baseline runs', one sentence each; [] if it
    did not. baseline and loaded are lists of runs, each a list of parsed event lines."""
    base_action = max((slowest(run)[1] for run in baseline if slowest(run)), default=0.0)
    base_lag = max(largest_end_lag(run) for run in baseline)
    found = []
    for i, run in enumerate(loaded, start=1):
        worst = slowest(run)
        if worst and worst[1] > base_action + TOLERANCE_MS:
            found.append(f"loaded run {i}: {worst[0]} took {worst[1]:.1f} ms, against at most "
                         f"{base_action:.1f} ms in the baseline runs")
        lag = largest_end_lag(run)
        if lag > base_lag + TOLERANCE_MS:
            found.append(f"loaded run {i}: a replay's END came {lag:.1f} ms after it was due, "
                         f"against at most {base_lag:.1f} ms in the baseline runs")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--baseline", nargs="+", required=True, help="logs of runs without load")
    parser.add_argument("--loaded", nargs="+", required=True, help="logs of runs under load")
    args = parser.parse_args()
    baseline = [event_log.read(path) for path in args.baseline]
    loaded = [event_log.read(path) for path in args.loaded]
    for name, runs, paths in (("baseline", baseline, args.baseline),
                              ("loaded", loaded, args.loaded)):
        for run, path in zip(runs, paths):
            worst = slowest(run)
            action = f"{worst[0]} {worst[1]:.1f} ms" if worst else "no action fired"
            print(f"     {name} {os.path.basename(path)}: slowest {action}, "
                  f"END lag {largest_end_lag(run):.1f} ms")
    found = problems(baseline, loaded)
    for problem in found:
        print(f"FAIL {problem}")
    if not found:
        print(f"ok   the trusted path's timing is unchanged under load: within {TOLERANCE_MS:.0f} ms "
              "of the baseline runs")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
