/* STA/LTA P wave trigger on the vertical axis (spec: Detection and forecast, Trigger layer).
 * Plain C, fixed size state, no allocation, so host tests compile it natively. */
#ifndef HEADSTART_TRIGGER_H
#define HEADSTART_TRIGGER_H

#include <stdbool.h>

/* Confirmation (GLOSSARY): a P wave keeps shaking, a door slam dies away. */
typedef struct {
    float hold_fraction; /* the signal keeps reaching this fraction of its own peak since
                            the trigger... */
    float max_lull_s;    /* ...never staying below that level for longer than this... */
    float duration_s;    /* ...for this long after the trigger */
} confirmation_rule;

typedef struct {
    float sample_rate_hz; /* samples per second, from the replay file header */
    float highpass_hz;    /* band-pass corners: removes the sensor offset and slow drift... */
    float lowpass_hz;     /* ...and high-frequency building noise */
    float sta_s;          /* short-term average window, seconds */
    float lta_s;          /* long-term average window, seconds: also the warm-up */
    float on_ratio;       /* triggers when STA/LTA exceeds this ratio */
    float off_ratio;      /* after a withdrawn trigger, re-arms once STA/LTA falls below this */
    confirmation_rule confirmation;
} trigger_config;

/* The spec's settings. The band, the windows and the ratios are the research defaults
 * (docs/research/eew-parameters.md); the confirmation rule is Headstart's own (spec: Detection
 * and forecast). */
static inline trigger_config trigger_settings(float sample_rate_hz) {
    return (trigger_config){
        .sample_rate_hz = sample_rate_hz,
        .highpass_hz = 0.5f,
        .lowpass_hz = 10.0f,
        .sta_s = 0.5f,
        .lta_s = 10.0f,
        .on_ratio = 4.0f,
        .off_ratio = 2.0f,
        .confirmation = {.hold_fraction = 0.25f, .max_lull_s = 0.2f, .duration_s = 0.5f},
    };
}

/* What one sample caused (GLOSSARY: Trigger, Confirmation, Withdrawn trigger). */
typedef enum {
    TRIGGER_NONE,      /* nothing happened on this sample */
    TRIGGER_ON,        /* a P wave seems to have arrived; if confirmed, the Event starts here */
    TRIGGER_CONFIRMED, /* the signal held: the Event stands, forecasts may follow */
    TRIGGER_WITHDRAWN, /* the signal died away: no Event; the trigger re-arms once it settles */
} trigger_report;

/* One second-order filter section, with its last two inputs and outputs. */
typedef struct {
    double b0, b1, b2, a1, a2;
    double x1, x2, y1, y2;
} biquad;

typedef enum {
    PHASE_ARMED,      /* waiting for the ratio to pass on_ratio */
    PHASE_CONFIRMING, /* triggered; the signal must hold for the confirmation's duration */
    PHASE_CONFIRMED,  /* the Event is under way; silent until the next reset */
    PHASE_SETTLING,   /* withdrawn; re-arms once the ratio falls below off_ratio */
} trigger_phase;

/* Private state: use the functions below. */
typedef struct {
    trigger_config cfg;
    biquad highpass, lowpass; /* the band-pass, causal */
    bool started;             /* the filters have seen their first sample */
    double c_sta, c_lta;      /* recursive weights: 1 / window length in samples */
    double sta, lta;          /* recursive averages of the band-passed absolute amplitude */
    long seen;                /* samples pushed so far, up to the warm-up length */
    long warmup;              /* samples before the trigger arms: one long window */
    long confirm_samples, max_lull_samples;
    trigger_phase phase;
    struct {
        double peak;          /* the largest band-passed amplitude since the trigger */
        long since_on;        /* samples since the trigger */
        long lull;            /* consecutive samples below the hold level so far */
    } confirming;
} trigger;

void trigger_init(trigger *t, const trigger_config *cfg);

/* Feeds one vertical acceleration sample and reports what it caused. Samples must be finite:
 * the code that reads the sensor rejects non-finite samples (a non-finite sample never fires,
 * but it leaves the trigger silent until the next reset). */
trigger_report trigger_push(trigger *t, float vertical);

/* Whether the warm-up is over, so a trigger is possible from the next sample on. */
bool trigger_warmed_up(const trigger *t);

/* The trigger half of a Reset (GLOSSARY): starts afresh, filters, averages and warm-up included,
 * because a Reset comes before a new recording, whose resting level may differ. */
void trigger_reset(trigger *t);

#endif
