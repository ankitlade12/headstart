/* Host tests for actiond's decisions and their event lines (spec: Action policy, Dashboard). The
 * expected values come from the spec's policy table and formula, and from the 2018 M7.2 device 006
 * replay's lines. */
#include <string.h>

#include "actiond/actions.h"
#include "actiond/policy_config.h"
#include "check.h"
#include "lines.h"

/* The last forecast of the 2018 M7.2 device 006 replay: median 0.0607403 g, spread 0.296402,
 * which gives a strong-shaking probability of 0.311 against the 0.085 g strong level. */
static const forecast WINDOW_3 = {.median_log10_g = -1.21653f, .sigma_log10 = 0.296402f};

static void measured_shaking_at_the_strong_level_fires_the_actions_at_that_trip_level(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    lines_clear();
    actions_on_sample(&l, &cfg, lines_capture, 80.796, 0.100219f, NULL);
    CHECK(strcmp(lines_written,
                 "t=80.796    actiond  FIRE       action=alarm cause=override measured_g=0.1\n"
                 "t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1\n"
                 "t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1\n")
          == 0);
}

static void a_forecast_past_the_alarms_threshold_fires_the_alarm_alone(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    lines_clear();
    actions_on_sample(&l, &cfg, lines_capture, 71.670, 0.03f, &WINDOW_3);
    CHECK(strcmp(lines_written,
                 "t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311\n") == 0);
}

static void an_action_fires_once_until_the_latches_clear(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    actions_on_sample(&l, &cfg, lines_capture, 71.670, 0.03f, &WINDOW_3);
    lines_clear();
    actions_on_sample(&l, &cfg, lines_capture, 72.700, 0.03f, &WINDOW_3);
    CHECK(strcmp(lines_written, "") == 0);
}

static void on_a_sample_that_brings_both_the_override_is_the_cause(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    lines_clear();
    actions_on_sample(&l, &cfg, lines_capture, 80.796, 0.100219f, &WINDOW_3);
    CHECK(strcmp(lines_written,
                 "t=80.796    actiond  FIRE       action=alarm cause=override measured_g=0.1\n"
                 "t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1\n"
                 "t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1\n")
          == 0);
    CHECK(l.cause[ACTION_ALARM] == CAUSE_OVERRIDE);
}

static void a_call_reports_the_actions_it_fired(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    CHECK(actions_on_sample(&l, &cfg, lines_capture, 71.670, 0.03f, &WINDOW_3) ==
          ACTION_BIT(ACTION_ALARM));
    CHECK(actions_on_sample(&l, &cfg, lines_capture, 72.000, 0.03f, &WINDOW_3) == 0);
}

static void a_fired_actions_line_can_be_written_again_from_its_latch_alone(void) {
    const policy_config cfg = policy_settings();
    latches l;
    policy_clear_latches(&l);
    actions_on_sample(&l, &cfg, lines_capture, 71.670, 0.03f, &WINDOW_3);
    actions_on_sample(&l, &cfg, lines_capture, 80.796, 0.100219f, NULL);
    lines_clear();
    actions_log_fired(&l, lines_capture, ACTION_BIT(ACTION_ALARM) | ACTION_BIT(ACTION_EXITS));
    CHECK(strcmp(lines_written,
                 "t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311\n"
                 "t=80.796    actiond  FIRE       action=exits cause=override measured_g=0.1\n")
          == 0);
}

static void a_reset_line_names_the_time_of_the_last_sample(void) {
    lines_clear();
    actions_log_reset(lines_capture, 299.956);
    CHECK(strcmp(lines_written, "t=299.956   actiond  RESET\n") == 0);
}

static void the_policy_line_lists_the_strong_level_and_each_actions_settings(void) {
    const policy_config cfg = policy_settings();
    lines_clear();
    actions_log_policy(&cfg, lines_capture);
    CHECK(strcmp(lines_written,
                 "t=0.000     actiond  POLICY     strong_level_g=0.085 alarm=0.3/0.085 "
                 "elevator=0.5/0.085 exits=0.7/0.085 gas=0.9/0.15\n") == 0);
}

int main(void) {
    RUN(measured_shaking_at_the_strong_level_fires_the_actions_at_that_trip_level);
    RUN(a_forecast_past_the_alarms_threshold_fires_the_alarm_alone);
    RUN(an_action_fires_once_until_the_latches_clear);
    RUN(on_a_sample_that_brings_both_the_override_is_the_cause);
    RUN(a_call_reports_the_actions_it_fired);
    RUN(a_fired_actions_line_can_be_written_again_from_its_latch_alone);
    RUN(a_reset_line_names_the_time_of_the_last_sample);
    RUN(the_policy_line_lists_the_strong_level_and_each_actions_settings);
    return check_report();
}
