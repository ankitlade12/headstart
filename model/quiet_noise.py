"""Fetch quiet noise: hours of legacy-sensor recordings with no catalogued earthquake nearby.

Quiet noise (GLOSSARY) is what the false-trigger test (spec: check 2) replays. For each candidate
hour, the device must have a location valid then and must have recorded at least MIN_MINUTES of
it, and USGS ComCat must list no earthquake of magnitude MIN_MAGNITUDE or more within RADIUS_KM
of the device from LOOKBACK_S before the hour to its end. Candidates are weekday hours from
18:00 UTC, midday in central Mexico (noon in winter, 1 pm in summer time until 2022), when
buildings are busiest, on legacy devices across 2018 to 2022, and are tried in order until
TARGET_HOURS are accepted.

Writes data/raw/quiet/<hour>.csv (t_unix,x,y,z in gal), and model/quiet_hours.csv, every
candidate hour tried, accepted or rejected with the reason. A rerun skips hours already tried.
Recordings: Grillo / OpenEEW, CC BY-SA 4.0.

Usage: uv run python -I model/quiet_noise.py [--raw data/raw] [--hours 15]
"""
import argparse
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import fetch_data  # noqa: E402

TARGET_HOURS = 15  # gaps and each recording's 10 s warm-up leave 10.7 armed device-hours
MIN_MINUTES = 50
MIN_MAGNITUDE = 2.5
RADIUS_KM = 500
LOOKBACK_S = 1800
HOURS_CSV = os.path.join(HERE, "quiet_hours.csv")
FOLDER = "quiet"  # data/raw/quiet/, and data/replay/quiet/ once converted
# Legacy Mexican devices with long metadata coverage (docs/research/openeew-data.md), and dates
# spread over the archive.
DEVICES = ("006", "001", "002", "009", "010", "011", "014", "016", "004", "008", "015", "013")
DATES = ("2018-06-12", "2018-10-16", "2019-03-13", "2019-07-17", "2019-11-19", "2020-02-11",
         "2020-08-18", "2020-11-17", "2021-03-16", "2021-06-15", "2021-10-19", "2022-02-15")
HOUR_UTC = 18
FIELDS = ["recording", "device_id", "start_utc", "status", "reason"]


def candidates():
    """(device, start unix) pairs, each device on a different date first."""
    for shift in range(len(DATES)):
        for k, device in enumerate(DEVICES):
            date = DATES[(k + shift) % len(DATES)]
            start = dt.datetime.fromisoformat(f"{date}T{HOUR_UTC:02d}:00:00+00:00")
            yield device, start.timestamp()


def earthquakes_near(lat, lon, t0, t1):
    """How many ComCat earthquakes of MIN_MAGNITUDE or more lie within RADIUS_KM in [t0, t1]."""
    return len(fetch_data.comcat({
        "format": "csv", "eventtype": "earthquake", "minmagnitude": MIN_MAGNITUDE,
        "latitude": lat, "longitude": lon, "maxradiuskm": RADIUS_KM,
        "starttime": dt.datetime.fromtimestamp(t0, dt.timezone.utc).isoformat()[:19],
        "endtime": dt.datetime.fromtimestamp(t1, dt.timezone.utc).isoformat()[:19]}))


def recording_id(device, t0):
    return f"{device}-{dt.datetime.fromtimestamp(t0, dt.timezone.utc):%Y-%m-%dT%H}"


def accepted_hours():
    """The names of the accepted quiet hours, in the order they were accepted."""
    return [r["recording"] for r in common.read_csv(HOURS_CSV) if r["status"] == "accepted"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--hours", type=int, default=TARGET_HOURS)
    args = ap.parse_args()
    rows = common.read_csv(HOURS_CSV)
    tried = {r["recording"] for r in rows}
    meta = fetch_data.device_metadata("mx")
    for device, t0 in candidates():
        if sum(r["status"] == "accepted" for r in rows) >= args.hours:
            break
        rid = recording_id(device, t0)
        if rid in tried:
            continue
        t1 = t0 + 3600
        status, reason = "rejected", ""
        loc = next((d for d in fetch_data.devices_at(meta, t0) if d["device_id"] == device), None)
        if loc is None:
            reason = "no location valid then"
        elif earthquakes_near(loc["latitude"], loc["longitude"], t0 - LOOKBACK_S, t1):
            reason = f"a catalogued earthquake of M{MIN_MAGNITUDE:g}+ within {RADIUS_KM} km"
        else:
            samples, _ = fetch_data.device_samples("mx", device, t0, t1)
            minutes = 0.0 if not samples else (samples[-1][0] - samples[0][0]) / 60
            if minutes < MIN_MINUTES:
                reason = f"only {minutes:.0f} minutes recorded"
            else:
                status = "accepted"
                os.makedirs(os.path.join(args.raw, FOLDER), exist_ok=True)
                common.write_raw_recording(args.raw, FOLDER, rid, samples)
        rows.append({"recording": rid, "device_id": device,
                     "start_utc": dt.datetime.fromtimestamp(t0, dt.timezone.utc).isoformat(),
                     "status": status, "reason": reason})
        common.write_atomically(HOURS_CSV, common.csv_text(FIELDS, rows))
        print(f"{rid}: {status} {reason}".rstrip())
    print(f"{sum(r['status'] == 'accepted' for r in rows)} quiet hours accepted")


if __name__ == "__main__":
    main()
