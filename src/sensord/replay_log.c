#include "sensord/replay_log.h"

static const char PROCESS[] = "sensord";

void replay_log_start(event_writer *w, const replay_header *h) {
    if (h->origin_unix != 0.0)
        event_write(w, 0.0, PROCESS, "REPLAY", "recording=%s samples=%u origin_t=%.3f",
                    h->recording_id, (unsigned)h->sample_count, h->origin_unix - h->start_unix);
    else
        event_write(w, 0.0, PROCESS, "REPLAY", "recording=%s samples=%u", h->recording_id,
                    (unsigned)h->sample_count);
}

void replay_log_fault(event_writer *w, double t_s, long sample) {
    event_write(w, t_s, PROCESS, "FAULT", "sample=%ld", sample);
}

void replay_log_end(event_writer *w, double t_s, long rows) {
    event_write(w, t_s, PROCESS, "END", "samples=%ld", rows);
}
