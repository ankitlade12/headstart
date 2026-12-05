/* The QNX processes' event log (ADR-0005; spec: Dashboard): each event line goes to the guest's
 * second serial port, which QEMU writes to a file on the Mac, and to slog2, with the guest's
 * monotonic time in nanoseconds (mono_ns) added for latency. src/common/event_log.c formats the
 * line. QNX only. */
#ifndef HEADSTART_LOG_H
#define HEADSTART_LOG_H

#include <stdbool.h>

#include "common/event_log.h"

#define LOG_EVENT_PORT "/dev/ser2" /* the event log's serial port */

/* Opens the event log for this process: the serial port, and a slog2 buffer set named after the
 * process. Returns false, with the reason on stderr, if the serial port cannot be opened. slog2 is
 * a second copy: if slogger2 is not running, lines go to the serial port only. */
bool log_open(const char *process);

/* The QNX processes' event_writer: adds mono_ns and writes the line, in one write, to the serial
 * port, then to slog2. */
void log_line(double t_s, const char *process, const char *kind, const char *fields);

#endif
