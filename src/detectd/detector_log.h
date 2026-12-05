/* detectd's event lines (spec: Dashboard), shared by detectd's QNX main loop and the host replay
 * tool (src/tools/replay_scan.c), so both write the same text for the same samples. Plain C. */
#ifndef HEADSTART_DETECTOR_LOG_H
#define HEADSTART_DETECTOR_LOG_H

#include <stdbool.h>

#include "common/event_log.h"
#include "detectd/detector.h"

typedef struct {
    bool with_features; /* also write the FEATURES lines that training reads (the host replay) */
    bool armed;         /* the ARMED line has been written */
} detector_log;

/* Writes the lines for one sample's detector output, in this order: TRIGGER, CONFIRMED or
 * WITHDRAWN; FEATURES, if asked for, then FORECAST, when a feature window completes; STRONG; and
 * ARMED on the first sample after the trigger's warm-up. sample is the sample's index in the
 * replay file. */
void detector_log_sample(detector_log *dl, event_writer *w, double t_s, long sample,
                         const detector *d, const detector_output *out);

/* After a Reset: the trigger's warm-up starts again, so ARMED is due once more. */
void detector_log_reset(detector_log *dl);

#endif
