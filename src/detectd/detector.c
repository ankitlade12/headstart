#include "detectd/detector.h"

#include <math.h>

/* The spec's first feature window ends on the confirmation sample. A window that ended sooner
 * would need its forecast held back until the confirmation, so such a model is refused instead:
 * every window that completes then belongs to a confirmed trigger. */
static bool windows_end_after_confirmation(const forecast_model *m, const trigger_config *cfg) {
    return lround(m->window_s[0] * cfg->sample_rate_hz) >=
           lround(cfg->confirmation.duration_s * cfg->sample_rate_hz);
}

bool detector_init(detector *d, float sample_rate_hz, const forecast_model *m,
                   float strong_level_g) {
    const trigger_config cfg = trigger_settings(sample_rate_hz);
    if (!forecast_model_valid(m) || !windows_end_after_confirmation(m, &cfg)) return false;
    *d = (detector){
        .sample_rate_hz = sample_rate_hz,
        .strong_level_g = strong_level_g,
        .model = m,
    };
    trigger_init(&d->trig, &cfg);
    shaking_init(&d->shake, sample_rate_hz, RESTING_OFFSET_WINDOW_S);
    features_init(&d->feat, sample_rate_hz, m->window_s);
    return true;
}

void detector_reset(detector *d) {
    /* The settings and the model passed detector_init's checks already. */
    (void)detector_init(d, d->sample_rate_hz, d->model, d->strong_level_g);
}

bool detector_armed(const detector *d) { return trigger_warmed_up(&d->trig); }

float detector_window_s(const detector *d, int window) { return d->model->window_s[window]; }

detector_output detector_push(detector *d, const float sample[3]) {
    detector_output out = {.window = -1};
    /* The trigger first: on the trigger sample the windows start and the offsets are held, so
     * that sample counts in the windows and does not move the offsets. */
    out.trigger = trigger_push(&d->trig, sample[0]);
    if (out.trigger == TRIGGER_ON) {
        d->offsets_held = true;
        features_start(&d->feat);
    } else if (out.trigger == TRIGGER_WITHDRAWN) {
        d->offsets_held = false;
        features_stop(&d->feat);
    }
    out.measured_g = shaking_push(&d->shake, sample[1], sample[2], d->offsets_held);
    out.window = features_push(&d->feat, sample[0], out.measured_g, &out.features);
    if (out.window >= 0) out.forecast = forecast_compute(d->model, out.window, &out.features);
    if (!d->strong_seen && out.measured_g >= d->strong_level_g) {
        d->strong_seen = true;
        out.strong = true;
    }
    return out;
}
