/* An event_writer for host tests: it keeps every line written, formatted as the event log has them,
 * so a test can compare the exact text. */
#ifndef HEADSTART_LINES_H
#define HEADSTART_LINES_H

#include <string.h>

#include "common/event_log.h"

static char lines_written[16 * EVENT_LINE_BYTES];

static void lines_clear(void) { lines_written[0] = '\0'; }

static void lines_capture(double t_s, const char *process, const char *kind, const char *fields) {
    char line[EVENT_LINE_BYTES];
    event_format(line, t_s, process, kind, fields);
    strncat(lines_written, line, sizeof lines_written - strlen(lines_written) - 1);
}

#endif
