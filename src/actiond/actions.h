/* actiond's decisions with their event lines (spec: Action policy, Dashboard), shared by
 * actiond's QNX main loop and the host replay tool (src/tools/replay_scan.c), so both fire the same
 * actions and write the same text. It applies the action policy (policy.h) and writes a FIRE line
 * for every action it newly fires, with the value that fired it. Plain C. */
#ifndef HEADSTART_ACTIONS_H
#define HEADSTART_ACTIONS_H

#include "actiond/policy.h"
#include "common/event_log.h"
#include "detectd/forecast.h"

/* One sample: its measured shaking (g), for the measured-shaking override, and f, the forecast of
 * the feature window the sample completed, or NULL if it completed none. On a sample that brings
 * both, the measured shaking is applied first, so the override is the cause of an action that
 * both would fire. */
void actions_on_sample(latches *l, const policy_config *cfg, event_writer *w, double t_s,
                       float measured_g, const forecast *f);

/* POLICY: the compiled policy, the strong level, then each action's probability threshold and
 * measured trip level. */
void actions_log_policy(const policy_config *cfg, event_writer *w);

#endif
