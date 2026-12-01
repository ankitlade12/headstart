/* Event lines (spec: Dashboard; ADR-0005): one line per occurrence, "t=<seconds> <process> <KIND>
 * key=value ...", where t is the replay time in seconds from the start of the recording and KIND
 * names what happened (TRIGGER, FORECAST, ...). This module formats them; on the target,
 * src/common/log.c adds the monotonic time and writes them out. One parser reads them all
 * (model/event_log.py parse_line). Plain C. */
#ifndef HEADSTART_EVENT_LOG_H
#define HEADSTART_EVENT_LOG_H

#include <stdio.h>

/* Lets GCC and Clang check the fields against their printf format; other C11 compilers skip it. */
#if defined(__GNUC__)
#define EVENT_LOG_PRINTF(format_arg, first_arg) \
    __attribute__((format(printf, format_arg, first_arg)))
#else
#define EVENT_LOG_PRINTF(format_arg, first_arg)
#endif

/* Writes an event line with key=value fields; fields is their printf format. */
void event_line(FILE *out, double t_s, const char *process, const char *kind,
                const char *fields, ...) EVENT_LOG_PRINTF(5, 6);

/* Writes an event line with no fields. */
void event_mark(FILE *out, double t_s, const char *process, const char *kind);

#endif
