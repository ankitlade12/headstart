"""Pick the P-wave arrival on each recording, independently of Headstart's trigger.

The pick feeds only the time-to-detection metric (P arrival to trigger), so it must not use the
trigger's method (a recursive STA/LTA). It searches a window around the first-P travel time that
the iasp91 Earth model predicts for the earthquake's depth and the device's distance, and places
the arrival at the minimum of the Akaike information criterion (AIC) of the band-passed vertical
axis.

Usage:
  python3 -I model/pick_p.py [--raw data/raw] [--earthquakes model/earthquakes.csv]
                             [EARTHQUAKE_ID ...]
Writes data/raw/<earthquake_id>/picks.csv with times in seconds after the origin:
  device_id,distance_km,predicted_s,pick_s,snr,status
status is "ok" (use it), "low_snr" (no clear arrival; pick_s is blank) or
"no_data" (the search window was not recorded).
"""
import argparse
import os
import sys

import numpy as np
from obspy.geodetics import kilometers2degrees
from obspy.signal.trigger import aic_simple
from obspy.taup import TauPyModel
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402

SEARCH_BEFORE_S = 6.0   # device clocks and catalogue locations put arrivals seconds early
SEARCH_AFTER_S = 4.0
MIN_SEARCH_S = 3.0      # shortest search window worth picking in
SNR_WINDOW_S = 2.0      # amplitude after the pick against the same length before it
MIN_SNR = 3.0
BAND_HZ = (1.0, 7.0)    # below the legacy sensor's 7.8 Hz low-pass
FIELDS = ["device_id", "distance_km", "predicted_s", "pick_s", "snr", "status"]


def predicted_p(model, depth_km, distance_km):
    """The first P arrival, in seconds after the origin, that iasp91 predicts."""
    arrivals = model.get_travel_times(source_depth_in_km=depth_km,
                                      distance_in_degree=kilometers2degrees(distance_km),
                                      phase_list=["p", "P", "Pn"])
    return min(a.time for a in arrivals)


def search_start_s(predicted_s):
    """Where the P search window starts, in seconds after the origin."""
    return predicted_s - SEARCH_BEFORE_S


def rms(a):
    return float(np.sqrt(np.mean(a * a))) if a.size else 0.0


def pick_one(t, vertical, sr, predicted):
    """(pick_s, snr, status) for one recording; t is seconds after the origin."""
    lo = search_start_s(predicted)
    hi = min(predicted + SEARCH_AFTER_S, t[-1] - SNR_WINDOW_S)  # near sensors can stop mid-shaking
    if t[0] > lo - SNR_WINDOW_S or hi - lo < MIN_SEARCH_S:
        return None, None, "no_data"
    pre = t < min(0.0, lo)
    a = vertical - (np.mean(vertical[pre]) if pre.any() else np.mean(vertical[:int(sr)]))
    band = butter(2, BAND_HZ, btype="bandpass", fs=sr, output="sos")
    a = sosfilt(band, a)  # causal, so no filtered energy appears before the arrival
    win = np.flatnonzero((t >= lo) & (t <= hi))
    aic = aic_simple(a[win])
    edge = int(0.5 * sr)  # the AIC is unstable at the ends of its window
    k = win[0] + edge + int(np.argmin(aic[edge:-edge]))
    n = int(SNR_WINDOW_S * sr)
    snr = rms(a[k:k + n]) / max(rms(a[k - n:k]), 1e-9)
    if snr < MIN_SNR:
        return None, snr, "low_snr"
    return float(t[k]), snr, "ok"


def pick_earthquake(eq, raw, model):
    """Picks every recording of one earthquake and writes its picks.csv."""
    folder = os.path.join(raw, eq["earthquake_id"])
    origin = common.origin_unix(eq)
    rows = []
    for dev in common.read_csv(os.path.join(folder, "devices.csv")):
        path = os.path.join(folder, dev["device_id"] + ".csv")
        d = np.genfromtxt(path, delimiter=",", names=True)
        km = float(dev["distance_km"])
        pred = predicted_p(model, float(eq["depth_km"]), km)
        pick, snr, status = pick_one(d["t_unix"] - origin, d[dev["vertical_axis"]],
                                     float(dev["sr"]), pred)
        pick_s = "" if pick is None else f"{pick:.2f}"
        snr_s = "" if snr is None else f"{snr:.1f}"
        rows.append({"device_id": dev["device_id"], "distance_km": dev["distance_km"],
                     "predicted_s": f"{pred:.2f}", "pick_s": pick_s, "snr": snr_s,
                     "status": status})
        print(f"{eq['earthquake_id']} {dev['device_id']:>4} {km:6.1f} km  "
              f"predicted {pred:6.2f}  pick {pick_s or '-':>6}  {status}")
    common.write_atomically(os.path.join(folder, "picks.csv"), common.csv_text(FIELDS, rows))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("earthquake_ids", nargs="*",
                    help="earthquakes to pick (default: every fetched earthquake)")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    ap.add_argument("--raw", default="data/raw")
    args = ap.parse_args()
    model = TauPyModel("iasp91")
    for eq in common.read_csv(args.earthquakes):
        if args.earthquake_ids and eq["earthquake_id"] not in args.earthquake_ids:
            continue
        if not os.path.exists(os.path.join(args.raw, eq["earthquake_id"], "devices.csv")):
            print(f"{eq['earthquake_id']}: not fetched, skipped (run model/fetch_data.py first)")
            continue
        pick_earthquake(eq, args.raw, model)


if __name__ == "__main__":
    main()
