/* Host tests for the detector: detectd's per-sample logic, which joins the trigger, measured
 * shaking, the feature windows and the forecast (spec: Detection and forecast). */
#include <math.h>

#include "check.h"
#include "detectd/detector.h"
#include "noise.h"

static const float RATE_HZ = 31.25f;
static const float STRONG_G = 0.085f;
static const double TWO_PI = 6.283185307179586;

static detector fresh(void) {
    detector d;
    CHECK(detector_init(&d, RATE_HZ, &FORECAST_MODEL, STRONG_G));
    return d;
}

static long samples_in(double seconds) { return lround(seconds * RATE_HZ); }

/* What a stretch of samples produced: the sample index (from the start of the stretch) of each
 * report, -1 if none. */
typedef struct {
    long on, confirmed, withdrawn, strong;
    long window_at[FORECAST_WINDOWS];
    float forecast_sigma[FORECAST_WINDOWS];
    int windows, strong_count;
    float last_measured_g;
} tally;

static tally start_tally(void) {
    tally t = {.on = -1, .confirmed = -1, .withdrawn = -1, .strong = -1};
    for (int w = 0; w < FORECAST_WINDOWS; w++) t.window_at[w] = -1;
    return t;
}

static void count(tally *t, long i, const detector_output *out) {
    if (out->trigger == TRIGGER_ON && t->on < 0) t->on = i;
    if (out->trigger == TRIGGER_CONFIRMED && t->confirmed < 0) t->confirmed = i;
    if (out->trigger == TRIGGER_WITHDRAWN && t->withdrawn < 0) t->withdrawn = i;
    if (out->window >= 0) {
        t->window_at[out->window] = i;
        t->forecast_sigma[out->window] = out->forecast.sigma_log10;
        t->windows++;
    }
    if (out->strong) {
        if (t->strong < 0) t->strong = i;
        t->strong_count++;
    }
    t->last_measured_g = out->measured_g;
}

/* Noise of the given vertical amplitude on top of steady horizontal levels, all in gal. */
static tally feed(detector *d, double seconds, float vertical_amp, float h1, float h2) {
    tally t = start_tally();
    for (long i = 0; i < samples_in(seconds); i++) {
        const float sample[3] = {vertical_amp * noise(), h1 + noise(), h2 + noise()};
        detector_output out = detector_push(d, sample);
        count(&t, i, &out);
    }
    return t;
}

/* A door slam, 0.15 s of a 5 Hz tone at 40 gal on the vertical axis, then quiet noise. */
static tally door_slam(detector *d, double seconds) {
    tally t = start_tally();
    for (long i = 0; i < samples_in(seconds); i++) {
        double burst = i < 5 ? 40.0 * sin(TWO_PI * 5.0 * (double)i / RATE_HZ) : 0.0;
        const float sample[3] = {(float)burst + noise(), noise(), noise()};
        detector_output out = detector_push(d, sample);
        count(&t, i, &out);
    }
    return t;
}

static void forecasts_follow_the_windows_once_the_trigger_is_confirmed(void) {
    seed_noise(1);
    detector d = fresh();
    tally quiet = feed(&d, 30, 1, 0, 0);
    CHECK(quiet.on < 0 && quiet.windows == 0);
    tally t = feed(&d, 10, 20, 0, 0);
    CHECK(t.on >= 0 && t.confirmed == t.on + 16);
    const long after[FORECAST_WINDOWS] = {16, 31, 63, 94}; /* 0.5, 1, 2 and 3 s at 31.25 Hz */
    for (int w = 0; w < FORECAST_WINDOWS; w++) {
        CHECK(t.window_at[w] == t.on + after[w]);
        CHECK(t.forecast_sigma[w] == FORECAST_MODEL.sigma_log10[w]);
    }
    CHECK(t.windows == FORECAST_WINDOWS);
}

