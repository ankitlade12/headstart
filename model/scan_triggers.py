"""Run the C trigger over every replay file and score it against the P-wave picks.

Uses build/host/trigger_scan (make tools) on the replay files (model/convert.py), so the scores
come from the same trigger, on the same samples, that detectd sees (ADR-0003, ADR-0008). Writes
data/raw/<earthquake_id>/triggers.csv, one TriggerSummary per recording (seconds after the
origin), and prints, for the recordings with a clear P-wave pick, where the first confirmed
trigger at or after the P search window falls:
  - caught: within CAUGHT_S of the pick (the spec's detection rate);
  - early or late: further from the pick than that, before it or after it;
  - missed: no confirmed trigger.
It also counts the triggers before each recording's P search window, which starts where
model/pick_p.py starts it, so a device clock a few seconds early does not count a P wave there.

Usage: uv run python -I model/scan_triggers.py [--raw data/raw]
                                               [--earthquakes model/earthquakes.csv]
"""
import argparse
import dataclasses
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import convert  # noqa: E402
import pick_p  # noqa: E402

SCAN = os.path.join(HERE, "..", "build", "host", "trigger_scan")
CAUGHT_S = 2.0  # a confirmed trigger this close to the pick caught the P wave


@dataclasses.dataclass
class TriggerSummary:
    on_s: object = None         # the first confirmed trigger at or after the P search window
    confirmed_s: object = None
    withdrawn: int = 0
    before_window_on: int = 0   # triggers before the P search window
    before_window_confirmed: int = 0
    before_window_s: float = 0.0  # armed seconds before the P search window


def scan(path):
    """The trigger's lines for one replay file, as (name, seconds after the origin)."""
    out = subprocess.run([SCAN, path], capture_output=True, text=True, check=True).stdout
    return [(name, float(t)) for name, t in (line.split() for line in out.splitlines())]


def summarise(lines, window_s):
    """One recording's TriggerSummary, given where its P search window starts."""
    s, pending = TriggerSummary(), None
    for name, t in lines:
        if name == "ARMED":
            s.before_window_s = max(0.0, window_s - t)
        elif name == "ON":
            pending = t
            s.before_window_on += t < window_s
        elif name == "WITHDRAWN":
            s.withdrawn += 1
        elif name == "CONFIRMED":
            if pending < window_s:
                s.before_window_confirmed += 1
            elif s.on_s is None:
                s.on_s, s.confirmed_s = pending, t
    return s


def replay_path(recording_id):
    for root in convert.REPLAY_ROOTS:
        path = convert.replay_path(root, recording_id)
        if os.path.exists(path):
            return path
    return None


def scan_earthquake(eq, raw):
    """Scans one earthquake's replay files, writes its triggers.csv, returns (pick, summary)
    for each recording that has a replay file."""
    folder = os.path.join(raw, eq["earthquake_id"])
    results = []
    for pick in common.read_csv(os.path.join(folder, "picks.csv")):
        path = replay_path(f"{eq['earthquake_id']}/{pick['device_id']}")
        if path is None:
            continue  # the converter skipped it: it starts too late
        window_s = pick_p.search_start_s(float(pick["predicted_s"]))
        results.append((pick, summarise(scan(path), window_s)))
    fields = ["device_id"] + [f.name for f in dataclasses.fields(TriggerSummary)]
    rows = [{"device_id": p["device_id"], **dataclasses.asdict(s)} for p, s in results]
    common.write_atomically(os.path.join(folder, "triggers.csv"), common.csv_text(fields, rows))
    return results


def report(results):
    """Prints where the confirmed triggers fall against the picks, and the triggers before the
    P search windows."""
    picked = [(float(p["pick_s"]), s) for p, s in results if p["status"] == "ok"]
    delays = [s.on_s - pick for pick, s in picked if s.on_s is not None]
    caught = [d for d in delays if abs(d) <= CAUGHT_S]
    share = len(caught) / max(len(picked), 1)
    print(f"recordings with a clear P-wave pick: {len(picked)}")
    print(f"  caught (confirmed trigger within {CAUGHT_S:g} s of the pick): {len(caught)} "
          f"({share:.0%})")
    if caught:
        print(f"    time to detection: median {statistics.median(caught):+.2f} s, range "
              f"{min(caught):+.2f} to {max(caught):+.2f} s, within 0.5 s: "
              f"{sum(1 for d in caught if abs(d) <= 0.5)}")
    print(f"  early (more than {CAUGHT_S:g} s before the pick): "
          f"{sum(1 for d in delays if d < -CAUGHT_S)}")
    print(f"  late (more than {CAUGHT_S:g} s after the pick): "
          f"{sum(1 for d in delays if d > CAUGHT_S)}")
    print(f"  missed (no confirmed trigger): {len(picked) - len(delays)}")
    hours = sum(s.before_window_s for _, s in results) / 3600
    print(f"before the P search windows: {sum(s.before_window_on for _, s in results)} triggers, "
          f"{sum(s.before_window_confirmed for _, s in results)} confirmed, in {hours:.1f} "
          "armed device-hours")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    args = ap.parse_args()
    if not os.access(SCAN, os.X_OK):
        raise SystemExit(f"{SCAN} is missing: run `make tools` first")
    results = []
    for eq in common.read_csv(args.earthquakes):
        if os.path.exists(os.path.join(args.raw, eq["earthquake_id"], "picks.csv")):
            results += scan_earthquake(eq, args.raw)
    report(results)


if __name__ == "__main__":
    main()
