/* Host tests for event lines (spec: Dashboard): the exact text model/event_log.py parses. */
#include <stdio.h>
#include <string.h>

#include "check.h"
#include "common/event_log.h"

/* What the writer put in a temporary file, as one string. */
static const char *written(FILE *f, char *buf, size_t size) {
    rewind(f);
    size_t n = fread(buf, 1, size - 1, f);
    buf[n] = '\0';
    return buf;
}

static void a_line_has_the_time_process_kind_and_fields(void) {
    FILE *f = tmpfile();
    char buf[256];
    CHECK(f != NULL);
    if (!f) return;
    event_line(f, 8.4204, "detectd", "FORECAST", "window=%g median_g=%.6g", 0.5, 0.045);
    CHECK(strcmp(written(f, buf, sizeof buf),
                 "t=8.420     detectd  FORECAST   window=0.5 median_g=0.045\n") == 0);
    fclose(f);
}

static void a_mark_has_no_fields(void) {
    FILE *f = tmpfile();
    char buf[256];
    CHECK(f != NULL);
    if (!f) return;
    event_mark(f, 10.0, "detectd", "ARMED");
    CHECK(strcmp(written(f, buf, sizeof buf), "t=10.000    detectd  ARMED\n") == 0);
    fclose(f);
}

int main(void) {
    RUN(a_line_has_the_time_process_kind_and_fields);
    RUN(a_mark_has_no_fields);
    return check_report();
}
