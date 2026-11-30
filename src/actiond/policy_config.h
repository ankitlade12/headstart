#ifndef HEADSTART_POLICY_CONFIG_H
#define HEADSTART_POLICY_CONFIG_H

#include "actiond/policy.h"

/* The policy settings: the one place where a building owner trades false alarms against seconds
 * gained (spec: Action policy). A rebuild applies a change. Values: ADR-0002 and ADR-0003. */
static inline policy_config policy_settings(void) {
    const float strong_level_g = 0.085f; /* lower edge of intensity VI (ADR-0002) */
    return (policy_config){
        .strong_level_g = strong_level_g,
        .rules = {
            [ACTION_ALARM] = {.probability_threshold = 0.30f, .trip_level_g = strong_level_g},
            [ACTION_ELEVATOR] = {.probability_threshold = 0.50f, .trip_level_g = strong_level_g},
            [ACTION_EXITS] = {.probability_threshold = 0.70f, .trip_level_g = strong_level_g},
            [ACTION_GAS] = {.probability_threshold = 0.90f, .trip_level_g = 0.15f}, /* unverified */
        },
    };
}

#endif
