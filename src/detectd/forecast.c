#include "detectd/forecast.h"

#include <math.h>

_Static_assert(FORECAST_COEFFS_VERSION == 1,
               "forecast_coeffs.h is another format version: regenerate it with model/export_c.py");
_Static_assert(FORECAST_WINDOWS == FEATURE_WINDOWS, "the model has one row per feature window");
_Static_assert(FORECAST_FEATURES == 5, "the forecast reads the five features of window_features");

const forecast_model FORECAST_MODEL = FORECAST_MODEL_INIT;

static bool positive(float x) { return isfinite(x) && x > 0.0f; }

bool forecast_model_valid(const forecast_model *m) {
    for (int w = 0; w < FORECAST_WINDOWS; w++) {
        if (!positive(m->window_s[w]) || !positive(m->sigma_log10[w])) return false;
        if (w > 0 && !(m->window_s[w] > m->window_s[w - 1])) return false;
        for (int k = 0; k <= FORECAST_FEATURES; k++)
            if (!isfinite(m->coef[w][k])) return false;
    }
    for (int k = 0; k < FORECAST_FEATURES; k++)
        if (!positive(m->feature_floor[k])) return false;
    return true;
}

forecast forecast_compute(const forecast_model *m, int window, const window_features *f) {
    const float x[FORECAST_FEATURES] = {f->pa_g, f->pv_cm_s, f->pd_cm, f->tau_c_s, f->cav_cm_s};
    double median = m->coef[window][0];
    for (int k = 0; k < FORECAST_FEATURES; k++)
        median += m->coef[window][1 + k] * log10(fmax(x[k], m->feature_floor[k]));
    return (forecast){.median_log10_g = (float)median, .sigma_log10 = m->sigma_log10[window]};
}
