"""Replay files: what sensord plays (spec: Data, replay file format; ADR-0008).

A replay file holds one recording with every sample exactly as recorded, each with its own time
rebuilt from the device clock, so sensord can play it at the pace it was recorded. Layout, all
little-endian: a fixed 104-byte header, then sample_count rows of four float32 values.

Header:
    offset  size  field
         0     4  magic b"HSR1"
         4     2  format version (1)
         6     2  flags: bit 0 = ends early (it stops before the requested window ends, so its
                  peak shaking may be missing)
         8     4  nominal sample rate, Hz (float32), as the sensor labels it
        12     4  sample count, rows (uint32)
        16     8  time of the first sample, unix seconds (float64)
        24     8  earthquake origin, unix seconds (float64; 0 when there is no earthquake)
        32     4  axis names in stored order, vertical first, NUL-padded (b"xyz\\0")
        36     4  units, NUL-padded (b"gal\\0")
        40    64  recording id, ASCII, NUL-padded (earthquake_id/device_id, quiet/<hour> or
                  synthetic/<name>)

Row:
    offset  size  field
         0     4  time, seconds after the first sample (float32); 0 for the first row, then
                  strictly increasing
         4    12  acceleration, vertical then the two horizontal axes, gal (3 x float32)

Every value is finite. The writer refuses anything else, so readers can trust a file they accept.
"""
import dataclasses
import struct

import numpy as np

MAGIC = b"HSR1"
VERSION = 1
FLAG_ENDS_EARLY = 1
HEADER = struct.Struct("<4sHHfIdd4s4s64s")
HEADER_BYTES = HEADER.size  # 104
ROW_BYTES = 16


@dataclasses.dataclass
class Recording:
    recording_id: str
    nominal_rate_hz: float
    start_unix: float
    origin_unix: float
    axes: str        # three axis names, vertical first
    ends_early: bool
    times: object    # seconds after the first sample, one per row
    samples: object  # rows of (vertical, horizontal, horizontal) in gal


def encode(rec):
    """The bytes of one replay file; raises ValueError on anything a reader could not trust."""
    times = np.asarray(rec.times, dtype="<f4").reshape(-1)
    samples = np.asarray(rec.samples, dtype="<f4").reshape(-1, 3)
    if len(times) != len(samples) or len(times) == 0:
        raise ValueError(f"{rec.recording_id}: needs one time per sample, and samples")
    if not (np.all(np.isfinite(times)) and np.all(np.isfinite(samples))):
        raise ValueError(f"{rec.recording_id}: non-finite time or sample")
    if times[0] != 0.0 or np.any(np.diff(times) <= 0.0):
        raise ValueError(f"{rec.recording_id}: times must start at 0 and strictly increase")
    if not rec.nominal_rate_hz > 0 or len(rec.axes) != 3:
        raise ValueError(f"{rec.recording_id}: bad sample rate or axes")
    rid = rec.recording_id.encode("ascii")
    if len(rid) > 63:
        raise ValueError(f"{rec.recording_id}: id longer than 63 bytes")
    header = HEADER.pack(MAGIC, VERSION, FLAG_ENDS_EARLY if rec.ends_early else 0,
                         rec.nominal_rate_hz, len(times), rec.start_unix, rec.origin_unix,
                         rec.axes.encode("ascii"), b"gal", rid)
    return header + np.column_stack([times, samples]).astype("<f4").tobytes()


def decode(data):
    """One recording from the bytes of a replay file; raises ValueError if they are not a
    version 1 replay file this code would write."""
    if len(data) < HEADER_BYTES:
        raise ValueError("too short for a replay header")
    magic, version, flags, rate, count, start, origin, axes, units, rid = HEADER.unpack_from(data)
    if magic != MAGIC or version != VERSION or units.rstrip(b"\0") != b"gal":
        raise ValueError("not a version 1 replay file in gal")
    if len(data) != HEADER_BYTES + count * ROW_BYTES:
        raise ValueError("the file's length does not match its sample count")
    rows = np.frombuffer(data, dtype="<f4", offset=HEADER_BYTES).reshape(count, 4)
    rec = Recording(recording_id=rid.rstrip(b"\0").decode("ascii"),
                    nominal_rate_hz=float(np.float32(rate)), start_unix=start,
                    origin_unix=origin, axes=axes.rstrip(b"\0").decode("ascii"),
                    ends_early=bool(flags & FLAG_ENDS_EARLY), times=rows[:, 0],
                    samples=rows[:, 1:])
    encode(rec)  # the same checks the writer makes
    return rec


def read(path):
    """One recording from a replay file on disk."""
    with open(path, "rb") as f:
        return decode(f.read())
