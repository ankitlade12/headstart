/* The detector: detectd's per-sample logic (spec: Detection and forecast). It joins the trigger,
 * measured shaking, the feature windows and the forecast, and says what each sample produced.
 * Plain C, fixed-size state, no allocation: detectd's QNX main loop and the host tools both call
 * it, so a replay on the host computes exactly what detectd computes. */
#ifndef HEADSTART_DETECTOR_H
#define HEADSTART_DETECTOR_H

#include <stdbool.h>

#include "detectd/features.h"
#include "detectd/forecast.h"
#include "detectd/shaking.h"
#include "detectd/trigger.h"

#define RESTING_OFFSET_WINDOW_S 10.0f /* the running mean that defines each axis's rest */

/* What one sample produced. */
typedef struct {
    trigger_report trigger;   /* what the trigger reported */
    float measured_g;         /* measured shaking (GLOSSARY) at this sample */
    bool strong;              /* the first sample since the reset to reach the strong level */
    int window;               /* the feature window this sample completed, or -1 */
    window_features features; /* that window's features */
    forecast forecast;        /* that window's forecast: windows complete only once the trigger
                                 is confirmed, so every one is sent */
} detector_output;

/* Private state: use the functions below. */
typedef struct {
    float sample_rate_hz, strong_level_g;
    const forecast_model *model;
    trigger trig;
    shaking shake;
    features feat;
    bool offsets_held; /* from a trigger until it is withdrawn, and through an Event */
    bool strong_seen;
} detector;

/* Returns false, and leaves d unset, if the model is not valid (forecast_model_valid) or its
 * first feature window would end before the confirmation does. */
bool detector_init(detector *d, float sample_rate_hz, const forecast_model *m,
                   float strong_level_g);

/* Feeds one sample: vertical, then the two horizontal axes, in gal. Samples must be finite. */
detector_output detector_push(detector *d, const float sample[3]);

/* The detector half of a Reset (GLOSSARY): everything starts afresh for the next recording. */
void detector_reset(detector *d);

/* Whether the trigger's warm-up is over. */
bool detector_armed(const detector *d);

/* The length of feature window `window` (detector_output.window), in seconds. */
float detector_window_s(const detector *d, int window);

#endif
