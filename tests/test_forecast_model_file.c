/* Host tests for the text form of a forecast model (host tools only): what model/export_c.py
 * writes reads back into the same model, and anything else is refused. */
#include <stdio.h>
#include <string.h>

#include "check.h"
#include "tools/forecast_model_file.h"

/* zero_model() in test_forecast.c: every coefficient zero, floors 1e-5, spreads 0.3 + 0.1 w. */
static forecast_model zero_model(void) {
    forecast_model m = {0};
    for (int k = 0; k < FORECAST_FEATURES; k++) m.feature_floor[k] = 1e-5f;
    for (int w = 0; w < FORECAST_WINDOWS; w++) {
        m.window_s[w] = 0.5f * (float)(w + 1);
        m.sigma_log10[w] = 0.3f + 0.1f * (float)w;
    }
    return m;
}

/* The text model/export_c.py writes for zero_model() with coef[2][3] = 0.123456791. */
static const char MODEL_TEXT[] =
    "headstart-forecast-model 1\n"
    "windows 4\n"
    "features 5\n"
    "window_s 0.5 1 1.5 2\n"
    "feature_floor 1e-05 1e-05 1e-05 1e-05 1e-05\n"
    "coef 0 0 0 0 0 0 0\n"
    "coef 1 0 0 0 0 0 0\n"
    "coef 2 0 0 0 0.123456791 0 0\n"
    "coef 3 0 0 0 0 0 0\n"
    "sigma_log10 0.3 0.4 0.5 0.6\n";

static FILE *text_file(const char *text) {
    FILE *f = tmpfile();
    if (f) {
        fputs(text, f);
        rewind(f);
    }
    return f;
}

static void a_model_file_reads_back_into_the_same_model(void) {
    FILE *f = text_file(MODEL_TEXT);
    forecast_model got;
    const char *why = NULL;
    CHECK(f != NULL && forecast_model_read(f, &got, &why));
    forecast_model want = zero_model();
    want.coef[2][3] = 0.123456791f;
    CHECK(memcmp(&got, &want, sizeof got) == 0);
    if (f) fclose(f);
}

static void a_malformed_model_file_is_refused(void) {
    const char *bad[] = {
        "headstart-forecast-model 2\n",                          /* another format version */
        "headstart-forecast-model 1\nwindows 3\n",               /* another shape */
        "headstart-forecast-model 1\nwindows 4\nfeatures 5\n",   /* cut short */
    };
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++) {
        FILE *f = text_file(bad[i]);
        forecast_model m;
        const char *why = NULL;
        CHECK(f != NULL && !forecast_model_read(f, &m, &why) && why != NULL);
        if (f) fclose(f);
    }
    char swapped[sizeof MODEL_TEXT];
    memcpy(swapped, MODEL_TEXT, sizeof MODEL_TEXT);
    char *spread = strstr(swapped, "0.3 0.4");
    if (spread) spread[0] = '-'; /* a negative spread: "-.3" */
    FILE *f = text_file(swapped);
    forecast_model m;
    const char *why = NULL;
    CHECK(f != NULL && !forecast_model_read(f, &m, &why));
    if (f) fclose(f);
    char extra[sizeof MODEL_TEXT + 8];
    snprintf(extra, sizeof extra, "%s1 2\n", MODEL_TEXT); /* numbers after the last line */
    f = text_file(extra);
    CHECK(f != NULL && !forecast_model_read(f, &m, &why));
    if (f) fclose(f);
}

static void an_invalid_model_is_refused(void) {
    char unordered[sizeof MODEL_TEXT];
    memcpy(unordered, MODEL_TEXT, sizeof MODEL_TEXT);
    char *windows = strstr(unordered, "window_s 0.5 1 1.5");
    if (windows) windows[13] = '2'; /* "window_s 0.5 2 1.5 2": not ascending */
    FILE *f = text_file(unordered);
    forecast_model m;
    const char *why = NULL;
    CHECK(windows != NULL && f != NULL && !forecast_model_read(f, &m, &why) && why != NULL);
    if (f) fclose(f);
}

int main(void) {
    RUN(a_model_file_reads_back_into_the_same_model);
    RUN(a_malformed_model_file_is_refused);
    RUN(an_invalid_model_is_refused);
    return check_report();
}
