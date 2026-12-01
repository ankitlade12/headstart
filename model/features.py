"""The Python reference for detectd's measured shaking, features and forecast.

It implements, with the same formulas, what src/detectd/shaking.c, features.c and forecast.c do,
so the parity tests (model/tests/test_parity.py) can check the C code sample for sample. Training
reads the features that the C code itself computes (build/host/replay_scan), so this file is the
independent check, not the training path. Standard library only.
"""
import math
import struct

# The feature windows, after the trigger sample (spec: Detection and forecast).
WINDOW_S = (0.5, 1.0, 2.0, 3.0)
# The features of each window, in the order of the forecast's coefficients.
FEATURE_NAMES = ("pa_g", "pv_cm_s", "pd_cm", "tau_c_s", "cav_cm_s")
# A feature below its floor counts as the floor, so its log10 stays finite: about the size of the
# sensor's noise for each one.
FEATURE_FLOOR = (1e-5, 1e-4, 1e-5, 1e-2, 1e-4)

GAL_PER_G = 980.665
HIGHPASS_HZ = 0.075        # before each integration (src/detectd/features.h)
OFFSET_WINDOW_S = 10.0     # the running mean that defines each axis's rest (detector.h)


def f32(x):
    """x rounded to a float32, as the C code stores it."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def lround(x):
    """C's lround: halves round away from zero."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def window_samples(window, rate_hz):
    """How many samples after the trigger sample a feature window completes."""
    return lround(f32(f32(WINDOW_S[window]) * f32(rate_hz)))


class Biquad:
    """A second-order Butterworth section, as src/detectd/filter.c builds and steps it."""

    def __init__(self, corner_hz, rate_hz, highpass):
        k = math.tan(math.pi * corner_hz / rate_hz)
        norm = 1.0 / (1.0 + math.sqrt(2.0) * k + k * k)
        if highpass:
            self.b0, self.b1 = norm, -2.0 * norm
        else:
            self.b0 = k * k * norm
            self.b1 = 2.0 * self.b0
        self.b2 = self.b0
        self.a1 = 2.0 * (k * k - 1.0) * norm
        self.a2 = (1.0 - math.sqrt(2.0) * k + k * k) * norm
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def settle_highpass(self, first_input):
        self.x1 = self.x2 = first_input
        self.y1 = self.y2 = 0.0

    def step(self, x):
        y = (self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2
             - self.a1 * self.y1 - self.a2 * self.y2)
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y


def hold_mask(n, lines):
    """Whether detectd held the resting offsets at each of n samples, from its event lines: from
    each trigger sample until the sample that withdraws it, which moves the offsets again."""
    marks = {e["sample"]: e["kind"] for e in lines if e["kind"] in ("TRIGGER", "WITHDRAWN")}
    hold, holding = [], False
    for i in range(n):
        if marks.get(i) == "TRIGGER":
            holding = True
        elif marks.get(i) == "WITHDRAWN":
            holding = False
        hold.append(holding)
    return hold


def measured_shaking(h1, h2, hold, rate_hz):
    """Measured shaking at each sample, in g (float32), as src/detectd/shaking.c computes it."""
    window = lround(f32(f32(OFFSET_WINDOW_S) * f32(rate_hz)))
    weight = 1.0 / window
    out, offset, seen = [], [0.0, 0.0], 0
    for x1, x2, held in zip(h1, h2, hold):
        h = (float(x1), float(x2))
        if seen == 0:
            offset = list(h)
            seen = 1
            out.append(0.0)
            continue
        out.append(f32(max(abs(h[0] - offset[0]), abs(h[1] - offset[1])) / GAL_PER_G))
        if not held:
            w = max(weight, 1.0 / (seen + 1))
            offset = [offset[k] + w * (h[k] - offset[k]) for k in (0, 1)]
            if seen < window:
                seen += 1
    return out


def vertical_motion(vertical, rate_hz):
    """The high-passed vertical acceleration (gal), velocity (cm/s) and displacement (cm) at every
    sample, as src/detectd/features.c filters and integrates them."""
    dt = 1.0 / f32(rate_hz)
    acc_hp, vel_hp, disp_hp = (Biquad(HIGHPASS_HZ, f32(rate_hz), True) for _ in range(3))
    acc_hp.settle_highpass(vertical[0])
    vel_raw = disp_raw = 0.0
    a_out, v_out, d_out = [], [], []
    for x in vertical:
        a = acc_hp.step(x)
        vel_raw += a * dt
        v = vel_hp.step(vel_raw)
        disp_raw += v * dt
        d = disp_hp.step(disp_raw)
        a_out.append(a)
        v_out.append(v)
        d_out.append(d)
    return a_out, v_out, d_out


def window_features(vertical, measured, start, window, rate_hz):
    """The features of feature window `window` for a trigger at sample `start`."""
    a, v, d = vertical_motion(vertical, rate_hz)
    end = start + window_samples(window, rate_hz) + 1
    dt = 1.0 / f32(rate_hz)
    sum_v2 = sum(x * x for x in v[start:end])
    sum_d2 = sum(x * x for x in d[start:end])
    return {
        "pa_g": max(measured[start:end]),
        "pv_cm_s": max(abs(x) for x in v[start:end]),
        "pd_cm": max(abs(x) for x in d[start:end]),
        "tau_c_s": 2.0 * math.pi * math.sqrt(sum_d2 / sum_v2) if sum_v2 > 0 else 0.0,
        "cav_cm_s": sum(abs(x) * dt for x in a[start:end]),
    }


def forecast(model, window, feats):
    """(median of log10 peak shaking in g, spread) for one window, as src/detectd/forecast.c."""
    coef = [f32(c) for c in model["coef"][window]]
    median = coef[0]
    for k, name in enumerate(FEATURE_NAMES):
        median += coef[1 + k] * math.log10(max(f32(feats[name]), f32(model["feature_floor"][k])))
    return median, f32(model["sigma_log10"][window])
