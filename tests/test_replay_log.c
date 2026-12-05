/* Host tests for sensord's event lines (spec: Dashboard): the exact text the target and the host
 * replay write. */
#include <string.h>

#include "check.h"
#include "lines.h"
#include "sensord/replay_log.h"

static void a_replay_of_an_earthquake_starts_with_its_origin(void) {
    const replay_header h = {.recording_id = "2018-02-16-pinotepa-m7.2/006",
                             .sample_count = 9017,
                             .start_unix = 1518812100.0,
                             .origin_unix = 1518812159.983};
    lines_clear();
    replay_log_start(lines_capture, 0.0, &h, 0);
    CHECK(strcmp(lines_written, "t=0.000     sensord  REPLAY     "
                                "recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
                                "origin_t=59.983\n") == 0);
}

static void on_the_target_a_replay_names_its_start_and_a_resume_its_time(void) {
    const replay_header h = {.recording_id = "2018-02-16-pinotepa-m7.2/006",
                             .sample_count = 9017,
                             .start_unix = 1518812100.0,
                             .origin_unix = 1518812159.983};
    lines_clear();
    replay_log_start(lines_capture, 0.0, &h, 24200821246u);
    replay_log_start(lines_capture, 75.012, &h, 24200821246u); /* sensord restarted */
    CHECK(strcmp(lines_written, "t=0.000     sensord  REPLAY     "
                                "recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
                                "origin_t=59.983 start_ns=24200821246\n"
                                "t=75.012    sensord  REPLAY     "
                                "recording=2018-02-16-pinotepa-m7.2/006 samples=9017 "
                                "origin_t=59.983 start_ns=24200821246\n") == 0);
}

static void a_replay_of_quiet_noise_has_no_origin(void) {
    const replay_header h = {.recording_id = "quiet/2019-03-04-007", .sample_count = 112500};
    lines_clear();
    replay_log_start(lines_capture, 0.0, &h, 0);
    CHECK(strcmp(lines_written,
                 "t=0.000     sensord  REPLAY     recording=quiet/2019-03-04-007 samples=112500\n")
          == 0);
}

static void a_fault_names_the_skipped_sample_at_its_time(void) {
    lines_clear();
    replay_log_fault(lines_capture, 0.032, 1);
    CHECK(strcmp(lines_written, "t=0.032     sensord  FAULT      sample=1\n") == 0);
}

static void the_end_counts_every_row(void) {
    lines_clear();
    replay_log_end(lines_capture, 299.956, 9017);
    CHECK(strcmp(lines_written, "t=299.956   sensord  END        samples=9017\n") == 0);
}

int main(void) {
    RUN(a_replay_of_an_earthquake_starts_with_its_origin);
    RUN(a_replay_of_quiet_noise_has_no_origin);
    RUN(on_the_target_a_replay_names_its_start_and_a_resume_its_time);
    RUN(a_fault_names_the_skipped_sample_at_its_time);
    RUN(the_end_counts_every_row);
    return check_report();
}
