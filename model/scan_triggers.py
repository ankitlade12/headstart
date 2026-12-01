"""Run the C trigger over every replay file and score it against the P-wave picks.

Uses build/host/replay_scan (make tools) on the replay files (model/convert.py), so the scores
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
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import convert  # noqa: E402
import event_log  # noqa: E402
import pick_p  # noqa: E402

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
    """The trigger's event lines for one replay file, as (name, seconds after the origin)."""
    return [(e["kind"], e["after_origin_s"]) for e in event_log.replay(path)
            if e["kind"] in ("ARMED", "TRIGGER", "CONFIRMED", "WITHDRAWN")]


def summarise(lines, window_s):
    """One recording's TriggerSummary, given where its P search window starts."""
    s, pending = TriggerSummary(), None
    for name, t in lines:
        if name == "ARMED":
            s.before_window_s = max(0.0, window_s - t)
        elif name == "TRIGGER":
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


@dataclasses.dataclass
class PickScores:
    """How the confirmed triggers fall against the clear P-wave picks: the spec's detection rate
    and time to detection."""
    picked: int            # recordings with a clear pick
    caught: int            # first confirmed trigger within CAUGHT_S of the pick
    early: int
    late: int
    missed: int            # no confirmed trigger at or after the P search window
    delays_s: list         # time to detection of each caught recording, seconds after the pick
    before_window_on: int  # triggers, and confirmed ones, before the P search windows
    before_window_confirmed: int
    before_window_hours: float

    @property
    def median_s(self):
        return statistics.median(self.delays_s) if self.delays_s else None

    @property
    def within_half_s(self):
        return sum(1 for d in self.delays_s if abs(d) <= 0.5)


def score_against_picks(results):
    """The PickScores of every (pick, TriggerSummary) that scan_earthquake returned."""
    picked = [(float(p["pick_s"]), s) for p, s in results if p["status"] == "ok"]
    delays = [s.on_s - pick for pick, s in picked if s.on_s is not None]
    return PickScores(
        picked=len(picked), caught=sum(1 for d in delays if abs(d) <= CAUGHT_S),
        early=sum(1 for d in delays if d < -CAUGHT_S),
        late=sum(1 for d in delays if d > CAUGHT_S), missed=len(picked) - len(delays),
        delays_s=[d for d in delays if abs(d) <= CAUGHT_S],
        before_window_on=sum(s.before_window_on for _, s in results),
        before_window_confirmed=sum(s.before_window_confirmed for _, s in results),
        before_window_hours=sum(s.before_window_s for _, s in results) / 3600)


def scan_all(earthquakes, raw):
    """scan_earthquake over every earthquake whose P-wave picks exist."""
    results = []
    for eq in earthquakes:
        if os.path.exists(os.path.join(raw, eq["earthquake_id"], "picks.csv")):
            results += scan_earthquake(eq, raw)
    return results


def report(results):
    """Prints where the confirmed triggers fall against the picks, and the triggers before the
    P search windows."""
    d = score_against_picks(results)
    print(f"recordings with a clear P-wave pick: {d.picked}")
    print(f"  caught (confirmed trigger within {CAUGHT_S:g} s of the pick): {d.caught} "
          f"({d.caught / max(d.picked, 1):.0%})")
    if d.delays_s:
        print(f"    time to detection: median {d.median_s:+.2f} s, range "
              f"{min(d.delays_s):+.2f} to {max(d.delays_s):+.2f} s, within 0.5 s: "
              f"{d.within_half_s}")
    print(f"  early (more than {CAUGHT_S:g} s before the pick): {d.early}")
    print(f"  late (more than {CAUGHT_S:g} s after the pick): {d.late}")
    print(f"  missed (no confirmed trigger): {d.missed}")
    print(f"before the P search windows: {d.before_window_on} triggers, "
          f"{d.before_window_confirmed} confirmed, in {d.before_window_hours:.1f} "
          "armed device-hours")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    args = ap.parse_args()
    report(scan_all(common.read_csv(args.earthquakes), args.raw))


if __name__ == "__main__":
    main()
