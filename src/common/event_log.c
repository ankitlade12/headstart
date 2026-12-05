#include "common/event_log.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

void event_format(char line[EVENT_LINE_BYTES], double t_s, const char *process, const char *kind,
                  const char *fields) {
    int n = fields[0] != '\0'
                ? snprintf(line, EVENT_LINE_BYTES - 1, "t=%-9.3f %-8s %-10s %s", t_s, process,
                           kind, fields)
                : snprintf(line, EVENT_LINE_BYTES - 1, "t=%-9.3f %-8s %s", t_s, process, kind);
    size_t end = n < 0 ? 0 : strlen(line); /* strlen: snprintf cut it if n is too large */
    line[end] = '\n';
    line[end + 1] = '\0';
}

void event_write(event_writer *w, double t_s, const char *process, const char *kind,
                 const char *fields, ...) {
    char text[EVENT_LINE_BYTES];
    va_list ap;
    va_start(ap, fields);
    vsnprintf(text, sizeof text, fields, ap);
    va_end(ap);
    w(t_s, process, kind, text);
}

void event_print(double t_s, const char *process, const char *kind, const char *fields) {
    char line[EVENT_LINE_BYTES];
    event_format(line, t_s, process, kind, fields);
    fputs(line, stdout);
}
