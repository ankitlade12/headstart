/* Host tests for the trigger seam: feed a vertical sample stream at the archive's 31.25 Hz and
 * observe what the trigger reports. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#include "check.h"
#include "detectd/trigger.h"

#define MAX_SAMPLES 18750 /* 600 s at 31.25 Hz */

static const float RATE_HZ = 31.25f; /* the legacy OpenEEW sensors */
static const float GRAVITY = 980.0f; /* cm/s^2 offset on a vertical axis */
static const float TWO_PI = 6.2831853f;

/* Deterministic white noise in [-1, 1). Each test seeds its own, so tests do not depend on the
 * order they run in. */
static uint32_t rng;
static float noise(void) {
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return (float)(rng >> 8) / 8388608.0f - 1.0f;
}

/* A stretch of samples is built into this buffer, then fed. Each builder appends at `at` and
 * returns the new end. */
static float stretch[MAX_SAMPLES];

static int samples_in(float seconds) { return (int)(seconds * RATE_HZ); }

static int noise_at(int at, float seconds, float amplitude, float offset) {
    int end = at + samples_in(seconds);
    for (int i = at; i < end; i++) stretch[i] = offset + amplitude * noise();
    return end;
}

static int tone_at(int at, float seconds, float hz, float amplitude) {
    int end = at + samples_in(seconds);
    for (int i = at; i < end; i++)
        stretch[i] = amplitude * sinf(TWO_PI * hz * (float)(i - at) / RATE_HZ) + noise();
    return end;
}

/* A door slam: a 0.15 s Hann-windowed 5 Hz tone, peak `amplitude`, over noise. */
static int disturbance_at(int at, float amplitude) {
    int n = (int)(0.15f * RATE_HZ + 0.5f);
    for (int i = 0; i < n; i++) {
        float w = 0.5f - 0.5f * cosf(TWO_PI * (float)(i + 1) / (float)(n + 1));
        stretch[at + i] = amplitude * w * sinf(TWO_PI * 5.0f * (float)i / RATE_HZ) + noise();
    }
    return at + n;
}

/* What the trigger reported over one stretch. */
typedef struct {
    int on, confirmed, withdrawn;
    float first_on_s, first_confirmed_s; /* from the start of the stretch; -1 if none */
} tally;

static tally feed(trigger *t, int n) {
    tally s = {.first_on_s = -1.0f, .first_confirmed_s = -1.0f};
    for (int i = 0; i < n; i++) {
        float at = (float)i / RATE_HZ;
        switch (trigger_push(t, stretch[i])) {
        case TRIGGER_ON:
            if (s.on++ == 0) s.first_on_s = at;
            break;
        case TRIGGER_CONFIRMED:
            if (s.confirmed++ == 0) s.first_confirmed_s = at;
            break;
        case TRIGGER_WITHDRAWN:
            s.withdrawn++;
            break;
        case TRIGGER_NONE:
            break;
        }
    }
    return s;
}

static void seed_noise(uint32_t seed) { rng = seed ? seed : 1u; }

/* A trigger with the spec's settings. */
static trigger fresh_trigger(void) {
    trigger t;
    const trigger_config cfg = trigger_settings(RATE_HZ);
    trigger_init(&t, &cfg);
    return t;
}

static void the_trigger_settings_match_the_spec(void) {
    const trigger_config c = trigger_settings(RATE_HZ);
    CHECK(c.sample_rate_hz == RATE_HZ);
    CHECK(c.highpass_hz == 0.5f && c.lowpass_hz == 10.0f);
    CHECK(c.sta_s == 0.5f && c.lta_s == 10.0f);
    CHECK(c.on_ratio == 4.0f && c.off_ratio == 2.0f);
    CHECK(c.confirmation.hold_fraction == 0.25f && c.confirmation.max_lull_s == 0.2f);
    CHECK(c.confirmation.duration_s == 0.5f);
}

static void a_twentyfold_rise_triggers_within_half_a_second(void) {
    seed_noise(1);
    trigger t = fresh_trigger();
    CHECK(feed(&t, noise_at(0, 30, 1, 0)).on == 0);
    tally s = feed(&t, noise_at(0, 30, 20, 0));
    CHECK(s.on == 1);
    CHECK(s.first_on_s >= 0.0f && s.first_on_s < 0.5f);
}

static void an_eightfold_rise_triggers_within_a_second(void) {
    /* Amplitude 8 is a ratio of 8 on mean absolute amplitude; the 0.5 s short window takes
     * a few tenths of a second to reach the trigger ratio of 4. */
    for (uint32_t seed = 10; seed < 20; seed++) {
        seed_noise(seed);
        trigger t = fresh_trigger();
        feed(&t, noise_at(0, 30, 1, 0));
        tally s = feed(&t, noise_at(0, 30, 8, 0));
        CHECK(s.on == 1 && s.first_on_s < 1.0f);
    }
}

static void a_sustained_rise_is_confirmed_half_a_second_after_it_triggers(void) {
    seed_noise(8);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    tally s = feed(&t, noise_at(0, 30, 20, 0));
    CHECK(s.on == 1 && s.confirmed == 1 && s.withdrawn == 0);
    float wait = s.first_confirmed_s - s.first_on_s;
    CHECK(wait >= 0.45f && wait <= 0.6f);
}

