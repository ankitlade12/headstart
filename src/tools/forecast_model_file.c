#include "tools/forecast_model_file.h"

#include <math.h>
#include <string.h>

/* Reads the next word and checks it is `word`. */
static bool expect_word(FILE *f, const char *word) {
    char got[32];
    return fscanf(f, "%31s", got) == 1 && strcmp(got, word) == 0;
}

/* Reads `word` followed by an integer that must equal `value`. */
static bool expect_count(FILE *f, const char *word, int value) {
    int got;
    return expect_word(f, word) && fscanf(f, "%d", &got) == 1 && got == value;
}

/* Reads n finite floats. */
static bool read_floats(FILE *f, float *out, int n) {
    for (int i = 0; i < n; i++)
        if (fscanf(f, "%f", &out[i]) != 1 || !isfinite(out[i])) return false;
    return true;
}

bool forecast_model_read(FILE *f, forecast_model *m, const char **why) {
    *m = (forecast_model){0};
    if (!expect_count(f, "headstart-forecast-model", 1)) {
        *why = "not a version 1 forecast model";
        return false;
    }
    bool ok = expect_count(f, "windows", FORECAST_WINDOWS) &&
              expect_count(f, "features", FORECAST_FEATURES) && expect_word(f, "window_s") &&
              read_floats(f, m->window_s, FORECAST_WINDOWS) && expect_word(f, "feature_floor") &&
              read_floats(f, m->feature_floor, FORECAST_FEATURES);
    for (int w = 0; ok && w < FORECAST_WINDOWS; w++)
        ok = expect_count(f, "coef", w) && read_floats(f, m->coef[w], 1 + FORECAST_FEATURES);
    ok = ok && expect_word(f, "sigma_log10") && read_floats(f, m->sigma_log10, FORECAST_WINDOWS);
    char trailing[2];
    if (!ok || fscanf(f, "%1s", trailing) != EOF) {
        *why = "the model is not the shape this build compiles, or it is cut short or padded";
        return false;
    }
    if (!forecast_model_valid(m)) {
        *why = "windows must be positive and ascending, and spreads and floors positive";
        return false;
    }
    return true;
}
