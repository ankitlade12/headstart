"""The forecast model: model/forecast_model.json is the one definition; export_c.py writes it as
the C header that detectd compiles and as the text file that host tools load."""
import json
import math
import os

import pytest

import export_c
import features

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
HEADER = os.path.join(ROOT, "include", "generated", "forecast_coeffs.h")
MODEL_JSON = os.path.join(ROOT, "model", "forecast_model.json")


def test_the_committed_header_is_what_export_c_writes_for_the_committed_model():
    """If this fails after training, rerun model/export_c.py and commit both files."""
    model = export_c.read_model(MODEL_JSON)
    with open(HEADER) as f:
        assert f.read() == export_c.header_text(model)


def test_the_stub_forecasts_a_small_fixed_median_with_a_wide_spread():
    stub = export_c.stub_model()
    assert stub["window_s"] == [0.5, 1.0, 2.0, 3.0]
    for coef in stub["coef"]:
        assert coef[0] == pytest.approx(math.log10(0.01)) and not any(coef[1:])
    assert all(s == 1.0 for s in stub["sigma_log10"])


def test_a_model_with_a_wrong_shape_is_refused(tmp_path):
    bad = export_c.stub_model()
    bad["coef"] = bad["coef"][:3]  # three windows of coefficients for four windows
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        export_c.read_model(str(path))


def test_every_number_in_the_model_file_reads_back_as_the_same_float32():
    model = export_c.stub_model()
    model["coef"][2][3] = 0.123456789
    model["sigma_log10"][1] = 1.0 / 3.0
    lines = export_c.model_file_text(model).splitlines()
    assert lines[0] == "headstart-forecast-model 1"
    coef2 = next(line for line in lines if line.startswith("coef 2 ")).split()[2:]
    assert features.f32(float(coef2[3])) == features.f32(0.123456789)
    sigma = next(line for line in lines if line.startswith("sigma_log10 ")).split()[1:]
    assert features.f32(float(sigma[1])) == features.f32(1.0 / 3.0)


def test_a_model_whose_windows_do_not_strictly_ascend_is_refused():
    # detectd refuses such a model at start (forecast_model_valid), so the exporter refuses it
    # first.
    bad = export_c.stub_model()
    bad["window_s"] = [0.5, 1.0, 1.0, 3.0]
    with pytest.raises(ValueError):
        export_c.check_model(bad)
