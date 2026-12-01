"""Convert fetched recordings into replay files for sensord (ADR-0008; spec: Data).

Every sample is kept exactly as recorded, at its own time rebuilt from the device clock
(fetch_data.py), with the vertical axis first. Nothing is resampled: interpolating these
31.25 Hz recordings, whose energy reaches the sensor's 7.8 Hz low-pass, cut their peaks by up to
40%. A gap longer than MAX_GAP_S splits a recording, and the replay keeps the stretch that holds
the earthquake's origin (or else the first one after it). A replay must start at least
MIN_LEAD_S before the origin, so the trigger has warmed up before any wave can arrive; shorter
ones are skipped. A replay that stops more than END_MARGIN_S before the fetched window ends is
flagged as ending early, because its peak shaking may be missing.

The M7 earthquakes (the demo and the evidence run) go to data/replay/, which is committed under
CC BY-SA 4.0 (data/LICENSE); the others are for training only and go to data/cache/replay/, which
stays local.

Usage: uv run python -I model/convert.py [--raw data/raw] [--earthquakes model/earthquakes.csv]
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import fetch_data  # noqa: E402
import replay_file  # noqa: E402

NOMINAL_RATE_HZ = 31.25  # the legacy sensors (ADR-0008)
MAX_GAP_S = 0.5          # a longer gap splits the recording: nothing may be invented across it
MIN_LEAD_S = 20.0        # the trigger's 10 s warm-up plus a margin, before the origin
END_MARGIN_S = 5.0       # stopping this much before the fetched window ends counts as early
PUBLISHED_ROOT = "data/replay"
TRAINING_ROOT = "data/cache/replay"
REPLAY_ROOTS = (PUBLISHED_ROOT, TRAINING_ROOT)
PUBLISHED_MIN_MAGNITUDE = 7.0


def in_time_order(t_unix, values):
    """The samples sorted by time, a repeated time keeping its first sample."""
    t = np.asarray(t_unix, dtype=float)
    v = np.asarray(values, dtype=float).reshape(-1, 3)
    order = np.argsort(t, kind="stable")
    t, v = t[order], v[order]
    keep = np.concatenate([[True], np.diff(t) > 0])
    return t[keep], v[keep]


def stretches(t):
    """(start, end) indices of each stretch without a gap longer than MAX_GAP_S, in order."""
    breaks = np.flatnonzero(np.diff(t) > MAX_GAP_S) + 1
    return list(zip(np.concatenate([[0], breaks]), np.concatenate([breaks, [len(t)]])))


def stretch_holding(t, origin):
    """(start, end) indices of the stretch without a long gap that holds the origin, or else
    the first one that starts after it, or else the last one."""
    spans = stretches(t)
    return next(((s, e) for s, e in spans if t[e - 1] >= origin), spans[-1])


def to_replay(recording_id, t_unix, values, origin_unix, axes):
    """A Recording with every kept sample as recorded, or None if it starts too late."""
    t, v = in_time_order(t_unix, values)
    s, e = stretch_holding(t, origin_unix)
    t, v = t[s:e], v[s:e]
    if t[0] > origin_unix - MIN_LEAD_S:
        return None
    return replay_file.Recording(
        recording_id=recording_id, nominal_rate_hz=NOMINAL_RATE_HZ, start_unix=float(t[0]),
        origin_unix=origin_unix, axes=axes,
        ends_early=bool(t[-1] < origin_unix + fetch_data.POST_S - END_MARGIN_S),
        times=t - t[0], samples=v)


def to_quiet_replay(recording_id, t_unix, values, axes):
    """A Recording of quiet noise (no earthquake): the longest stretch without a long gap, every
    sample as recorded."""
    t, v = in_time_order(t_unix, values)
    s, e = max(stretches(t), key=lambda span: span[1] - span[0])
    t, v = t[s:e], v[s:e]
    return replay_file.Recording(
        recording_id=recording_id, nominal_rate_hz=NOMINAL_RATE_HZ, start_unix=float(t[0]),
        origin_unix=0.0, axes=axes, ends_early=False, times=t - t[0], samples=v)


def convert_recording(eq, dev, raw):
    """One fetched recording as a Recording, or None if it starts too late."""
    d = common.read_raw_recording(raw, eq["earthquake_id"], dev["device_id"])
    axes = dev["vertical_axis"] + "".join(dev["horizontal_axes"].split())
    return to_replay(f"{eq['earthquake_id']}/{dev['device_id']}", d["t_unix"],
                     np.column_stack([d[a] for a in axes]), common.origin_unix(eq), axes)


def replay_path(root, recording_id):
    return os.path.join(root, recording_id + ".hsr")


def write_replay(root, rec):
    """Writes a Recording as its replay file under root; returns the path."""
    path = replay_path(root, rec.recording_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    common.write_atomically(path, replay_file.encode(rec))
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    args = ap.parse_args()
    written = skipped = early = published = 0
    for eq in common.read_csv(args.earthquakes):
        listing = os.path.join(args.raw, eq["earthquake_id"], "devices.csv")
        if not os.path.exists(listing):
            continue
        root = (PUBLISHED_ROOT if float(eq["magnitude"]) >= PUBLISHED_MIN_MAGNITUDE
                else TRAINING_ROOT)
        for dev in common.read_csv(listing):
            rec = convert_recording(eq, dev, args.raw)
            if rec is None:
                skipped += 1
                print(f"skipped {eq['earthquake_id']}/{dev['device_id']}: it starts less than "
                      f"{MIN_LEAD_S:g} s before the origin")
                continue
            write_replay(root, rec)
            written += 1
            early += rec.ends_early
            published += root == PUBLISHED_ROOT
    print(f"wrote {written} replay files ({published} to {PUBLISHED_ROOT}); {early} end early; "
          f"skipped {skipped}")


if __name__ == "__main__":
    main()