static void a_model_whose_first_window_ends_before_the_confirmation_is_refused(void) {
    forecast_model m = FORECAST_MODEL;
    m.window_s[0] = 0.25f; /* 8 samples, before the confirmation at 16 */
    detector d;
    CHECK(!detector_init(&d, RATE_HZ, &m, STRONG_G));
    m = FORECAST_MODEL;
    m.sigma_log10[2] = 0.0f;
    CHECK(!detector_init(&d, RATE_HZ, &m, STRONG_G));
}

static void a_withdrawn_trigger_completes_no_window(void) {
    seed_noise(2);
    detector d = fresh();
    feed(&d, 30, 1, 0, 0);
    tally t = door_slam(&d, 5);
    CHECK(t.on >= 0 && t.withdrawn > t.on);
    CHECK(t.windows == 0);
}

static void the_resting_offset_is_held_during_an_event(void) {
    seed_noise(3);
    detector held = fresh();
    feed(&held, 30, 1, 0, 0);
    tally event = feed(&held, 2, 20, 0, 0);
    CHECK(event.confirmed >= 0);
    /* 20 s of a 100 gal horizontal shift during the Event: it all stays measured shaking. */
    CHECK(fabs(feed(&held, 20, 20, 100, 0).last_measured_g - 100.0 / GAL_PER_G) < 2.0 / GAL_PER_G);
    seed_noise(3);
    detector free_running = fresh();
    feed(&free_running, 30, 1, 0, 0);
    /* The same shift with no Event: the offset follows it. */
    CHECK(feed(&free_running, 20, 1, 100, 0).last_measured_g < 50.0f / GAL_PER_G);
}

static void the_resting_offset_moves_again_after_a_withdrawn_trigger(void) {
    seed_noise(8);
    detector d = fresh();
    feed(&d, 30, 1, 0, 0);
    tally slam = door_slam(&d, 2);
    CHECK(slam.on >= 0 && slam.withdrawn > slam.on);
    /* The first horizontal axis then rests 50 gal higher. Released, the running mean takes it in
     * (5% is left after 30 s, three time constants); still held, all 50 gal would be measured. */
    CHECK(feed(&d, 30, 1, 50, 0).last_measured_g < 10.0f / GAL_PER_G);
}

static void strong_shaking_is_reported_once(void) {
    seed_noise(4);
    detector d = fresh();
    feed(&d, 30, 1, 0, 0);
    tally t = feed(&d, 1, 1, 0, 0.1f * (float)GAL_PER_G); /* 0.1 g on the second horizontal axis */
    CHECK(t.strong == 0 && t.strong_count == 1);
    CHECK(feed(&d, 1, 1, 0, 0.1f * (float)GAL_PER_G).strong_count == 0);
}

static void a_reset_starts_afresh(void) {
    seed_noise(5);
    detector d = fresh();
    feed(&d, 30, 1, 0, 0);
    CHECK(feed(&d, 5, 20, 0, 0.1f * (float)GAL_PER_G).confirmed >= 0);
    detector_reset(&d);
    tally warmup = feed(&d, 5, 20, 0, 0); /* within the 10 s warm-up: no trigger */
    CHECK(warmup.on < 0);
    feed(&d, 30, 1, 0, 0);
    tally again = feed(&d, 5, 20, 0, 0.1f * (float)GAL_PER_G);
    CHECK(again.confirmed >= 0 && again.strong_count == 1);
}

int main(void) {
    RUN(forecasts_follow_the_windows_once_the_trigger_is_confirmed);
    RUN(a_model_whose_first_window_ends_before_the_confirmation_is_refused);
    RUN(a_withdrawn_trigger_completes_no_window);
    RUN(the_resting_offset_is_held_during_an_event);
    RUN(the_resting_offset_moves_again_after_a_withdrawn_trigger);
    RUN(strong_shaking_is_reported_once);
    RUN(a_reset_starts_afresh);
    return check_report();
}
