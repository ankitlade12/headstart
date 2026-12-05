#ifndef HEADSTART_POLICY_H
#define HEADSTART_POLICY_H

/* The action policy (spec: Action policy; ADR-0002, ADR-0003). Plain C with no QNX headers,
 * so the host tests compile it natively. Shaking is in g; times are replay seconds. Inputs are
 * finite: samples are checked where they enter Headstart (sensord and the converter). */

typedef enum { ACTION_ALARM, ACTION_ELEVATOR, ACTION_EXITS, ACTION_GAS, ACTION_COUNT } action;

#define ACTION_BIT(a) (1u << (a))

typedef struct {
    float probability_threshold; /* strong-shaking probability at which the action fires */
    float trip_level_g;          /* measured shaking at which the override fires it */
} action_rule;

typedef struct {
    float strong_level_g; /* measured shaking that counts as strong */
    action_rule rules[ACTION_COUNT];
} policy_config;

typedef enum { CAUSE_NONE, CAUSE_FORECAST, CAUSE_OVERRIDE } fire_cause;

/* The latches. An action has fired exactly when its cause is not CAUSE_NONE. Plain data with no
 * pointers, so the latch store can keep it in shared memory. */
typedef struct {
    fire_cause cause[ACTION_COUNT];
    float fired_at_s[ACTION_COUNT];  /* replay time of the firing; meaningful once fired */
    float fired_value[ACTION_COUNT]; /* what fired it: the strong-shaking probability for the
                                        forecast, the measured shaking (g) for the override */
} latches;

/* The names the event lines and the status file give each action and cause. */
const char *policy_action_name(action a);
const char *policy_cause_name(fire_cause c);

/* The strong-shaking probability for a forecast median (log10 g) and spread (log10 units):
 * 1 - Phi((log10 S - median) / sigma), where S is the configured strong level. */
float policy_strong_shaking_probability(const policy_config *cfg, float median_log10_g,
                                        float sigma_log10);

/* Each returns the actions that this call newly fired, as ACTION_BIT flags. A fired action stays
 * fired, with its first cause and time, until policy_clear_latches(). */
unsigned policy_on_forecast(latches *l, const policy_config *cfg, float probability, float t_s);
unsigned policy_on_measured_shaking(latches *l, const policy_config *cfg, float measured_g,
                                    float t_s);

/* Clears every latch: the latch half of a Reset (detectd re-arms the trigger). */
void policy_clear_latches(latches *l);

#endif
