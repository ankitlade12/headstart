/* The supervisor's event lines (spec: Dashboard): SPAWN when it starts a process, RESTART when it
 * starts one again after it died. Plain C, so host tests check the text. */
#ifndef HEADSTART_SUPERVISOR_LOG_H
#define HEADSTART_SUPERVISOR_LOG_H

#include "common/event_log.h"

/* SPAWN: the supervisor started process. */
void supervisor_log_spawn(event_writer *w, double t_s, const char *process);

/* RESTART: process died and is back after down_ms: from its death to a server's name being
 * attached again, or to sensord being started again. */
void supervisor_log_restart(event_writer *w, double t_s, const char *process, double down_ms);

#endif
