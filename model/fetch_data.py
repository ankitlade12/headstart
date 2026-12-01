"""Download OpenEEW recordings around each earthquake in a catalogue (stdlib only, no AWS account).

Usage:
  python3 -I model/fetch_data.py [--earthquakes model/earthquakes.csv] [--out data/raw]
                                 [--nearest 40] [--pre 60] [--post 240] [--force]
                                 [EARTHQUAKE_ID ...]

For each earthquake, devices are taken nearest first from the country's devices.jsonl, using
the rows whose location is valid at the origin; offline devices are skipped. Writes:
  OUT/<earthquake_id>/<device_id>.csv   t_unix,x,y,z (acceleration in gal, as recorded)
  OUT/<earthquake_id>/devices.csv       one row per recording: distance, axes, sample rate
devices.csv is written last, so an earthquake that has one is complete and a rerun skips it
(--force refetches).

The catalogue's origins, epicentres and depths are USGS ComCat values, queried by usgs_id.
The download logic is the tested fetch_window.py from docs/research/openeew-data.md.
Recordings: Grillo / OpenEEW, CC BY-SA 4.0.
"""
import argparse
import csv
import datetime as dt
import http.client
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402

BUCKET = "https://grillo-openeew.s3.amazonaws.com/"
COMCAT = "https://earthquake.usgs.gov/fdsnws/event/1/query"
ATTEMPTS = 5  # a long run makes ~1000 requests; S3 resets the odd connection
PRE_S, POST_S = 60.0, 240.0  # the window fetched around each origin


def get(key):
    """One object from the OpenEEW bucket; None if it does not exist."""
    return get_url(BUCKET + key)


def get_url(url):
    """Anonymous HTTPS GET; None if the resource does not exist. Retries transient failures."""
    req = urllib.request.Request(url, headers={"User-Agent": "headstart-fetch"})
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:  # before URLError, which it subclasses
            if e.code in (403, 404):
                return None
            if e.code < 500 or attempt == ATTEMPTS - 1:
                raise
        except (urllib.error.URLError, http.client.HTTPException, OSError):
            if attempt == ATTEMPTS - 1:
                raise
        time.sleep(2 ** attempt)


def comcat(query):
    """The rows USGS ComCat lists for a query (a dict of its parameters, format csv)."""
    body = get_url(f"{COMCAT}?{urllib.parse.urlencode(query)}")
    if body is None:
        raise SystemExit("USGS ComCat did not answer")
    return list(csv.DictReader(io.StringIO(body)))


def devices_at(meta, t):
    """The device metadata rows whose location is valid at unix time t."""
    return [d for d in meta if d["effective_from"] <= t <= d["effective_to"]]


def km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def bucket_keys(country, dev, t0, t1):
    """One key per 5-minute file overlapping [t0, t1]; files are keyed by cloud_t."""
    b = dt.datetime.fromtimestamp(t0, dt.timezone.utc).replace(second=0, microsecond=0)
    b -= dt.timedelta(minutes=b.minute % 5)
    while b.timestamp() <= t1:
        yield (f"records/country_code={country}/device_id={dev}/year={b:%Y}/month={b:%m}/"
               f"day={b:%d}/hour={b:%H}/{b:%M}.jsonl")
        b += dt.timedelta(minutes=5)


