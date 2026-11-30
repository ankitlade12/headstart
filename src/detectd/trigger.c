#include "detectd/trigger.h"

static const float TWO_PI = 6.28318531f;

void trigger_init(trigger *t, const trigger_config *cfg) {
    *t = (trigger){.cfg = *cfg};
    float rc = 1.0f / (TWO_PI * cfg->highpass_hz);
    float dt = 1.0f / cfg->sample_rate_hz;
    t->hp_alpha = rc / (rc + dt);
    t->c_sta = 1.0f / (cfg->sta_s * cfg->sample_rate_hz);
    t->c_lta = 1.0f / (cfg->lta_s * cfg->sample_rate_hz);
    t->warmup = (long)(cfg->lta_s * cfg->sample_rate_hz);
}

/* First-order high-pass. It starts at the first sample, so a constant offset
 * such as gravity never enters the averages, not even as a startup transient. */
static float remove_offset(trigger *t, float x) {
    if (!t->hp_started) {
        t->hp_in = x;
        t->hp_started = true;
    }
    t->hp_out = t->hp_alpha * (t->hp_out + x - t->hp_in);
    t->hp_in = x;
    return t->hp_out;
}

bool trigger_push(trigger *t, float vertical) {
    float x = remove_offset(t, vertical);
    float energy = x * x;
    t->sta += t->c_sta * (energy - t->sta);
    t->lta += t->c_lta * (energy - t->lta);
    if (t->seen < t->warmup) {
        t->seen++;
        return false;
    }
    /* Fire only when the ratio is positively exceeded, so a non-finite sample can never fire. */
    if (t->fired || !(t->sta > t->cfg.on_ratio * t->lta)) return false;
    t->fired = true;
    return true;
}

void trigger_rearm(trigger *t) {
    t->fired = false;
}
