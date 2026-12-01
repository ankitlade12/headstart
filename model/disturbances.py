"""Quiet noise and synthetic disturbances as replay files, for the false-trigger test.

Quiet noise: each hour model/quiet_noise.py accepted becomes data/replay/quiet/<hour>.hsr, every
sample as recorded (the legacy sensors: x is vertical).

Disturbances (spec: Data): each is SECONDS of a real quiet-noise recording with a synthetic
signal added from START_S on, after the trigger's warm-up. The quiet noise stays real, so the
trigger meets real sensor noise; the signal is synthetic, so the file sits in
data/replay/synthetic/ and its recording id says synthetic. Each states its peak, the largest
vertical acceleration of the signal; the horizontal axes carry a fixed share of it.

- door slam: a 0.15 s burst of a 5 Hz tone, horizontal at half the vertical peak
- truck: 2 to 7 Hz rumble that builds over 5 s, holds for 5 s and fades over 5 s, horizontal at
  0.7 of the vertical peak
- footsteps: 30 s of short pulses at 1.8 steps per second, horizontal at 0.3 of the vertical

Usage: uv run python -I model/disturbances.py [--raw data/raw] [--out data/replay]
"""
import argparse
import dataclasses
import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import convert  # noqa: E402
import quiet_noise  # noqa: E402
import replay_file  # noqa: E402

AXES = "xyz"       # the legacy sensors: x is vertical
SECONDS = 120.0
START_S = 60.0


def slam(t, rng):
    """A 0.15 s Hann-windowed 5 Hz burst."""
    s = np.zeros_like(t)
    on = (t >= 0) & (t < 0.15)
    s[on] = np.sin(np.pi * t[on] / 0.15) ** 2 * np.sin(2 * np.pi * 5.0 * t[on])
    return s


def truck(t, rng):
    """2 to 7 Hz rumble under a 5 s rise, 5 s hold and 5 s fade."""
    rate = 1.0 / np.median(np.diff(t))
    noise = sosfilt(butter(4, (2.0, 7.0), btype="bandpass", fs=rate, output="sos"),
                    rng.standard_normal(len(t)))
    envelope = np.clip(np.minimum(t / 5.0, (15.0 - t) / 5.0), 0.0, 1.0)
    return noise * np.sin(np.pi / 2 * envelope) ** 2


def footsteps(t, rng):
    """Short pulses at 1.8 steps per second for 30 s."""
    s = np.zeros_like(t)
    for step in np.arange(0.0, 30.0, 1.0 / 1.8):
        near = (t >= step) & (t < step + 0.06)
        s[near] = np.sin(np.pi * (t[near] - step) / 0.06)
    return s


@dataclasses.dataclass(frozen=True)
class Disturbance:
    name: str
    shape: object            # shape(t, rng): the signal over t, seconds from its start
    peak_gal: float          # the largest vertical acceleration of the signal
    horizontal_share: float  # each horizontal axis's peak, as a share of peak_gal

    def signal(self, t, rng):
        """The signal on one axis, scaled so that its largest absolute value is 1."""
        s = self.shape(t, rng)
        peak = np.max(np.abs(s))
        return s / peak if peak > 0 else s


DISTURBANCES = (
    Disturbance("door-slam-10gal", slam, 10.0, 0.5),
    Disturbance("door-slam-40gal", slam, 40.0, 0.5),
    Disturbance("door-slam-100gal", slam, 100.0, 0.5),
    Disturbance("truck-2gal", truck, 2.0, 0.7),
    Disturbance("truck-5gal", truck, 5.0, 0.7),
    Disturbance("truck-10gal", truck, 10.0, 0.7),
    Disturbance("footsteps-2gal", footsteps, 2.0, 0.3),
)


def add_disturbance(d, quiet, rng):
    """The first SECONDS of a quiet-noise Recording with disturbance d added from START_S on."""
    keep = quiet.times < SECONDS
    times = quiet.times[keep]
    samples = np.asarray(quiet.samples[keep], dtype=float).copy()
    rel = times.astype(float) - START_S
    samples[:, 0] += d.signal(rel, rng) * d.peak_gal
    for k in (1, 2):
        samples[:, k] += d.signal(rel, rng) * d.peak_gal * d.horizontal_share
    return replay_file.Recording(
        recording_id=f"synthetic/{d.name}", nominal_rate_hz=quiet.nominal_rate_hz,
        start_unix=quiet.start_unix, origin_unix=0.0, axes=quiet.axes, ends_early=False,
        times=times, samples=samples)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--out", default="data/replay")
    args = ap.parse_args()
    hours = quiet_noise.accepted_hours()
    if not hours:
        raise SystemExit("no quiet hours: run model/quiet_noise.py first")
    quiet = []
    for hour in hours:
        d = common.read_raw_recording(args.raw, quiet_noise.FOLDER, hour)
        rec = convert.to_quiet_replay(f"{quiet_noise.FOLDER}/{hour}", d["t_unix"],
                                      np.column_stack([d[a] for a in AXES]), AXES)
        convert.write_replay(args.out, rec)
        quiet.append(rec)
    hours_recorded = sum(float(r.times[-1]) for r in quiet) / 3600
    print(f"wrote {len(quiet)} quiet replay files, {hours_recorded:.1f} hours")
    rng = np.random.default_rng(2026)
    for k, d in enumerate(DISTURBANCES):
        rec = add_disturbance(d, quiet[k % len(quiet)], rng)
        convert.write_replay(args.out, rec)
        print(f"wrote {rec.recording_id} on {quiet[k % len(quiet)].recording_id}")


if __name__ == "__main__":
    main()
