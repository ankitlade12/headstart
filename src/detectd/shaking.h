/* Measured shaking (GLOSSARY): the larger horizontal acceleration at a sample, in g, after each
 * axis's resting offset is removed (spec: Detection and forecast; ADR-0002). Plain C, no
 * allocation. model/features.py implements the same rule for the parity tests. */
#ifndef HEADSTART_SHAKING_H
#define HEADSTART_SHAKING_H

#include <stdbool.h>

#define GAL_PER_G 980.665

/* Private state: use the functions below. */
typedef struct {
    double weight;    /* recursive weight of the resting offsets: 1 / window length in samples */
    long seen;        /* samples so far, counted up to the window length */
    long window;      /* the window length in samples */
    double offset[2]; /* resting offset of each horizontal axis, gal */
} shaking;

/* The resting offsets are running means over offset_window_s, starting as the plain mean of the
 * samples so far while the window fills. */
void shaking_init(shaking *s, float sample_rate_hz, float offset_window_s);

/* Measured shaking at this sample, in g, against the resting offsets before it; the first sample
 * defines them. While hold_offset is true the offsets stay as they are, so the shaking of an
 * Event cannot drag them. */
float shaking_push(shaking *s, float h1_gal, float h2_gal, bool hold_offset);

#endif
