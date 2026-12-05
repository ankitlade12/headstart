/* Host tests for event lines (spec: Dashboard): the exact text model/event_log.py parses. */
#include <string.h>

#include "check.h"
#include "common/event_log.h"

static void a_line_has_the_time_process_kind_and_fields(void) {
    char line[EVENT_LINE_BYTES];
    event_format(line, 8.4204, "detectd", "FORECAST", "window=0.5 median_g=0.045");
    CHECK(strcmp(line, "t=8.420     detectd  FORECAST   window=0.5 median_g=0.045\n") == 0);
}

static void a_line_without_fields_ends_after_its_kind(void) {
    char line[EVENT_LINE_BYTES];
    event_format(line, 10.0, "detectd", "ARMED", "");
    CHECK(strcmp(line, "t=10.000    detectd  ARMED\n") == 0);
}

static void a_line_too_long_is_cut_and_still_ends_its_line(void) {
    char fields[400], line[EVENT_LINE_BYTES];
    memset(fields, 'x', sizeof fields - 1);
    fields[sizeof fields - 1] = '\0';
    event_format(line, 1.0, "detectd", "FORECAST", fields);
    size_t n = strlen(line);
    CHECK(n == EVENT_LINE_BYTES - 1);
    CHECK(line[n - 1] == '\n');
    CHECK(strncmp(line, "t=1.000     detectd  FORECAST   xxx", 35) == 0);
}

/* What the last write handed the writer. */
static struct {
    double t_s;
    char process[16], kind[16], fields[EVENT_LINE_BYTES];
} last;

static void remember(double t_s, const char *process, const char *kind, const char *fields) {
    last.t_s = t_s;
    strcpy(last.process, process);
    strcpy(last.kind, kind);
    strcpy(last.fields, fields);
}

static void a_write_hands_the_writer_its_formatted_fields(void) {
    event_write(remember, 80.796, "actiond", "FIRE", "action=%s cause=%s %s=%.3g", "exits",
                "override", "measured_g", 0.100219);
    CHECK(last.t_s == 80.796);
    CHECK(strcmp(last.process, "actiond") == 0);
    CHECK(strcmp(last.kind, "FIRE") == 0);
    CHECK(strcmp(last.fields, "action=exits cause=override measured_g=0.1") == 0);
}

int main(void) {
    RUN(a_line_has_the_time_process_kind_and_fields);
    RUN(a_line_without_fields_ends_after_its_kind);
    RUN(a_line_too_long_is_cut_and_still_ends_its_line);
    RUN(a_write_hands_the_writer_its_formatted_fields);
    return check_report();
}
