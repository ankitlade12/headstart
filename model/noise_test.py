"""The false-trigger test on the host (spec: check 2): replay every quiet-noise recording and every
synthetic disturbance through detectd's C detector (build/host/replay_scan), and count what fires.

Prints, for the quiet noise, the armed device-hours and the confirmed triggers per device-hour,
with every trigger and withdrawn trigger counted too; and for each disturbance, its triggers,
whether one was confirmed, the actions fired, and whether its measured shaking reached the
strong level. Check 2's targets: no confirmed trigger on quiet noise, door slams or footsteps,
and no action fired on any disturbance; the synthetic trucks' confirmed triggers are a known
limit, reported.

Usage: uv run python -I model/noise_test.py [--replay data/replay]
"""
import argparse
import dataclasses
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402


@dataclasses.dataclass
class Tally:
    """What the trigger did on one recording with no earthquake in it."""
    recording: str
    armed_s: float
    triggers: int
    confirmed: int
    withdrawn: int
    fired: int    # actions fired, by the forecast or the override
    strong: bool


def tally(path):
    """The Tally of one replay file of quiet noise or of a disturbance."""
    lines = event_log.replay(path)
    count = {kind: sum(e["kind"] == kind for e in lines)
             for kind in ("TRIGGER", "CONFIRMED", "WITHDRAWN", "FIRE", "STRONG")}
    armed_at = event_log.first(lines, "ARMED", key="t")
    end_at = event_log.first(lines, "END", key="t")
    return Tally(recording=lines[0]["recording"],
                 armed_s=0.0 if armed_at is None else end_at - armed_at,
                 triggers=count["TRIGGER"], confirmed=count["CONFIRMED"],
                 withdrawn=count["WITHDRAWN"], fired=count["FIRE"], strong=count["STRONG"] > 0)


def run(replay_root):
    """(quiet-noise tallies, disturbance tallies) for every committed replay file of each."""
    def replay_files(folder):
        return sorted(glob.glob(os.path.join(replay_root, folder, "*.hsr")))
    return ([tally(p) for p in replay_files("quiet")],
            [tally(p) for p in replay_files("synthetic")])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replay", default="data/replay")
    args = ap.parse_args()
    quiet, synthetic = run(args.replay)
    hours = sum(r.armed_s for r in quiet) / 3600
    confirmed = sum(r.confirmed for r in quiet)
    print(f"quiet noise: {len(quiet)} recordings, {hours:.1f} armed device-hours")
    print(f"  confirmed triggers {confirmed} ({confirmed / max(hours, 1e-9):.2f} per "
          f"device-hour); all triggers {sum(r.triggers for r in quiet)}, withdrawn "
          f"{sum(r.withdrawn for r in quiet)}")
    for r in quiet:
        if r.triggers or r.fired or r.strong:
            print(f"  {r.recording}: triggers {r.triggers}, confirmed {r.confirmed}, "
                  f"actions fired {r.fired}, strong {r.strong}")
    print("synthetic disturbances (labelled synthetic):")
    for r in synthetic:
        print(f"  {r.recording:32s} triggers {r.triggers}, confirmed {r.confirmed}, "
              f"withdrawn {r.withdrawn}, actions fired {r.fired}, "
              f"strong shaking {'yes' if r.strong else 'no'}")
    trucks = [r for r in synthetic if "/truck-" in r.recording]
    others = [r for r in synthetic if r not in trucks]
    print(f"check 2: confirmed triggers on quiet noise, door slams and footsteps "
          f"{confirmed + sum(r.confirmed for r in others)} (target 0); actions fired on "
          f"disturbances {sum(r.fired for r in synthetic)} (target 0); trucks confirmed "
          f"{sum(r.confirmed for r in trucks)} of {len(trucks)} (known limit, reported)")


if __name__ == "__main__":
    main()
