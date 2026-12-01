"""Lets the tests import the model/ scripts as modules, and holds the fixtures they share."""
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import export_c  # noqa: E402


def random_model(seed):
    """A forecast model with random coefficients and spreads, so that forecasts vary widely."""
    rnd = random.Random(seed)
    model = export_c.stub_model()
    model["coef"] = [[rnd.uniform(-3, 1)] + [rnd.uniform(-1.5, 1.5) for _ in model["features"]]
                     for _ in model["window_s"]]
    model["sigma_log10"] = [rnd.uniform(0.2, 0.8) for _ in model["window_s"]]
    return model


@pytest.fixture(scope="session")
def random_model_file(tmp_path_factory):
    """(model, path of its text form) for build/host/replay_scan --model."""
    model = random_model(2026)
    path = tmp_path_factory.mktemp("model") / "random.txt"
    path.write_text(export_c.model_file_text(model))
    return model, str(path)
