#include "detectd/detector_log.h"

#include <math.h>

static const char PROCESS[] = "detectd";

/* The kind of event line for each trigger report. */
static const char *const TRIGGER_KIND[] = {
    [TRIGGER_NONE] = "NONE",
    [TRIGGER_ON] = "TRIGGER",
    [TRIGGER_CONFIRMED] = "CONFIRMED",
    [TRIGGER_WITHDRAWN] = "WITHDRAWN",
};

void detector_log_reset(detector_log *dl) { dl->armed = false; }

void detector_log_sample(detector_log *dl, event_writer *w, double t_s, long sample,
                         const detector *d, const detector_output *out) {
    if (out->trigger != TRIGGER_NONE)
        event_write(w, t_s, PROCESS, TRIGGER_KIND[out->trigger], "sample=%ld", sample);
    if (out->window >= 0) {
        float window_s = detector_window_s(d, out->window);
        if (dl->with_features) {
            const window_features *f = &out->features;
            event_write(w, t_s, PROCESS, "FEATURES",
                        "window=%g sample=%ld pa_g=%.6g pv_cm_s=%.6g pd_cm=%.6g tau_c_s=%.6g "
                        "cav_cm_s=%.6g",
                        window_s, sample, f->pa_g, f->pv_cm_s, f->pd_cm, f->tau_c_s, f->cav_cm_s);
        }
        event_write(w, t_s, PROCESS, "FORECAST", "window=%g median_g=%.6g sigma=%.6g", window_s,
                    pow(10.0, out->forecast.median_log10_g), out->forecast.sigma_log10);
    }
    if (out->strong)
        event_write(w, t_s, PROCESS, "STRONG", "measured_g=%.6g sample=%ld", out->measured_g,
                    sample);
    if (!dl->armed && detector_armed(d)) {
        dl->armed = true;
        w(t_s, PROCESS, "ARMED", "");
    }
}
