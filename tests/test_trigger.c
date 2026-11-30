/* Host tests for the trigger seam: feed a vertical sample stream, observe when it fires. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#include "check.h"
#include "detectd/trigger.h"

static const trigger_config CFG = {
    .sample_rate_hz = 100.0f,
    .sta_s = 1.0f,
    .lta_s = 10.0f,
    .on_ratio = 4.0f,
    .highpass_hz = 0.5f,
};

static const float GRAVITY = 980.0f; /* cm/s^2 offset on a vertical axis */

/* Deterministic white noise in [-1, 1), so every run sees the same signal. */
static uint32_t rng = 2463534242u;
static float noise(void) {
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return (float)(rng >> 8) / 8388608.0f - 1.0f;
}

/* Feeds `seconds` of noise of the given amplitude around `offset`. Returns how many
 * samples fired. If first_s is given, it receives the time of the first firing from
 * the start of this segment, or -1 if none fired. */
static int feed(trigger *t, float seconds, float amplitude, float offset, float *first_s) {
    int n = (int)(seconds * CFG.sample_rate_hz);
    int fired = 0;
    if (first_s) *first_s = -1.0f;
    for (int i = 0; i < n; i++) {
        if (!trigger_push(t, offset + amplitude * noise())) continue;
        if (fired++ == 0 && first_s) *first_s = (float)i / CFG.sample_rate_hz;
    }
    return fired;
}

static void sustained_shaking_fires_within_half_a_second_of_onset(void) {
    trigger t;
    trigger_init(&t, &CFG);
    float first_s;
    CHECK(feed(&t, 30, 1, 0, NULL) == 0);
    feed(&t, 30, 8, 0, &first_s);
    CHECK(first_s >= 0.0f);
    CHECK(first_s < 0.5f);
}

static void shaking_on_top_of_gravity_still_fires(void) {
    trigger t;
    trigger_init(&t, &CFG);
    float first_s;
    CHECK(feed(&t, 30, 1, GRAVITY, NULL) == 0);
    feed(&t, 30, 8, GRAVITY, &first_s);
    CHECK(first_s >= 0.0f);
    CHECK(first_s < 0.5f);
}

static void quiet_noise_never_fires(void) {
    trigger t;
    trigger_init(&t, &CFG);
    CHECK(feed(&t, 600, 1, GRAVITY, NULL) == 0);
}

static void fires_once_per_event(void) {
    trigger t;
    trigger_init(&t, &CFG);
    feed(&t, 30, 1, 0, NULL);
    CHECK(feed(&t, 20, 8, 0, NULL) == 1);
    CHECK(feed(&t, 70, 1, 0, NULL) == 0);
    CHECK(feed(&t, 20, 8, 0, NULL) == 0);
}

static void fires_again_after_rearm(void) {
    trigger t;
    trigger_init(&t, &CFG);
    feed(&t, 30, 1, 0, NULL);
    CHECK(feed(&t, 20, 8, 0, NULL) == 1);
    feed(&t, 70, 1, 0, NULL);
    trigger_rearm(&t);
    CHECK(feed(&t, 20, 8, 0, NULL) == 1);
}

static void non_finite_sample_never_fires(void) {
    trigger t;
    trigger_init(&t, &CFG);
    feed(&t, 30, 1, 0, NULL);
    CHECK(!trigger_push(&t, NAN));
    CHECK(feed(&t, 10, 1, 0, NULL) == 0);
}

int main(void) {
    RUN(sustained_shaking_fires_within_half_a_second_of_onset);
    RUN(shaking_on_top_of_gravity_still_fires);
    RUN(quiet_noise_never_fires);
    RUN(fires_once_per_event);
    RUN(fires_again_after_rearm);
    RUN(non_finite_sample_never_fires);
    return check_report();
}
