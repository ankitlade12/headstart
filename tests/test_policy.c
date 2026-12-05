/* Host tests for the action policy seam: forecasts and measured shaking in, fired actions out.
 * Mechanism tests read thresholds and trip levels from the settings, so an owner's edit to
 * policy_config.h fails only the test that pins the ADR values. */
#include <math.h>

#include "actiond/policy.h"
#include "actiond/policy_config.h"
#include "check.h"

#define ALL_ACTIONS (ACTION_BIT(ACTION_COUNT) - 1u)

static const float JUST_BELOW = 0.999f; /* scales a level to just under it */

/* The ADR-0002 and ADR-0003 values, for tests whose expected results were worked out by hand
 * or with scipy, independently of the settings an owner may change. */
static policy_config adr_config(void) {
    return (policy_config){
        .strong_level_g = 0.085f,
        .rules = {
            [ACTION_ALARM] = {.probability_threshold = 0.30f, .trip_level_g = 0.085f},
            [ACTION_ELEVATOR] = {.probability_threshold = 0.50f, .trip_level_g = 0.085f},
            [ACTION_EXITS] = {.probability_threshold = 0.70f, .trip_level_g = 0.085f},
            [ACTION_GAS] = {.probability_threshold = 0.90f, .trip_level_g = 0.15f},
        },
    };
}

static float above_every_trip_level(const policy_config *cfg) {
    float level = 0.0f;
    for (action a = 0; a < ACTION_COUNT; a++)
        if (cfg->rules[a].trip_level_g > level) level = cfg->rules[a].trip_level_g;
    return 2.0f * level;
}

static int near(float got, double want) { return fabs((double)got - want) < 1e-6; }

static void the_settings_match_adr_0002_and_0003(void) {
    const policy_config cfg = policy_settings();
    const policy_config adr = adr_config();
    CHECK(cfg.strong_level_g == adr.strong_level_g);
    for (action a = 0; a < ACTION_COUNT; a++) {
        CHECK(cfg.rules[a].probability_threshold == adr.rules[a].probability_threshold);
        CHECK(cfg.rules[a].trip_level_g == adr.rules[a].trip_level_g);
    }
}

static void each_action_fires_at_its_probability_threshold(void) {
    const policy_config cfg = policy_settings();
    for (action a = 0; a < ACTION_COUNT; a++) {
        const float threshold = cfg.rules[a].probability_threshold;
        latches l = {0};
        CHECK((policy_on_forecast(&l, &cfg, threshold * JUST_BELOW, 1.0f) & ACTION_BIT(a)) == 0);
        CHECK(policy_on_forecast(&l, &cfg, threshold, 1.0f) & ACTION_BIT(a));
    }
}

static void each_action_fires_at_its_measured_trip_level(void) {
    const policy_config cfg = policy_settings();
    for (action a = 0; a < ACTION_COUNT; a++) {
        const float trip = cfg.rules[a].trip_level_g;
        latches l = {0}; /* no forecast has arrived: the override alone decides */
        const unsigned below = policy_on_measured_shaking(&l, &cfg, trip * JUST_BELOW, 20.0f);
        CHECK((below & ACTION_BIT(a)) == 0);
        CHECK(policy_on_measured_shaking(&l, &cfg, trip, 20.0f) & ACTION_BIT(a));
    }
}

static void a_fired_action_stays_fired_when_the_probability_falls(void) {
    const policy_config cfg = policy_settings();
    latches l = {0};
    policy_on_forecast(&l, &cfg, cfg.rules[ACTION_ALARM].probability_threshold, 1.0f);
    CHECK(policy_on_forecast(&l, &cfg, 0.0f, 2.0f) == 0);
    CHECK(l.cause[ACTION_ALARM] == CAUSE_FORECAST);
}

static void a_rising_forecast_fires_each_action_once(void) {
    const policy_config cfg = policy_settings();
    latches l = {0};
    policy_on_forecast(&l, &cfg, cfg.rules[ACTION_ALARM].probability_threshold, 1.0f);
    CHECK((policy_on_forecast(&l, &cfg, 1.0f, 2.0f) & ACTION_BIT(ACTION_ALARM)) == 0);
    CHECK(l.fired_at_s[ACTION_ALARM] == 1.0f);
}

static void a_late_forecast_changes_nothing_already_fired(void) {
    const policy_config cfg = policy_settings();
    latches l = {0};
    const unsigned by_override = policy_on_measured_shaking(&l, &cfg, cfg.strong_level_g, 20.81f);
    const unsigned by_forecast = policy_on_forecast(&l, &cfg, 1.0f, 21.0f);
    CHECK(by_override != 0);
    CHECK((by_forecast & by_override) == 0);
    for (action a = 0; a < ACTION_COUNT; a++)
        if (by_override & ACTION_BIT(a))
            CHECK(l.cause[a] == CAUSE_OVERRIDE && l.fired_at_s[a] == 20.81f);
}

