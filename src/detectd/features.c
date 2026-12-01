#include "detectd/features.h"

#include <math.h>

static const double TWO_PI = 6.283185307179586;

void features_init(features *f, float sample_rate_hz, const float window_s[FEATURE_WINDOWS]) {
    *f = (features){0};
    f->dt = 1.0 / sample_rate_hz;
    f->acc_hp = butterworth(FEATURE_HIGHPASS_HZ, sample_rate_hz, true);
    f->vel_hp = butterworth(FEATURE_HIGHPASS_HZ, sample_rate_hz, true);
    f->disp_hp = butterworth(FEATURE_HIGHPASS_HZ, sample_rate_hz, true);
    for (int w = 0; w < FEATURE_WINDOWS; w++)
        f->window_samples[w] = lround(window_s[w] * sample_rate_hz);
}

void features_start(features *f) {
    f->running = true;
    f->since = 0;
    f->next_window = 0;
    f->pa = f->pv = f->pd = f->sum_v2 = f->sum_d2 = f->cav = 0.0;
}

void features_stop(features *f) { f->running = false; }

int features_push(features *f, float vertical_gal, float measured_g, window_features *out) {
    /* a: vertical acceleration with its offset removed; v and d: its integrals, each high-passed
     * so that drift cannot build up. */
    if (!f->started) {
        biquad_settle_highpass(&f->acc_hp, vertical_gal);
        f->started = true;
    }
    double a = biquad_step(&f->acc_hp, vertical_gal);
    f->vel_raw += a * f->dt;
    double v = biquad_step(&f->vel_hp, f->vel_raw);
    f->disp_raw += v * f->dt;
    double d = biquad_step(&f->disp_hp, f->disp_raw);
    if (!f->running) return -1;
    f->pa = fmax(f->pa, measured_g);
    f->pv = fmax(f->pv, fabs(v));
    f->pd = fmax(f->pd, fabs(d));
    f->sum_v2 += v * v;
    f->sum_d2 += d * d;
    f->cav += fabs(a) * f->dt;
    int completed = -1;
    if (f->since == f->window_samples[f->next_window]) {
        completed = f->next_window;
        *out = (window_features){
            .pa_g = (float)f->pa,
            .pv_cm_s = (float)f->pv,
            .pd_cm = (float)f->pd,
            .tau_c_s = f->sum_v2 > 0.0 ? (float)(TWO_PI * sqrt(f->sum_d2 / f->sum_v2)) : 0.0f,
            .cav_cm_s = (float)f->cav,
        };
        f->next_window++;
        if (f->next_window == FEATURE_WINDOWS) f->running = false;
    }
    f->since++;
    return completed;
}
