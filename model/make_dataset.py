"""Build the forecast's dataset from detectd's own C code (spec: Data, pipeline step 4; ADR-0003).

For every replay file of every earthquake in model/earthquakes.csv (the M7 ones in data/replay/,
the moderate ones in data/cache/replay/), build/host/replay_scan replays it through detectd's
detector. From its event lines this takes the first confirmed trigger, each feature window's
features, and the label: the peak measured shaking from the trigger sample on (the PEAK line's
event_peak_g). A recording that stops early, during its shaking or after it, keeps its features
but has no label, because its peak shaking may be missing. A recording with no confirmed trigger
gives no rows.

Writes data/cache/dataset.csv: one row per recording and feature window, with its earthquake for
the earthquake-level split.

Usage: uv run python -I model/make_dataset.py [--earthquakes model/earthquakes.csv]
                                              [--out data/cache/dataset.csv]
"""
import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import convert  # noqa: E402
import event_log  # noqa: E402
import features  # noqa: E402
import replay_file  # noqa: E402

DATASET = os.path.join("data", "cache", "dataset.csv")
FIELDS = (["earthquake_id", "recording_id", "window_s"] + list(features.FEATURE_NAMES)
          + ["peak_g", "ends_early"])


def recording_rows(path, earthquake):
    """The dataset rows of one replay file: one per completed feature window of its first
    confirmed trigger."""
    lines = event_log.replay(path)
    if event_log.first(lines, "CONFIRMED", key="t") is None:
        return []
    ends_early = replay_file.read(path).ends_early
    peak_g = None if ends_early else event_log.first(lines, "PEAK", key="event_peak_g")
    common_fields = {"earthquake_id": earthquake["earthquake_id"],
                     "recording_id": lines[0]["recording"], "peak_g": peak_g,
                     "ends_early": ends_early}
    return [dict(common_fields, window_s=line["window"],
                 **{name: line[name] for name in features.FEATURE_NAMES})
            for line in lines if line["kind"] == "FEATURES"]


def replay_files(earthquake_id):
    """The replay files of one earthquake, wherever model/convert.py put them."""
    return sorted(p for root in convert.REPLAY_ROOTS
                  for p in glob.glob(os.path.join(root, earthquake_id, "*.hsr")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    ap.add_argument("--out", default=DATASET)
    args = ap.parse_args()
    rows, recordings = [], 0
    for eq in common.read_csv(args.earthquakes):
        for path in replay_files(eq["earthquake_id"]):
            recordings += 1
            rows += recording_rows(path, eq)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    common.write_atomically(args.out, common.csv_text(FIELDS, rows))
    confirmed = {r["recording_id"] for r in rows}
    labelled = {r["recording_id"] for r in rows if r["peak_g"] is not None}
    print(f"wrote {args.out}: {recordings} recordings, {len(confirmed)} with a confirmed trigger, "
          f"{len(labelled)} of them labelled, from {len({r['earthquake_id'] for r in rows})} "
          "earthquakes")


if __name__ == "__main__":
    main()
