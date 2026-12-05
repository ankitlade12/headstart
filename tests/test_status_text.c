/* Host tests for the text of /dev/headstart/status (spec: System architecture, statusd): one line
 * per action, saying whether it fired, when, and what fired it. */
#include <string.h>

#include "actiond/policy.h"
#include "check.h"
#include "statusd/status_text.h"

static void every_action_shows_when_and_why_it_fired_or_that_it_has_not(void) {
    latches l;
    policy_clear_latches(&l);
    l.cause[ACTION_ALARM] = CAUSE_FORECAST;
    l.fired_at_s[ACTION_ALARM] = 71.670f;
    l.fired_value[ACTION_ALARM] = 0.311f;
    for (int a = ACTION_ELEVATOR; a <= ACTION_EXITS; a++) {
        l.cause[a] = CAUSE_OVERRIDE;
        l.fired_at_s[a] = 80.796f;
        l.fired_value[a] = 0.100219f;
    }
    char text[STATUS_TEXT_BYTES];
    size_t n = status_text(text, sizeof text, &l);
    const char *want =
        "alarm     fired at t=71.670 by the forecast: strong-shaking probability 0.311\n"
        "elevator  fired at t=80.796 by the override: measured shaking 0.1 g\n"
        "exits     fired at t=80.796 by the override: measured shaking 0.1 g\n"
        "gas       not fired\n";
    CHECK(strcmp(text, want) == 0);
    CHECK(n == strlen(want));
}

static void after_a_reset_no_action_has_fired(void) {
    latches l;
    policy_clear_latches(&l);
    char text[STATUS_TEXT_BYTES];
    status_text(text, sizeof text, &l);
    CHECK(strcmp(text, "alarm     not fired\nelevator  not fired\nexits     not fired\n"
                       "gas       not fired\n") == 0);
}

int main(void) {
    RUN(every_action_shows_when_and_why_it_fired_or_that_it_has_not);
    RUN(after_a_reset_no_action_has_fired);
    return check_report();
}
