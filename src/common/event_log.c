#include "common/event_log.h"

#include <stdarg.h>

void event_line(FILE *out, double t_s, const char *process, const char *kind,
                const char *fields, ...) {
    fprintf(out, "t=%-9.3f %-8s %-10s ", t_s, process, kind);
    va_list ap;
    va_start(ap, fields);
    vfprintf(out, fields, ap);
    va_end(ap);
    fputc('\n', out);
}

void event_mark(FILE *out, double t_s, const char *process, const char *kind) {
    fprintf(out, "t=%-9.3f %-8s %s\n", t_s, process, kind);
}
