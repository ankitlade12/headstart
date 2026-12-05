#include "actiond/actions.h"

#include <stdio.h>

static const char PROCESS[] = "actiond";

static const char *const ACTION_NAME[ACTION_COUNT] = {
    [ACTION_ALARM] = "alarm",
    [ACTION_ELEVATOR] = "elevator",
    [ACTION_EXITS] = "exits",
    [ACTION_GAS] = "gas",
};

static const char *const CAUSE_NAME[] = {
    [CAUSE_NONE] = "none",
    [CAUSE_FORECAST] = "forecast",
    [CAUSE_OVERRIDE] = "override",
};

void actions_log_fired(const latches *l, event_writer *w, unsigned actions) {
    for (int a = 0; a < ACTION_COUNT; a++) {
        if (!(actions & ACTION_BIT(a)) || l->cause[a] == CAUSE_NONE) continue;
        fire_cause cause = l->cause[a];
        event_write(w, l->fired_at_s[a], PROCESS, "FIRE", "action=%s cause=%s %s=%.3g",
                    ACTION_NAME[a], CAUSE_NAME[cause],
                    cause == CAUSE_FORECAST ? "p" : "measured_g", l->fired_value[a]);
    }
}

unsigned actions_on_sample(latches *l, const policy_config *cfg, event_writer *w, double t_s,
                           float measured_g, const forecast *f) {
    unsigned fired = policy_on_measured_shaking(l, cfg, measured_g, (float)t_s);
    actions_log_fired(l, w, fired);
    if (f) {
        float p = policy_strong_shaking_probability(cfg, f->median_log10_g, f->sigma_log10);
        unsigned by_forecast = policy_on_forecast(l, cfg, p, (float)t_s);
        actions_log_fired(l, w, by_forecast);
        fired |= by_forecast;
    }
    return fired;
}

void actions_log_reset(event_writer *w, double t_s) { w(t_s, PROCESS, "RESET", ""); }

void actions_log_policy(const policy_config *cfg, event_writer *w) {
    char rules[EVENT_LINE_BYTES] = "";
    size_t used = 0;
    for (int a = 0; a < ACTION_COUNT && used < sizeof rules; a++)
        used += (size_t)snprintf(rules + used, sizeof rules - used, " %s=%.3g/%.3g",
                                 ACTION_NAME[a], cfg->rules[a].probability_threshold,
                                 cfg->rules[a].trip_level_g);
    event_write(w, 0.0, PROCESS, "POLICY", "strong_level_g=%.3g%s", cfg->strong_level_g, rules);
}
