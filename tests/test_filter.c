/* Host tests for the filters the trigger and the features use (spec: Detection and forecast).
 * Expected values come from the Butterworth response: a second-order section passes its corner
 * frequency at 1/sqrt(2) of the input amplitude, and its pass band at about 1. */
#include <math.h>

#include "check.h"
#include "detectd/filter.h"

static const double RATE_HZ = 31.25;
static const double TWO_PI = 6.283185307179586;
static const double ROOT_HALF = 0.7071067811865476; /* 1/sqrt(2) */

/* The steady-state gain of f at hz: run a sine through it for settle samples, then project the
 * output on the sine and cosine over n samples, a whole number of cycles. */
static double gain(biquad f, double hz, long settle, long n) {
    double s = 0.0, c = 0.0;
    for (long i = 0; i < settle + n; i++) {
        double phase = TWO_PI * hz * (double)i / RATE_HZ;
        double y = biquad_step(&f, sin(phase));
        if (i >= settle) {
            s += y * sin(phase);
            c += y * cos(phase);
        }
    }
    return 2.0 * sqrt(s * s + c * c) / (double)n;
}

static int within(double got, double want, double tolerance) {
    return fabs(got - want) <= tolerance;
}

static void each_corner_passes_at_one_over_root_two(void) {
    /* 10 Hz repeats every 25 samples (8 cycles), 0.5 Hz every 125 (2 cycles), 0.075 Hz every
     * 1250 (3 cycles) at 31.25 Hz. */
    CHECK(within(gain(butterworth(10.0, RATE_HZ, false), 10.0, 1000, 2500), ROOT_HALF, 1e-3));
    CHECK(within(gain(butterworth(0.5, RATE_HZ, true), 0.5, 2000, 2500), ROOT_HALF, 1e-3));
    CHECK(within(gain(butterworth(0.075, RATE_HZ, true), 0.075, 20000, 12500), ROOT_HALF, 1e-3));
}

static void the_pass_band_passes_and_the_stop_band_does_not(void) {
    /* 3 Hz repeats every 125 samples (12 cycles). */
    CHECK(within(gain(butterworth(10.0, RATE_HZ, false), 3.0, 1000, 2500), 1.0, 2e-3));
    CHECK(within(gain(butterworth(0.5, RATE_HZ, true), 3.0, 2000, 2500), 1.0, 2e-3));
    /* Two octaves below the high-pass corner, a second-order section passes about 1/16. */
    CHECK(gain(butterworth(0.5, RATE_HZ, true), 0.125, 4000, 2500) < 0.07);
}

static void a_settled_high_pass_starts_at_zero_on_a_constant(void) {
    biquad f = butterworth(0.075, RATE_HZ, true);
    biquad_settle_highpass(&f, 12.5);
    double largest = 0.0;
    for (int i = 0; i < 100; i++) largest = fmax(largest, fabs(biquad_step(&f, 12.5)));
    CHECK(largest < 1e-9); /* unsettled, the first output would be about 12 */
}

int main(void) {
    RUN(each_corner_passes_at_one_over_root_two);
    RUN(the_pass_band_passes_and_the_stop_band_does_not);
    RUN(a_settled_high_pass_starts_at_zero_on_a_constant);
    return check_report();
}
