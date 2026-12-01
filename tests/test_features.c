/* Host tests for the early-shaking features of each feature window (spec: Detection and forecast).
 * Expected values come from the physics of a sinusoid, not from the code under test. */
#include <math.h>

#include "check.h"
#include "detectd/features.h"

static const float RATE_HZ = 31.25f;
static const float WINDOW_S[FEATURE_WINDOWS] = {0.5f, 1.0f, 2.0f, 3.0f};
static const double PI = 3.141592653589793;

static features fresh(void) {
    features f;
    features_init(&f, RATE_HZ, WINDOW_S);
    return f;
}

static int within(double got, double want, double rel) {
    return fabs(got - want) <= rel * fabs(want);
}

/* Feeds n samples of a sinusoidal vertical acceleration (gal) with no horizontal shaking, starting
 * at sample index i0 of the sinusoid; returns the last window completed (-1 if none). */
static int feed_sine(features *f, long i0, long n, double amplitude, double hz,
                     window_features *last) {
    int completed = -1;
    for (long i = i0; i < i0 + n; i++) {
        float a = (float)(amplitude * sin(2.0 * PI * hz * (double)i / RATE_HZ));
        window_features out;
        int w = features_push(f, a, 0.0f, &out);
        if (w >= 0) {
            completed = w;
            *last = out;
        }
    }
    return completed;
}

static void each_window_completes_its_sample_count_after_the_trigger_sample(void) {
    /* 0.5, 1, 2 and 3 s at 31.25 Hz are 16, 31, 63 and 94 samples after the trigger sample. */
    features f = fresh();
    window_features out;
    for (int i = 0; i < 100; i++) features_push(&f, 0.0f, 0.0f, &out);
    features_start(&f);
    const long want[] = {16, 31, 63, 94};
    int seen = 0;
    for (long k = 0; k <= 120; k++) {
        int w = features_push(&f, 0.0f, 0.0f, &out);
        if (w >= 0) {
            CHECK(w == seen && k == want[seen]);
            seen++;
        }
    }
    CHECK(seen == 4);
}

static void no_window_completes_without_a_start_or_after_a_stop(void) {
    features f = fresh();
    window_features out;
    for (int i = 0; i < 200; i++) CHECK(features_push(&f, 1.0f, 0.0f, &out) == -1);
    features_start(&f);
    for (int i = 0; i < 10; i++) features_push(&f, 1.0f, 0.0f, &out);
    features_stop(&f);
    for (int i = 0; i < 200; i++) CHECK(features_push(&f, 1.0f, 0.0f, &out) == -1);
}

static void a_sinusoid_gives_its_period_velocity_and_displacement(void) {
    /* a = A sin(wt): v peaks at A/w and d at A/w^2, the predominant period is the sinusoid's own
     * period, and |a| averages 2A/pi. 60 s first, so the 0.075 Hz high-passes have settled. */
    const double amplitude = 50.0, hz = 1.0, w = 2.0 * PI * hz;
    features f = fresh();
    window_features out = {0};
    feed_sine(&f, 0, 1875, amplitude, hz, &out);
    features_start(&f);
    CHECK(feed_sine(&f, 1875, 95, amplitude, hz, &out) == 3);
    CHECK(within(out.pv_cm_s, amplitude / w, 0.05));
    CHECK(within(out.pd_cm, amplitude / (w * w), 0.05));
    CHECK(within(out.tau_c_s, 1.0 / hz, 0.05));
    CHECK(within(out.cav_cm_s, 2.0 * amplitude / PI * (95.0 / RATE_HZ), 0.05));
}

static void the_peak_measured_shaking_counts_only_inside_the_window(void) {
    features f = fresh();
    window_features out = {0}, first = {0}, second = {0};
    for (int i = 0; i < 100; i++) features_push(&f, 0.0f, 0.01f, &out);
    features_start(&f);
    for (long k = 0; k <= 31; k++) {
        float measured = k == 20 ? 0.2f : 0.01f; /* after window 0 ends, before window 1 ends */
        int w = features_push(&f, 0.0f, measured, &out);
        if (w == 0) first = out;
        if (w == 1) second = out;
    }
    CHECK(first.pa_g == 0.01f);
    CHECK(second.pa_g == 0.2f);
}

static void a_restart_counts_only_the_samples_after_it(void) {
    features f = fresh();
    window_features out = {0}, first = {0};
    for (int i = 0; i < 100; i++) features_push(&f, 0.0f, 0.0f, &out);
    features_start(&f);
    for (int i = 0; i < 5; i++) features_push(&f, 0.0f, 0.5f, &out); /* a withdrawn trigger */
    features_stop(&f);
    features_start(&f);
    for (long k = 0; k <= 16; k++)
        if (features_push(&f, 0.0f, 0.01f, &out) == 0) first = out;
    CHECK(first.pa_g == 0.01f);
}

int main(void) {
    RUN(each_window_completes_its_sample_count_after_the_trigger_sample);
    RUN(a_restart_counts_only_the_samples_after_it);
    RUN(no_window_completes_without_a_start_or_after_a_stop);
    RUN(a_sinusoid_gives_its_period_velocity_and_displacement);
    RUN(the_peak_measured_shaking_counts_only_inside_the_window);
    return check_report();
}