static void the_first_cause_and_time_are_kept(void) {
    const policy_config cfg = policy_settings();
    latches l = {0};
    policy_on_forecast(&l, &cfg, cfg.rules[ACTION_ALARM].probability_threshold, 8.92f);
    policy_on_measured_shaking(&l, &cfg, above_every_trip_level(&cfg), 20.81f);
    CHECK(l.cause[ACTION_ALARM] == CAUSE_FORECAST && l.fired_at_s[ACTION_ALARM] == 8.92f);
    CHECK(l.cause[ACTION_GAS] == CAUSE_OVERRIDE && l.fired_at_s[ACTION_GAS] == 20.81f);
}

static void each_latch_keeps_the_value_that_fired_it(void) {
    const policy_config cfg = adr_config();
    latches l = {0};
    policy_on_forecast(&l, &cfg, 0.311f, 71.67f);           /* the alarm, at its threshold 0.30 */
    policy_on_measured_shaking(&l, &cfg, 0.100219f, 80.8f); /* the elevator and exits, at 0.085 g */
    policy_on_forecast(&l, &cfg, 0.95f, 81.0f);             /* only the gas valve is left */
    CHECK(l.fired_value[ACTION_ALARM] == 0.311f);
    CHECK(l.fired_value[ACTION_ELEVATOR] == 0.100219f && l.fired_value[ACTION_EXITS] == 0.100219f);
    CHECK(l.fired_value[ACTION_GAS] == 0.95f && l.cause[ACTION_GAS] == CAUSE_FORECAST);
}

static void clearing_the_latches_unlatches_every_action(void) {
    const policy_config cfg = policy_settings();
    const float strong_everywhere = above_every_trip_level(&cfg);
    latches l = {0};
    CHECK(policy_on_measured_shaking(&l, &cfg, strong_everywhere, 20.0f) == ALL_ACTIONS);
    policy_clear_latches(&l);
    for (action a = 0; a < ACTION_COUNT; a++) CHECK(l.cause[a] == CAUSE_NONE);
    CHECK(policy_on_measured_shaking(&l, &cfg, strong_everywhere, 30.0f) == ALL_ACTIONS);
}

static void strong_shaking_probability_follows_the_normal_distribution(void) {
    /* Expected values from scipy.stats.norm.sf on the same float inputs (independent source). */
    const policy_config cfg = adr_config();
    CHECK(near(policy_strong_shaking_probability(&cfg, -1.07058108f, 0.5f), 0.499999993));
    CHECK(near(policy_strong_shaking_probability(&cfg, -0.570581079f, 0.5f), 0.841344742));
    CHECK(near(policy_strong_shaking_probability(&cfg, -1.57058108f, 0.5f), 0.158655250));
    CHECK(near(policy_strong_shaking_probability(&cfg, -0.69897002f, 0.33f), 0.869937143));
    /* The probability follows the configured strong level: a median at it gives one half. */
    policy_config other = adr_config();
    other.strong_level_g = 0.15f;
    CHECK(near(policy_strong_shaking_probability(&other, log10f(0.15f), 0.4f), 0.5));
}

static void a_forecast_fires_the_actions_its_probability_reaches(void) {
    /* Median 0.2 g with sigma 0.33 gives 0.8699 (scipy): past 0.30, 0.50 and 0.70, not 0.90. */
    const policy_config cfg = adr_config();
    latches l = {0};
    const float p = policy_strong_shaking_probability(&cfg, -0.69897002f, 0.33f);
    CHECK(policy_on_forecast(&l, &cfg, p, 9.0f) ==
          (ACTION_BIT(ACTION_ALARM) | ACTION_BIT(ACTION_ELEVATOR) | ACTION_BIT(ACTION_EXITS)));
}

int main(void) {
    RUN(the_settings_match_adr_0002_and_0003);
    RUN(each_action_fires_at_its_probability_threshold);
    RUN(each_action_fires_at_its_measured_trip_level);
    RUN(each_latch_keeps_the_value_that_fired_it);
    RUN(a_fired_action_stays_fired_when_the_probability_falls);
    RUN(a_rising_forecast_fires_each_action_once);
    RUN(a_late_forecast_changes_nothing_already_fired);
    RUN(the_first_cause_and_time_are_kept);
    RUN(clearing_the_latches_unlatches_every_action);
    RUN(strong_shaking_probability_follows_the_normal_distribution);
    RUN(a_forecast_fires_the_actions_its_probability_reaches);
    return check_report();
}
