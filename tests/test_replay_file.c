/* Host tests for the replay file reader: a file written by the Python converter
 * (tests/fixtures/tiny.hsr, kept equal to the writer's output by model/tests/test_replay_file.py)
 * read by the C reader that sensord uses. */
#include <stdio.h>
#include <string.h>

#include "check.h"
#include "common/replay_file.h"

#define FIXTURE "tests/fixtures/tiny.hsr"
#define FIXTURE_ROWS 3
#define FIXTURE_BYTES (REPLAY_HEADER_BYTES + FIXTURE_ROWS * REPLAY_ROW_BYTES)

/* A temporary copy of the fixture, cut or extended to `length` bytes (zero-filled), with `n`
 * bytes replaced at `offset`. */
static FILE *fixture_copy(size_t length, size_t offset, const void *bytes, size_t n) {
    unsigned char buf[FIXTURE_BYTES + 8] = {0};
    FILE *in = fopen(FIXTURE, "rb");
    if (!in || fread(buf, 1, FIXTURE_BYTES, in) != FIXTURE_BYTES) {
        if (in) fclose(in);
        return NULL;
    }
    fclose(in);
    if (n) memcpy(buf + offset, bytes, n);
    FILE *out = tmpfile();
    if (out) {
        fwrite(buf, 1, length, out);
        rewind(out);
    }
    return out;
}

/* Reads every row and returns the status that ended the file. */
static replay_status read_to_the_end(FILE *f, long *rows) {
    replay_reader r;
    const char *why = NULL;
    *rows = 0;
    if (!replay_open(&r, f, &why)) return REPLAY_BAD;
    float t, sample[3];
    replay_status s;
    while ((s = replay_next(&r, &t, sample)) == REPLAY_ROW) (*rows)++;
    return s;
}

static const unsigned char FLOAT_NAN[4] = {0x00, 0x00, 0xc0, 0x7f};

static void the_python_fixture_reads_back_field_by_field(void) {
    FILE *f = fopen(FIXTURE, "rb");
    CHECK(f != NULL);
    if (!f) return;
    replay_reader r;
    const char *why = NULL;
    CHECK(replay_open(&r, f, &why));
    const replay_header *h = &r.header;
    CHECK(strcmp(h->recording_id, "fixture/000") == 0);
    CHECK(h->nominal_rate_hz == 31.25f && h->sample_count == FIXTURE_ROWS);
    CHECK(h->start_unix == 1000.5 && h->origin_unix == 1060.5);
    CHECK(strcmp(h->axes, "xyz") == 0 && h->ends_early);
    const float want_t[FIXTURE_ROWS] = {0.0f, 0.032f, 0.105f};
    const float want[FIXTURE_ROWS][3] = {
        {1.5f, -2.25f, 0.125f}, {0.0f, 980.0f, -0.5f}, {3.0e-3f, 4.0f, -8.0f}};
    float t, sample[3];
    for (int i = 0; i < FIXTURE_ROWS; i++) {
        CHECK(replay_next(&r, &t, sample) == REPLAY_ROW);
        CHECK(t == want_t[i]);
        for (int k = 0; k < 3; k++) CHECK(sample[k] == want[i][k]);
    }
    CHECK(replay_next(&r, &t, sample) == REPLAY_END);
    fclose(f);
}

static void a_file_that_is_not_a_replay_file_is_refused(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES, 0, "NOPE", 4);
    replay_reader r;
    const char *why = NULL;
    CHECK(f != NULL && !replay_open(&r, f, &why) && why != NULL);
    if (f) fclose(f);
}

static void a_non_finite_value_is_a_sensor_fault_and_the_rows_after_it_still_read(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES, REPLAY_HEADER_BYTES + REPLAY_ROW_BYTES + 8,
                           FLOAT_NAN, 4);
    replay_reader r;
    const char *why = NULL;
    CHECK(f != NULL && replay_open(&r, f, &why));
    if (!f) return;
    float t, sample[3];
    CHECK(replay_next(&r, &t, sample) == REPLAY_ROW && t == 0.0f);
    CHECK(replay_next(&r, &t, sample) == REPLAY_FAULT && t == 0.032f);
    CHECK(replay_next(&r, &t, sample) == REPLAY_ROW && t == 0.105f);
    CHECK(sample[0] == 3.0e-3f && sample[1] == 4.0f && sample[2] == -8.0f);
    CHECK(replay_next(&r, &t, sample) == REPLAY_END);
    fclose(f);
}

static void a_time_that_is_not_finite_is_bad(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES, REPLAY_HEADER_BYTES + REPLAY_ROW_BYTES, FLOAT_NAN, 4);
    long rows;
    CHECK(f != NULL && read_to_the_end(f, &rows) == REPLAY_BAD && rows == 1);
    if (f) fclose(f);
}

static void a_time_that_does_not_increase_is_bad(void) {
    const unsigned char zero[4] = {0};
    FILE *f = fixture_copy(FIXTURE_BYTES, REPLAY_HEADER_BYTES + 2 * REPLAY_ROW_BYTES, zero, 4);
    long rows;
    CHECK(f != NULL && read_to_the_end(f, &rows) == REPLAY_BAD && rows == 2);
    if (f) fclose(f);
}

static void a_short_row_is_bad(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES - 5, 0, NULL, 0);
    long rows;
    CHECK(f != NULL && read_to_the_end(f, &rows) == REPLAY_BAD && rows == 2);
    if (f) fclose(f);
}

static void fewer_rows_than_the_header_says_is_bad(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES - REPLAY_ROW_BYTES, 0, NULL, 0);
    long rows;
    CHECK(f != NULL && read_to_the_end(f, &rows) == REPLAY_BAD && rows == 2);
    if (f) fclose(f);
}

static void bytes_after_the_last_row_are_bad(void) {
    FILE *f = fixture_copy(FIXTURE_BYTES + 4, 0, NULL, 0);
    long rows;
    CHECK(f != NULL && read_to_the_end(f, &rows) == REPLAY_BAD && rows == FIXTURE_ROWS);
    if (f) fclose(f);
}

int main(void) {
    RUN(the_python_fixture_reads_back_field_by_field);
    RUN(a_file_that_is_not_a_replay_file_is_refused);
    RUN(a_non_finite_value_is_a_sensor_fault_and_the_rows_after_it_still_read);
    RUN(a_time_that_is_not_finite_is_bad);
    RUN(a_time_that_does_not_increase_is_bad);
    RUN(a_short_row_is_bad);
    RUN(fewer_rows_than_the_header_says_is_bad);
    RUN(bytes_after_the_last_row_are_bad);
    return check_report();
}
