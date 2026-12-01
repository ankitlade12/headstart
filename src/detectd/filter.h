/* Second-order Butterworth filter sections, causal, for the trigger and the features.
 * Plain C, no allocation. model/features.py implements the same formulas for the parity tests. */
#ifndef HEADSTART_FILTER_H
#define HEADSTART_FILTER_H

#include <stdbool.h>

/* One second-order section, with its last two inputs and outputs. */
typedef struct {
    double b0, b1, b2, a1, a2;
    double x1, x2, y1, y2;
} biquad;

/* A Butterworth high-pass or low-pass section by the bilinear transform, corner prewarped. */
biquad butterworth(double corner_hz, double rate_hz, bool highpass);

/* Starts a high-pass section as if its first input had always been there, so a constant
 * offset such as gravity produces no output, not even a startup transient. */
void biquad_settle_highpass(biquad *f, double first_input);

/* One sample through the section. */
double biquad_step(biquad *f, double x);

#endif
