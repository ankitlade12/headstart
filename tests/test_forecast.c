/* Host tests for the forecast (spec: Detection and forecast; ADR-0003): a median of log10 peak
 * shaking that is linear in the log10 of the window's features, and that window's spread. */
#include <math.h>

#include "check.h"
#include "detectd/forecast.h"

static int near(double got, double want) { return fabs(got - want) < 1e-6; }

/* A model with every coefficient zero, floors 1e-5 and spreads 0.3 + 0.1 w. */
static forecast_model zero_model(void) {
    forecast_model m = {0};
    for (int k = 0; k < FORECAST_FEATURES; k++) m.feature_floor[k] = 1e-5f;
    for (int w = 0; w < FORECAST_WINDOWS; w++) {
        m.window_s[w] = 0.5f * (float)(w + 1);
        m.sigma_log10[w] = 0.3f + 0.1f * (float)w;
    }
    return m;
}

static void the_median_is_linear_in_the_log10_features(void) {
    forecast_model m = zero_model();
    m.coef[1][0] = 0.5f; /* intercept */
    m.coef[1][1] = 1.0f; /* pa_g */
    m.coef[1][3] = 2.0f; /* pd_cm */
    const window_features f = {.pa_g = 0.1f, .pv_cm_s = 3.0f, .pd_cm = 0.01f,
                               .tau_c_s = 1.0f, .cav_cm_s = 7.0f};
    forecast fc = forecast_compute(&m, 1, &f);
    CHECK(near(fc.median_log10_g, 0.5 - 1.0 + 2.0 * -2.0));
    CHECK(near(fc.sigma_log10, 0.4f));
}

static void a_feature_below_its_floor_counts_as_the_floor(void) {
    forecast_model m = zero_model();
    m.coef[0][0] = 0.5f;
    m.coef[0][1] = 1.0f;
    const window_features silent = {0};
    CHECK(near(forecast_compute(&m, 0, &silent).median_log10_g, 0.5 + log10(1e-5f)));
}

static void each_window_uses_its_own_coefficients_and_spread(void) {
    forecast_model m = zero_model();
    m.coef[2][0] = -1.0f;
    m.coef[3][0] = -0.5f;
    const window_features f = {0};
    CHECK(near(forecast_compute(&m, 2, &f).median_log10_g, -1.0));
    CHECK(near(forecast_compute(&m, 3, &f).median_log10_g, -0.5));
    CHECK(near(forecast_compute(&m, 3, &f).sigma_log10, 0.6f));
}

static void the_compiled_model_is_valid_with_the_spec_windows(void) {
    const float want[] = {0.5f, 1.0f, 2.0f, 3.0f};
    CHECK(FORECAST_WINDOWS == 4 && FORECAST_FEATURES == 5);
    CHECK(forecast_model_valid(&FORECAST_MODEL));
    for (int w = 0; w < FORECAST_WINDOWS; w++) CHECK(FORECAST_MODEL.window_s[w] == want[w]);
}

static void a_model_with_a_missing_spread_or_unordered_windows_is_invalid(void) {
    CHECK(forecast_model_valid(&(forecast_model){0}) == false);
    forecast_model m = zero_model();
    CHECK(forecast_model_valid(&m));
    m.sigma_log10[3] = 0.0f; /* what a missing row in the generated initializer would leave */
    CHECK(!forecast_model_valid(&m));
    m = zero_model();
    m.window_s[2] = m.window_s[1];
    CHECK(!forecast_model_valid(&m));
    m = zero_model();
    m.feature_floor[4] = 0.0f;
    CHECK(!forecast_model_valid(&m));
    m = zero_model();
    m.coef[1][2] = NAN;
    CHECK(!forecast_model_valid(&m));
}

int main(void) {
    RUN(the_median_is_linear_in_the_log10_features);
    RUN(a_feature_below_its_floor_counts_as_the_floor);
    RUN(each_window_uses_its_own_coefficients_and_spread);
    RUN(the_compiled_model_is_valid_with_the_spec_windows);
    RUN(a_model_with_a_missing_spread_or_unordered_windows_is_invalid);
    return check_report();
}
