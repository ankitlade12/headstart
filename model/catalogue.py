"""Add the moderate earthquakes that the legacy OpenEEW sensors recorded to the catalogue.

ADR-0003: the forecast trains on M5 to M6.9 Mexican earthquakes as well as the three M7 ones.
This queries USGS ComCat for M5 to M6.9 earthquakes in the legacy network's region while the
archive was recording, keeps those with a legacy device online within --max-km of the
epicentre, fetches their recordings, picks their P waves, and adds each earthquake with at least
one clear pick to model/earthquakes.csv. The rest go to model/earthquakes_dropped.csv with the
reason. Earthquakes already in either file are skipped, so a rerun resumes where it stopped.

Usage: uv run python -I model/catalogue.py [--max-km 200] [--nearest 10] [--raw data/raw]
"""
import argparse
import csv
import io
import os
import re
import sys
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import fetch_data  # noqa: E402
import pick_p  # noqa: E402

COMCAT = "https://earthquake.usgs.gov/fdsnws/event/1/query"
QUERY = {
    "format": "csv", "eventtype": "earthquake", "orderby": "time-asc",
    "starttime": "2017-12-01", "endtime": "2022-06-16",  # while the legacy archive recorded
    "minmagnitude": 5.0, "maxmagnitude": 6.99,
    "minlatitude": 13, "maxlatitude": 21, "minlongitude": -106, "maxlongitude": -92,
}
FIELDS = ["earthquake_id", "usgs_id", "country", "origin_utc", "lat", "lon", "depth_km",
          "magnitude"]


def comcat_earthquakes():
    """The candidate earthquakes from USGS ComCat, oldest first."""
    body = fetch_data.get_url(f"{COMCAT}?{urllib.parse.urlencode(QUERY)}")
    if body is None:
        raise SystemExit("USGS ComCat returned no catalogue")
    return list(csv.DictReader(io.StringIO(body)))


def append_row(path, fields, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(row)


def place_slug(place):
    """'8 km SE of José María Morelos, Mexico' -> 'jose-maria-morelos'."""
    name = place.split(",")[0].split(" of ", 1)[-1]
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def make_earthquake_id(row, taken):
    slug = place_slug(row["place"]) or row["id"]
    earthquake_id = f"{row['time'][:10]}-{slug}-m{float(row['mag']):.1f}"
    return earthquake_id if earthquake_id not in taken else f"{earthquake_id}-{row['id']}"


def ok_picks(raw, earthquake_id):
    rows = common.read_csv(os.path.join(raw, earthquake_id, "picks.csv"))
    return len(rows), sum(1 for r in rows if r["status"] == "ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-km", type=float, default=200.0, help="farthest device to use")
    ap.add_argument("--nearest", type=int, default=10, help="most recordings per earthquake")
    ap.add_argument("--raw", default="data/raw")
    args = ap.parse_args()
    catalogue_csv = os.path.join(HERE, "earthquakes.csv")
    dropped_csv = os.path.join(HERE, "earthquakes_dropped.csv")
    known = common.read_csv(catalogue_csv) + common.read_csv(dropped_csv)
    seen = {r["usgs_id"] for r in known}
    taken = {r["earthquake_id"] for r in known}
    devices = fetch_data.device_metadata("mx")
    model = pick_p.TauPyModel("iasp91")
    added = dropped = 0
    for row in comcat_earthquakes():
        if row["id"] in seen:
            continue
        eq = {"earthquake_id": make_earthquake_id(row, taken), "usgs_id": row["id"],
              "country": "mx", "origin_utc": row["time"], "lat": row["latitude"],
              "lon": row["longitude"], "depth_km": row["depth"] or "10",
              "magnitude": f"{float(row['mag']):.1f}"}
        taken.add(eq["earthquake_id"])
        t = common.origin_unix(eq)
        online = [fetch_data.km(float(eq["lat"]), float(eq["lon"]), d["latitude"], d["longitude"])
                  for d in devices if d["effective_from"] <= t <= d["effective_to"]]
        if not online or min(online) > args.max_km:
            reason = f"no legacy device online within {args.max_km:g} km"
        else:
            fetch_data.fetch_earthquake(eq, args.raw, args.nearest, fetch_data.PRE_S,
                                        fetch_data.POST_S, args.max_km, meta=devices)
            pick_p.pick_earthquake(eq, args.raw, model)
            recordings, ok = ok_picks(args.raw, eq["earthquake_id"])
            if ok:
                append_row(catalogue_csv, FIELDS, eq)
                added += 1
                continue
            reason = ("no device within range had data" if recordings == 0
                      else "no recording with a clear P-wave pick")
        append_row(dropped_csv, FIELDS + ["reason"], {**eq, "reason": reason})
        dropped += 1
    print(f"added {added} earthquakes, dropped {dropped}; "
          f"catalogue now holds {len(common.read_csv(catalogue_csv))}")


if __name__ == "__main__":
    main()
