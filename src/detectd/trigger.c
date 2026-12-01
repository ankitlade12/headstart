#include "detectd/trigger.h"

#include <math.h>

static const double PI = 3.141592653589793;
static const double SQRT2 = 1.4142135623730951;

/* Second-order Butterworth section by the bilinear transform, corner prewarped. */
static biquad butterworth(double corner_hz, double rate_hz, bool highpass) {
    double k = tan(PI * corner_hz / rate_hz);
    double norm = 1.0 / (1.0 + SQRT2 * k + k * k);
    biquad f = {0};
    if (highpass) {
        f.b0 = norm;
        f.b1 = -2.0 * norm;
    } else {
        f.b0 = k * k * norm;
        f.b1 = 2.0 * f.b0;
    }
    f.b2 = f.b0;
    f.a1 = 2.0 * (k * k - 1.0) * norm;
    f.a2 = (1.0 - SQRT2 * k + k * k) * norm;
    return f;
}

static double filter(biquad *f, double x) {
    double y = f->b0 * x + f->b1 * f->x1 + f->b2 * f->x2 - f->a1 * f->y1 - f->a2 * f->y2;
    f->x2 = f->x1;
    f->x1 = x;
    f->y2 = f->y1;
    f->y1 = y;
    return y;
}

void trigger_init(trigger *t, const trigger_config *cfg) {
    *t = (trigger){.cfg = *cfg};
    t->highpass = butterworth(cfg->highpass_hz, cfg->sample_rate_hz, true);
    t->lowpass = butterworth(cfg->lowpass_hz, cfg->sample_rate_hz, false);
    t->c_sta = 1.0 / (cfg->sta_s * cfg->sample_rate_hz);
    t->c_lta = 1.0 / (cfg->lta_s * cfg->sample_rate_hz);
    t->warmup = lround(cfg->lta_s * cfg->sample_rate_hz);
    t->confirm_samples = lround(cfg->confirmation.duration_s * cfg->sample_rate_hz);
    t->max_lull_samples = lround(cfg->confirmation.max_lull_s * cfg->sample_rate_hz);
}

/* The band-passed absolute amplitude. The high-pass starts as if the first sample had always
 * been there, so a constant offset such as gravity never enters the averages, not even as a
 * startup transient. */
static double band_amplitude(trigger *t, double x) {
    if (!t->started) {
        t->highpass.x1 = t->highpass.x2 = x;
        t->started = true;
    }
    return fabs(filter(&t->lowpass, filter(&t->highpass, x)));
}

/* The STA's 0.5 s memory keeps the ratio high after a short burst, so confirmation looks at
 * the signal itself. A P wave keeps shaking; a slam dies away even while the band-pass still
 * rings. So the signal must keep reaching hold_fraction of its own peak since the trigger, never
 * staying below that level for longer than max_lull_s, until duration_s has passed. */
static trigger_report confirm(trigger *t, double a) {
    t->confirming.since_on++;
    if (a > t->confirming.peak) t->confirming.peak = a;
    bool holding = a >= t->cfg.confirmation.hold_fraction * t->confirming.peak;
    t->confirming.lull = holding ? 0 : t->confirming.lull + 1;
    if (t->confirming.lull > t->max_lull_samples) {
        t->phase = PHASE_SETTLING;
        return TRIGGER_WITHDRAWN;
    }
    if (t->confirming.since_on < t->confirm_samples) return TRIGGER_NONE;
    t->phase = PHASE_CONFIRMED;
    return TRIGGER_CONFIRMED;
}

trigger_report trigger_push(trigger *t, float vertical) {
    double a = band_amplitude(t, vertical);
    /* Until a window has filled, each average is the plain mean of the samples so far. Started
     * from zero instead, the long average is still a third low when the trigger arms, and the
     * effective trigger ratio is near 2.6 rather than on_ratio. */
    double first = 1.0 / (double)(t->seen + 1);
    t->sta += fmax(t->c_sta, first) * (a - t->sta);
    t->lta += fmax(t->c_lta, first) * (a - t->lta);
    if (t->seen < t->warmup) {
        t->seen++;
        return TRIGGER_NONE;
    }
    switch (t->phase) {
    case PHASE_ARMED:
        /* Only a positively exceeded ratio fires, so a non-finite sample never fires. */
        if (!(t->sta > t->cfg.on_ratio * t->lta)) return TRIGGER_NONE;
        t->phase = PHASE_CONFIRMING;
        t->confirming.peak = a;
        t->confirming.since_on = 0;
        t->confirming.lull = 0;
        return TRIGGER_ON;
    case PHASE_CONFIRMING:
        return confirm(t, a);
    case PHASE_SETTLING:
        if (t->sta < t->cfg.off_ratio * t->lta) t->phase = PHASE_ARMED;
        return TRIGGER_NONE;
    case PHASE_CONFIRMED:
        return TRIGGER_NONE;
    }
    return TRIGGER_NONE;
}

bool trigger_warmed_up(const trigger *t) { return t->seen >= t->warmup; }

void trigger_reset(trigger *t) {
    const trigger_config cfg = t->cfg;
    trigger_init(t, &cfg);
}
