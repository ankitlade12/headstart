/* sensord's event lines (spec: Dashboard), shared by sensord's QNX main loop and the host replay
 * tool (src/tools/replay_scan.c), so both write the same text. Plain C. */
#ifndef HEADSTART_REPLAY_LOG_H
#define HEADSTART_REPLAY_LOG_H

#include "common/event_log.h"
#include "common/replay_file.h"

/* REPLAY: a Replay starts, with the recording, its sample count and, if it holds an earthquake,
 * the earthquake's origin in replay time. */
void replay_log_start(event_writer *w, const replay_header *h);

/* FAULT: the sample at this index holds a value that is not finite, a sensor fault, so it is
 * skipped: it never reaches detectd, and the Replay goes on. t_s is the sample's time. */
void replay_log_fault(event_writer *w, double t_s, long sample);

/* END: the Replay ended after this many rows, the skipped ones included: all of them, unless a
 * row broke the replay file's rules. t_s is the last row's time. */
void replay_log_end(event_writer *w, double t_s, long rows);

#endif
