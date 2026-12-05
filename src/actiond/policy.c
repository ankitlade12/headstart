#include "actiond/policy.h"

#include <math.h>

const char *policy_action_name(action a) {
    static const char *const NAME[ACTION_COUNT] = {
        [ACTION_ALARM] = "alarm",
        [ACTION_ELEVATOR] = "elevator",
        [ACTION_EXITS] = "exits",
        [ACTION_GAS] = "gas",
    };
    return NAME[a];
}

const char *policy_cause_name(fire_cause c) {
    static const char *const NAME[] = {
        [CAUSE_NONE] = "none",
        [CAUSE_FORECAST] = "forecast",
        [CAUSE_OVERRIDE] = "override",
    };
    return NAME[c];
}

float policy_strong_shaking_probability(const policy_config *cfg, float median_log10_g,
                                        float sigma_log10) {
    /* 1 - Phi(z) = erfc(z / sqrt 2) / 2, in double to match the Python reference. */
    double z = (log10(cfg->strong_level_g) - median_log10_g) / sigma_log10;
    return (float)(0.5 * erfc(z / sqrt(2.0)));
}

static unsigned latch(latches *l, action a, fire_cause cause, float value, float t_s) {
    l->cause[a] = cause;
    l->fired_at_s[a] = t_s;
    l->fired_value[a] = value;
    return ACTION_BIT(a);
}

unsigned policy_on_forecast(latches *l, const policy_config *cfg, float probability, float t_s) {
    unsigned fired = 0;
    for (action a = 0; a < ACTION_COUNT; a++)
        if (l->cause[a] == CAUSE_NONE && probability >= cfg->rules[a].probability_threshold)
            fired |= latch(l, a, CAUSE_FORECAST, probability, t_s);
    return fired;
}

unsigned policy_on_measured_shaking(latches *l, const policy_config *cfg, float measured_g,
                                    float t_s) {
    unsigned fired = 0;
    for (action a = 0; a < ACTION_COUNT; a++)
        if (l->cause[a] == CAUSE_NONE && measured_g >= cfg->rules[a].trip_level_g)
            fired |= latch(l, a, CAUSE_OVERRIDE, measured_g, t_s);
    return fired;
}

void policy_clear_latches(latches *l) { *l = (latches){0}; }
