/* The early-shaking features of each feature window (spec: Detection and forecast). A feature
 * window starts at the trigger sample and completes a fixed number of samples after it. Plain C,
 * fixed-size state, no allocation. model/features.py implements the same rules for the parity
 * tests. */
#ifndef HEADSTART_FEATURES_H
#define HEADSTART_FEATURES_H

#include <stdbool.h>

#include "detectd/filter.h"

#define FEATURE_WINDOWS 4         /* 0.5, 1, 2 and 3 s after the trigger sample (spec) */
#define FEATURE_HIGHPASS_HZ 0.075 /* acceleration, velocity and displacement alike
                                     (docs/research/eew-parameters.md) */

/* The features of one feature window, from the trigger sample to the window's last sample. */
typedef struct {
    float pa_g;     /* peak measured shaking (GLOSSARY), g */
    float pv_cm_s;  /* peak vertical velocity, cm/s */
    float pd_cm;    /* peak vertical displacement, cm */
    float tau_c_s;  /* period parameter tau_c, 2 pi sqrt(sum d^2 / sum v^2), s */
    float cav_cm_s; /* cumulative absolute vertical acceleration, cm/s */
} window_features;

/* Private state: use the functions below. */
typedef struct {
    double dt;                 /* seconds per sample, at the nominal rate */
    biquad acc_hp, vel_hp, disp_hp;
    bool started;              /* the filters have seen their first sample */
    double vel_raw, disp_raw;  /* the integrals before their high-pass */
    long window_samples[FEATURE_WINDOWS]; /* samples from the trigger sample to the last */
    bool running;              /* a trigger started the windows, and some are still open */
    long since;                /* samples since the trigger sample */
    int next_window;
    double pa, pv, pd, sum_v2, sum_d2, cav; /* since the trigger sample */
} features;

/* window_s: each feature window's length, ascending. */
void features_init(features *f, float sample_rate_hz, const float window_s[FEATURE_WINDOWS]);

/* Starts the feature windows at the next sample pushed: the trigger sample. */
void features_start(features *f);

/* Stops the feature windows: the trigger was withdrawn. */
void features_stop(features *f);

/* Feeds one sample: the vertical acceleration in gal and the measured shaking in g. Every sample
 * goes through the filters, so they have settled by the time a trigger fires. Returns the index of
 * the feature window this sample completes, with its features in *out, or -1. */
int features_push(features *f, float vertical_gal, float measured_g, window_features *out);

#endif