def device_samples(country, device_id, t0, t1):
    """(samples, sample rate) for one device in [t0, t1]; (None, None) if it was offline."""
    recs = []
    # +2 s: a row's cloud_t trails its samples
    for key in bucket_keys(country, device_id, t0, t1 + 2):
        body = get(key)
        if body:
            recs += [json.loads(line) for line in body.splitlines() if line.strip()]
    if not recs:
        return None, None
    # The order of rows within a file is not guaranteed.
    recs.sort(key=lambda r: (r["cloud_t"], r.get("device_t", 0)))
    if all("device_t" in r for r in recs):  # device clock shifted onto the cloud clock
        lags = sorted(r["cloud_t"] - r["device_t"] for r in recs)
        off = lags[len(lags) // 2]
        def ref(r):
            return r["device_t"] + off
    else:
        def ref(r):
            return r["cloud_t"]
    samples = []
    for r in recs:  # per-sample time: ref_t - (n-1-i)/sr (openeew-python record.get_sample_t)
        m = len(r["x"])
        for i in range(m):
            ts = ref(r) - (m - 1 - i) / r["sr"]
            if t0 <= ts <= t1:
                samples.append((ts, r["x"][i], r["y"][i], r["z"][i]))
    samples.sort()
    return samples, recs[0]["sr"]


def device_metadata(country):
    """Every device row OpenEEW publishes for a country, with locations and axis roles."""
    listing = get(f"devices/country_code={country}/devices.jsonl")
    if listing is None:  # ESP32-only countries (pr, nz) publish no device metadata
        raise SystemExit(f"OpenEEW has no devices.jsonl for country '{country}', so its "
                         "devices cannot be located; only countries with device metadata "
                         "(mx, cl, cr) can be fetched")
    return [json.loads(line) for line in listing.splitlines() if line.strip()]


def fetch_earthquake(eq, out, nearest, pre, post, max_km=None, meta=None):
    """Fetch the nearest recordings of one earthquake; max_km skips farther devices. Pass the
    country's device metadata as meta to avoid downloading it again."""
    t = common.origin_unix(eq)
    t0, t1 = t - pre, t + post
    lat, lon = float(eq["lat"]), float(eq["lon"])
    country = eq["country"]
    if meta is None:
        meta = device_metadata(country)
    at_origin = devices_at(meta, t)
    at_origin.sort(key=lambda d: km(lat, lon, d["latitude"], d["longitude"]))
    if max_km is not None:
        at_origin = [d for d in at_origin if km(lat, lon, d["latitude"], d["longitude"]) <= max_km]
    folder = os.path.join(out, eq["earthquake_id"])
    os.makedirs(folder, exist_ok=True)
    rows = []
    for d in at_origin:
        samples, sr = device_samples(country, d["device_id"], t0, t1)
        if samples is None:
            continue  # device offline at that time: try the next nearest
        common.write_raw_recording(out, eq["earthquake_id"], d["device_id"], samples)
        dist = km(lat, lon, d["latitude"], d["longitude"])
        rows.append({"device_id": d["device_id"], "distance_km": f"{dist:.1f}",
                     "vertical_axis": d["vertical_axis"],
                     "horizontal_axes": " ".join(d["horizontal_axes"]), "sr": sr,
                     "samples": len(samples)})
        print(f"{eq['earthquake_id']} {d['device_id']} {dist:6.1f} km "
              f"vertical={d['vertical_axis']} sr={sr} samples={len(samples)}")
        if len(rows) == nearest:
            break
    fields = ["device_id", "distance_km", "vertical_axis", "horizontal_axes", "sr", "samples"]
    common.write_atomically(os.path.join(folder, "devices.csv"), common.csv_text(fields, rows))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("earthquake_ids", nargs="*",
                    help="earthquakes to fetch (default: all in the catalogue)")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--nearest", type=int, default=40,
                    help="most recordings to keep per earthquake")
    ap.add_argument("--pre", type=float, default=PRE_S, help="seconds before the origin")
    ap.add_argument("--post", type=float, default=POST_S, help="seconds after the origin")
    ap.add_argument("--force", action="store_true",
                    help="refetch earthquakes that are already complete")
    ap.add_argument("--max-km", type=float, default=None, help="skip devices farther than this")
    args = ap.parse_args()
    earthquakes = common.read_csv(args.earthquakes)
    unknown = set(args.earthquake_ids) - {e["earthquake_id"] for e in earthquakes}
    if unknown:
        ap.error(f"not in {args.earthquakes}: {', '.join(sorted(unknown))}")
    for eq in earthquakes:
        if args.earthquake_ids and eq["earthquake_id"] not in args.earthquake_ids:
            continue
        if not args.force and os.path.exists(
                os.path.join(args.out, eq["earthquake_id"], "devices.csv")):
            print(f"{eq['earthquake_id']}: complete, skipped")
            continue
        fetch_earthquake(eq, args.out, args.nearest, args.pre, args.post, args.max_km)


if __name__ == "__main__":
    main()
