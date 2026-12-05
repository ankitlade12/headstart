#include "supervisor/supervisor_log.h"

static const char PROCESS[] = "supervisor";

void supervisor_log_spawn(event_writer *w, double t_s, const char *process) {
    event_write(w, t_s, PROCESS, "SPAWN", "process=%s", process);
}

void supervisor_log_restart(event_writer *w, double t_s, const char *process, double down_ms) {
    event_write(w, t_s, PROCESS, "RESTART", "process=%s down_ms=%.1f", process, down_ms);
}
