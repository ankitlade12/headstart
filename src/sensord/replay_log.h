/* sensord's event lines (spec: Dashboard), shared by sensord's QNX main loop and the host replay
 * tool (src/tools/replay_scan.c), so both write the same text. Plain C. */
#ifndef HEADSTART_REPLAY_LOG_H
#define HEADSTART_REPLAY_LOG_H

#include <stdint.h>

#include "common/event_log.h"
#include "common/replay_file.h"

/* REPLAY: a Replay starts, or resumes at replay time t_s after sensord restarted, with the
 * recording, its sample count and, if it holds an earthquake, the earthquake's origin in replay
 * time. start_ns is the monotonic time the first sample is due, on the target: model/latency.py
 * times the actions from it. The host passes 0, and the line leaves it out. */
void replay_log_start(event_writer *w, double t_s, const replay_header *h, uint64_t start_ns);

/* FAULT: the sample at this index holds a value that is not finite, a sensor fault, so it is
 * skipped: it never reaches detectd, and the Replay goes on. t_s is the sample's time. */
void replay_log_fault(event_writer *w, double t_s, long sample);

/* END: the Replay ended after this many rows, the skipped ones included: all of them, unless a
 * row broke the replay file's rules. t_s is the last row's time. */
void replay_log_end(event_writer *w, double t_s, long rows);

#endif
