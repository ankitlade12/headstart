/* Host tests for the supervisor's event lines (spec: Dashboard): the exact text the dashboard's
 * health lights and model/recovery.py read. */
#include <string.h>

#include "check.h"
#include "lines.h"
#include "supervisor/supervisor_log.h"

static void a_spawn_names_the_process(void) {
    lines_clear();
    supervisor_log_spawn(lines_capture, 0.0, "detectd");
    CHECK(strcmp(lines_written, "t=0.000     supervisor SPAWN      process=detectd\n") == 0);
}

static void a_restart_names_the_process_and_how_long_it_was_down(void) {
    lines_clear();
    supervisor_log_restart(lines_capture, 74.839, "detectd", 3.14);
    CHECK(strcmp(lines_written,
                 "t=74.839    supervisor RESTART    process=detectd down_ms=3.1\n") == 0);
}

int main(void) {
    RUN(a_spawn_names_the_process);
    RUN(a_restart_names_the_process_and_how_long_it_was_down);
    return check_report();
}
