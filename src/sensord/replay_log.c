#include "sensord/replay_log.h"

#include <stdio.h>

static const char PROCESS[] = "sensord";

void replay_log_start(event_writer *w, double t_s, const replay_header *h, uint64_t start_ns) {
    char origin[32] = "", start[32] = "";
    if (h->origin_unix != 0.0)
        snprintf(origin, sizeof origin, " origin_t=%.3f", h->origin_unix - h->start_unix);
    if (start_ns != 0) snprintf(start, sizeof start, " start_ns=%llu", (unsigned long long)start_ns);
    event_write(w, t_s, PROCESS, "REPLAY", "recording=%s samples=%u%s%s", h->recording_id,
                (unsigned)h->sample_count, origin, start);
}

void replay_log_fault(event_writer *w, double t_s, long sample) {
    event_write(w, t_s, PROCESS, "FAULT", "sample=%ld", sample);
}

void replay_log_end(event_writer *w, double t_s, long rows) {
    event_write(w, t_s, PROCESS, "END", "samples=%ld", rows);
}
