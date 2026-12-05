/* Event lines (spec: Dashboard; ADR-0005): one line per occurrence, "t=<seconds> <process> <KIND>
 * key=value ...", where t is the replay time in seconds from the start of the recording and KIND
 * names what happened (TRIGGER, FORECAST, ...). This module formats them. The code that decides
 * what to log writes through an event_writer, so the host tools and the QNX processes share it:
 * the host tools print the lines (event_print), and on the target src/common/log.c adds the
 * monotonic time and writes them out. One parser reads them all (model/event_log.py parse_line).
 * Plain C. */
#ifndef HEADSTART_EVENT_LOG_H
#define HEADSTART_EVENT_LOG_H

/* Lets GCC and Clang check the fields against their printf format; other C11 compilers skip it. */
#if defined(__GNUC__)
#define EVENT_LOG_PRINTF(format_arg, first_arg) \
    __attribute__((format(printf, format_arg, first_arg)))
#else
#define EVENT_LOG_PRINTF(format_arg, first_arg)
#endif

#define EVENT_LINE_BYTES 256 /* room for any event line, its newline and NUL included */

/* Writes one event line. fields is its key=value text, already formatted, or "" for none. */
typedef void event_writer(double t_s, const char *process, const char *kind, const char *fields);

/* Formats an event line, newline included, into line. A line too long for it is cut short and
 * still ends with its newline. */
void event_format(char line[EVENT_LINE_BYTES], double t_s, const char *process, const char *kind,
                  const char *fields);

/* Formats the fields from their printf format, then writes the line through w. */
void event_write(event_writer *w, double t_s, const char *process, const char *kind,
                 const char *fields, ...) EVENT_LOG_PRINTF(5, 6);

/* The host tools' event_writer: prints the line to stdout. */
void event_print(double t_s, const char *process, const char *kind, const char *fields);

#endif
