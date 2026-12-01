"""actiond's policy in the host replay (spec: Action policy; ADR-0002, ADR-0003): each action fires
once, at the first forecast whose strong-shaking probability reaches its threshold or the first
sample whose measured shaking reaches its trip level, whichever comes first; on the same sample
the measured shaking counts first. The expected firings are recomputed here from the spec's
formula, the FORECAST lines and the Python reference's measured shaking, independently of the C
policy."""
import glob
import math
import os

import pytest

import event_log
import features
import replay_file

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
EARTHQUAKE_FILES = sorted(glob.glob(os.path.join(ROOT, "data", "replay", "20*", "*.hsr")))
STRONG_G = 0.085
THRESHOLD = {"alarm": 0.30, "elevator": 0.50, "exits": 0.70, "gas": 0.90}
TRIP_G = {"alarm": 0.085, "elevator": 0.085, "exits": 0.085, "gas": 0.15}
NEAR = 1e-3  # a probability this close to a threshold could round either way in float32


def probability(median_g, sigma):
    """1 - Phi((log10 S - median) / sigma), the spec's strong-shaking probability."""
    z = (math.log10(STRONG_G) - math.log10(median_g)) / sigma
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def first_forecast(lines, threshold):
    """(time, ambiguous) of the first forecast whose probability reaches the threshold."""
    for line in lines:
        if line["kind"] == "FORECAST":
            p = probability(line["median_g"], line["sigma"])
            if abs(p - threshold) < NEAR:
                return None, True
            if p >= threshold:
                return line["t"], False
    return None, False


@pytest.mark.parametrize("model", ["compiled", "random"])
@pytest.mark.parametrize("path", EARTHQUAKE_FILES, ids=lambda p: os.path.relpath(p, ROOT))
def test_each_action_fires_once_by_whichever_comes_first(path, model, random_model_file):
    lines = event_log.replay(path, random_model_file[1] if model == "random" else None)
    rec = replay_file.read(path)
    hold = features.hold_mask(len(rec.times), lines)
    measured = features.measured_shaking(rec.samples[:, 1], rec.samples[:, 2], hold,
                                         rec.nominal_rate_hz)
    fired = [line for line in lines if line["kind"] == "FIRE"]
    for action in THRESHOLD:
        mine = [line for line in fired if line["action"] == action]
        assert len(mine) <= 1, f"{action} fired twice"
        trip = features.f32(TRIP_G[action])
        reached = next((i for i, m in enumerate(measured) if m >= trip), None)
        candidates = []
        if reached is not None:
            candidates.append((float(rec.times[reached]), 0, "override"))
        forecast_t, ambiguous = first_forecast(lines, THRESHOLD[action])
        if ambiguous:
            continue
        if forecast_t is not None:
            candidates.append((forecast_t, 1, "forecast"))
        if not candidates:
            assert mine == [], action
            continue
        t, _, cause = min(candidates)  # on the same sample the measured shaking counts first
        assert mine and mine[0]["cause"] == cause and abs(mine[0]["t"] - t) < 1e-3, (
            action, mine, t, cause)
