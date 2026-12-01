"""Fit the forecast (spec: Detection and forecast, Training rules; ADR-0003).

For each feature window: ordinary least squares of log10 peak shaking on 1 and the log10 of each
feature (a feature below its floor counts as the floor), over every labelled row of the dataset
that model/make_dataset.py wrote from detectd's own C code. The window's spread is the standard
deviation of its training residuals, with the fitted coefficients' degrees of freedom taken out.

Writes model/forecast_model.json; model/export_c.py then writes the header detectd compiles.
fit() is shared with model/evaluate.py, which leaves one earthquake out at a time.

Usage: uv run python -I model/train_forecast.py [--dataset data/cache/dataset.csv]
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import export_c  # noqa: E402
import features  # noqa: E402
import make_dataset  # noqa: E402


def labelled(row):
    return row.get("peak_g") not in (None, "")


def design_row(row):
    """[1, log10 max(feature, floor) for each feature]."""
    return [1.0] + [math.log10(max(float(row[name]), floor))
                    for name, floor in zip(features.FEATURE_NAMES, features.FEATURE_FLOOR)]


def fit(rows, held_out=None):
    """The forecast model fitted on the labelled rows of every earthquake but the held-out one."""
    train = [r for r in rows if labelled(r) and r["earthquake_id"] != held_out]
    coef, sigma, counts = [], [], []
    for w in features.WINDOW_S:
        in_window = [r for r in train if float(r["window_s"]) == w]
        x = np.array([design_row(r) for r in in_window])
        y = np.array([math.log10(float(r["peak_g"])) for r in in_window])
        if len(y) <= x.shape[1]:
            raise ValueError(f"window {w:g} s has {len(y)} labelled rows: too few to fit")
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        residuals = y - x @ beta
        coef.append([float(b) for b in beta])
        sigma.append(float(math.sqrt(residuals @ residuals / (len(y) - x.shape[1]))))
        counts.append(len(y))
    earthquakes = len({r["earthquake_id"] for r in train})
    recordings = (f"{counts[0]}" if min(counts) == max(counts)
                  else f"{min(counts)} to {max(counts)}")
    model = dict(export_c.stub_model(), coef=coef, sigma_log10=sigma,
                 source=f"trained on {earthquakes} earthquakes, {recordings} labelled recordings "
                        "per window (model/train_forecast.py)")
    export_c.check_model(model)
    return model


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dataset", default=make_dataset.DATASET)
    args = ap.parse_args()
    model = fit(common.read_csv(args.dataset))
    common.write_atomically(export_c.MODEL_JSON, json.dumps(model, indent=2) + "\n")
    print(f"wrote {os.path.relpath(export_c.MODEL_JSON)}: {model['source']}")
    for w, s in zip(model["window_s"], model["sigma_log10"]):
        print(f"  window {w:g} s: spread {s:.3f} log10")


if __name__ == "__main__":
    main()
