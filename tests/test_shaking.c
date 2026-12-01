/* Host tests for measured shaking (GLOSSARY): the larger horizontal acceleration, in g, after
 * each axis's resting offset is removed. */
#include <math.h>

#include "check.h"
#include "detectd/shaking.h"

static const float RATE_HZ = 31.25f;
static const float OFFSET_WINDOW_S = 10.0f;

static int near(double got, double want) { return fabs(got - want) < 1e-6; }

static shaking fresh(void) {
    shaking s;
    shaking_init(&s, RATE_HZ, OFFSET_WINDOW_S);
    return s;
}

static float push_n(shaking *s, int n, float h1, float h2, bool hold) {
    float g = 0.0f;
    for (int i = 0; i < n; i++) g = shaking_push(s, h1, h2, hold);
    return g;
}

static void a_resting_offset_is_removed(void) {
    shaking s = fresh();
    CHECK(near(push_n(&s, 900, 5.0f, -3.0f, false), 0.0));
    CHECK(near(shaking_push(&s, 5.0f + 83.4f, -3.0f, false), 83.4 / GAL_PER_G));
}

static void the_larger_horizontal_axis_counts(void) {
    shaking s = fresh();
    push_n(&s, 900, 0.0f, 0.0f, false);
    CHECK(near(shaking_push(&s, 10.0f, -20.0f, false), 20.0 / GAL_PER_G));
}

static void the_offset_starts_as_the_plain_mean(void) {
    /* After samples 0 and 10 the resting offset is their mean, 5: a third sample at 5 is still. */
    shaking s = fresh();
    shaking_push(&s, 0.0f, 0.0f, false);
    shaking_push(&s, 10.0f, 0.0f, false);
    CHECK(near(shaking_push(&s, 5.0f, 0.0f, false), 0.0));
}

static void a_held_offset_does_not_follow_the_shaking(void) {
    shaking held = fresh(), free_running = fresh();
    push_n(&held, 900, 0.0f, 0.0f, false);
    push_n(&free_running, 900, 0.0f, 0.0f, false);
    /* 20 s of a 100 gal shift: held, it is all shaking; free-running, the offset follows it. */
    CHECK(near(push_n(&held, 625, 100.0f, 0.0f, true), 100.0 / GAL_PER_G));
    CHECK(push_n(&free_running, 625, 100.0f, 0.0f, false) < 50.0f / GAL_PER_G);
}

int main(void) {
    RUN(a_resting_offset_is_removed);
    RUN(the_larger_horizontal_axis_counts);
    RUN(the_offset_starts_as_the_plain_mean);
    RUN(a_held_offset_does_not_follow_the_shaking);
    return check_report();
}
