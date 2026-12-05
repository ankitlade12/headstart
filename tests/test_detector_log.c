/* Host tests for detectd's event lines (spec: Dashboard): the exact text the target and the host
 * replay write for one sample's detector output. */
#include <stdio.h>
#include <string.h>

#include "check.h"
#include "detectd/detector_log.h"
#include "lines.h"
#include "noise.h"

#define RATE_HZ 31.25f
#define STRONG_LEVEL_G 0.085f

static detector d; /* fresh, so not yet armed: its 10 s warm-up has not passed */

static void a_trigger_names_its_sample(void) {
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_LEVEL_G));
    detector_log dl = {0};
    const detector_output out = {.trigger = TRIGGER_ON, .window = -1};
    lines_clear();
    detector_log_sample(&dl, lines_capture, 68.540, 2060, &d, &out);
    CHECK(strcmp(lines_written, "t=68.540    detectd  TRIGGER    sample=2060\n") == 0);
}

static void a_completed_window_writes_its_forecast_and_the_host_its_features_first(void) {
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_LEVEL_G));
    const detector_output out = {
        .trigger = TRIGGER_CONFIRMED,
        .window = 0, /* the 0.5 s window */
        .features = {.pa_g = 0.01f, .pv_cm_s = 0.2f, .pd_cm = 0.03f, .tau_c_s = 1.5f,
                     .cav_cm_s = 4.0f},
        .forecast = {.median_log10_g = -1.0f, .sigma_log10 = 0.5f},
    };
    detector_log target = {.with_features = false}, host = {.with_features = true};
    lines_clear();
    detector_log_sample(&target, lines_capture, 69.052, 2076, &d, &out);
    CHECK(strcmp(lines_written,
                 "t=69.052    detectd  CONFIRMED  sample=2076\n"
                 "t=69.052    detectd  FORECAST   window=0.5 median_g=0.1 sigma=0.5\n") == 0);
    lines_clear();
    detector_log_sample(&host, lines_capture, 69.052, 2076, &d, &out);
    CHECK(strcmp(lines_written,
                 "t=69.052    detectd  CONFIRMED  sample=2076\n"
                 "t=69.052    detectd  FEATURES   window=0.5 sample=2076 pa_g=0.01 pv_cm_s=0.2 "
                 "pd_cm=0.03 tau_c_s=1.5 cav_cm_s=4\n"
                 "t=69.052    detectd  FORECAST   window=0.5 median_g=0.1 sigma=0.5\n") == 0);
}

static void strong_shaking_names_its_measured_shaking_and_sample(void) {
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_LEVEL_G));
    detector_log dl = {0};
    const detector_output out = {.window = -1, .measured_g = 0.100219f, .strong = true};
    lines_clear();
    detector_log_sample(&dl, lines_capture, 80.796, 2429, &d, &out);
    CHECK(strcmp(lines_written, "t=80.796    detectd  STRONG     measured_g=0.100219 sample=2429\n")
          == 0);
}

static void armed_is_written_once_when_the_ten_second_warm_up_ends(void) {
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_LEVEL_G));
    detector_log dl = {0};
    seed_noise(7);
    lines_clear();
    for (long i = 0; i < 20 * (long)RATE_HZ; i++) { /* 20 s of quiet noise, a few gal */
        const float sample[3] = {2.0f * noise(), 2.0f * noise(), 2.0f * noise()};
        detector_output out = detector_push(&d, sample);
        detector_log_sample(&dl, lines_capture, i / RATE_HZ, i, &d, &out);
    }
    double armed_t = -1.0;
    CHECK(sscanf(lines_written, "t=%lf detectd ARMED\n", &armed_t) == 1); /* the first line */
    CHECK(armed_t >= 9.9 && armed_t <= 10.1);
    int lines = 0;
    for (const char *c = lines_written; *c; c++) lines += *c == '\n';
    CHECK(lines == 1); /* ARMED once, and no trigger on quiet noise */
}

static void after_a_reset_armed_is_written_again_when_the_warm_up_ends_again(void) {
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_LEVEL_G));
    detector_log dl = {0};
    seed_noise(11);
    lines_clear();
    long i = 0;
    for (; i < 12 * (long)RATE_HZ; i++) { /* armed by now */
        const float sample[3] = {2.0f * noise(), 2.0f * noise(), 2.0f * noise()};
        detector_output out = detector_push(&d, sample);
        detector_log_sample(&dl, lines_capture, i / RATE_HZ, i, &d, &out);
    }
    detector_reset(&d);
    detector_log_reset(&dl);
    lines_clear();
    for (long j = 0; j < 12 * (long)RATE_HZ; j++) {
        const float sample[3] = {2.0f * noise(), 2.0f * noise(), 2.0f * noise()};
        detector_output out = detector_push(&d, sample);
        detector_log_sample(&dl, lines_capture, j / RATE_HZ, j, &d, &out);
    }
    double armed_t = -1.0;
    CHECK(sscanf(lines_written, "t=%lf detectd ARMED\n", &armed_t) == 1);
    CHECK(armed_t >= 9.9 && armed_t <= 10.1);
}

int main(void) {
    RUN(a_trigger_names_its_sample);
    RUN(a_completed_window_writes_its_forecast_and_the_host_its_features_first);
    RUN(strong_shaking_names_its_measured_shaking_and_sample);
    RUN(armed_is_written_once_when_the_ten_second_warm_up_ends);
    RUN(after_a_reset_armed_is_written_again_when_the_warm_up_ends_again);
    return check_report();
}