static void a_short_disturbance_is_withdrawn(void) {
    seed_noise(9);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    tally s = feed(&t, noise_at(disturbance_at(0, 40.0f), 10, 1, 0));
    CHECK(s.on == 1);
    CHECK(s.withdrawn == 1);
    CHECK(s.confirmed == 0);
}

static void after_a_withdrawal_a_sustained_rise_still_triggers(void) {
    seed_noise(11);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    feed(&t, noise_at(disturbance_at(0, 40.0f), 10, 1, 0));
    tally s = feed(&t, noise_at(0, 20, 20, 0));
    CHECK(s.on == 1 && s.confirmed == 1);
}

static void a_rise_on_top_of_gravity_still_triggers(void) {
    seed_noise(2);
    trigger t = fresh_trigger();
    CHECK(feed(&t, noise_at(0, 30, 1, GRAVITY)).on == 0);
    tally s = feed(&t, noise_at(0, 30, 20, GRAVITY));
    CHECK(s.on == 1);
    CHECK(s.first_on_s >= 0.0f && s.first_on_s < 0.5f);
}

static void quiet_noise_never_triggers(void) {
    seed_noise(3);
    trigger t = fresh_trigger();
    CHECK(feed(&t, noise_at(0, 600, 1, GRAVITY)).on == 0);
}

static void one_trigger_per_event(void) {
    seed_noise(4);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    CHECK(feed(&t, noise_at(0, 20, 8, 0)).on == 1);
    CHECK(feed(&t, noise_at(0, 70, 1, 0)).on == 0);
    CHECK(feed(&t, noise_at(0, 20, 8, 0)).on == 0);
}

static void triggers_again_after_a_reset(void) {
    seed_noise(5);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    CHECK(feed(&t, noise_at(0, 20, 8, 0)).on == 1);
    feed(&t, noise_at(0, 70, 1, 0));
    trigger_reset(&t);
    feed(&t, noise_at(0, 30, 1, 0));
    CHECK(feed(&t, noise_at(0, 20, 8, 0)).on == 1);
}

static void a_reset_starts_the_next_recording_afresh(void) {
    seed_noise(12);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    CHECK(feed(&t, noise_at(0, 20, 20, 0)).confirmed == 1);
    trigger_reset(&t);
    /* The next recording rests at a different level: no step may reach the averages. */
    CHECK(feed(&t, noise_at(0, 30, 1, 500)).on == 0);
}

static void a_tone_above_the_band_does_not_trigger(void) {
    seed_noise(7);
    trigger above = fresh_trigger();
    feed(&above, noise_at(0, 30, 1, 0));
    CHECK(feed(&above, tone_at(0, 20, 14.0f, 8.0f)).on == 0); /* above the 10 Hz band edge */
    seed_noise(7);
    trigger inside = fresh_trigger();
    feed(&inside, noise_at(0, 30, 1, 0));
    CHECK(feed(&inside, tone_at(0, 20, 3.0f, 8.0f)).on == 1); /* the same tone inside the band */
}

static void the_long_average_does_not_start_low(void) {
    /* Started at zero, the long-term average is still about a third low when the trigger arms,
     * so the effective trigger ratio is near 2.6, not 4. A sustained 4-fold rise stays below
     * the ratio of 4 against a settled long average (which rises with it), so right after the
     * warm-up it must not trigger. Measured over 200 seeds: 0 trigger with averages that start
     * as plain means, 167 with averages started from zero. */
    for (uint32_t seed = 20; seed < 25; seed++) {
        seed_noise(seed);
        trigger t = fresh_trigger();
        feed(&t, noise_at(0, 10.5f, 1, 0));
        CHECK(feed(&t, noise_at(0, 2.0f, 4.0f, 0)).on == 0);
    }
}

static void a_non_finite_sample_never_triggers(void) {
    seed_noise(6);
    trigger t = fresh_trigger();
    feed(&t, noise_at(0, 30, 1, 0));
    CHECK(trigger_push(&t, NAN) == TRIGGER_NONE);
    CHECK(feed(&t, noise_at(0, 10, 1, 0)).on == 0);
}

int main(void) {
    RUN(the_trigger_settings_match_the_spec);
    RUN(a_twentyfold_rise_triggers_within_half_a_second);
    RUN(an_eightfold_rise_triggers_within_a_second);
    RUN(a_sustained_rise_is_confirmed_half_a_second_after_it_triggers);
    RUN(a_short_disturbance_is_withdrawn);
    RUN(after_a_withdrawal_a_sustained_rise_still_triggers);
    RUN(a_rise_on_top_of_gravity_still_triggers);
    RUN(quiet_noise_never_triggers);
    RUN(one_trigger_per_event);
    RUN(triggers_again_after_a_reset);
    RUN(a_reset_starts_the_next_recording_afresh);
    RUN(a_tone_above_the_band_does_not_trigger);
    RUN(the_long_average_does_not_start_low);
    RUN(a_non_finite_sample_never_triggers);
    return check_report();
}
