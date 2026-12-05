/* Replay files: what sensord plays (spec: Data; ADR-0008). The layout is documented, field by
 * field, in model/replay_file.py, which writes them; the offsets below follow that table. Plain C
 * with no QNX headers, so the host tools and tests use the same reader as sensord. */
#ifndef HEADSTART_REPLAY_FILE_H
#define HEADSTART_REPLAY_FILE_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

/* The layout: a 104-byte header, then sample_count rows of four little-endian float32 values. */
enum {
    REPLAY_HEADER_BYTES = 104,
    REPLAY_ROW_BYTES = 16,
    REPLAY_AT_MAGIC = 0,         /* "HSR1" */
    REPLAY_AT_VERSION = 4,       /* uint16, 1 */
    REPLAY_AT_FLAGS = 6,         /* uint16, bit 0: ends early */
    REPLAY_AT_RATE = 8,          /* float32, nominal sample rate, Hz */
    REPLAY_AT_COUNT = 12,        /* uint32, rows */
    REPLAY_AT_START = 16,        /* float64, unix time of the first sample */
    REPLAY_AT_ORIGIN = 24,       /* float64, unix time of the earthquake's origin, or 0 */
    REPLAY_AT_AXES = 32,         /* 4 bytes, vertical axis first, NUL-padded */
    REPLAY_AT_UNITS = 36,        /* 4 bytes, "gal" NUL-padded */
    REPLAY_AT_ID = 40,           /* 64 bytes, NUL-padded */
    REPLAY_FLAG_ENDS_EARLY = 1,
};

typedef struct {
    char recording_id[65];       /* NUL-terminated: earthquake id / device id */
    float nominal_rate_hz;
    uint32_t sample_count;
    double start_unix;           /* time of the first sample */
    double origin_unix;          /* the earthquake's origin; 0 when there is none */
    char axes[4];                /* axis names in stored order, vertical first */
    bool ends_early;             /* it stops before the requested window ends */
} replay_header;

/* Private state: use the functions below. */
typedef struct {
    FILE *f;
    replay_header header;
    uint32_t rows_read;
    float last_t;
} replay_reader;

typedef enum {
    REPLAY_ROW,   /* one sample was read: finite, and later than the one before */
    REPLAY_FAULT, /* one row was read, later than the one before, but a value is not finite: a
                     sensor fault. The sample must not be used; the rows after it still read */
    REPLAY_END,   /* every row the header promises was read, and nothing follows them */
    REPLAY_BAD,   /* the file breaks a rule of the format: it cannot be trusted from here on */
} replay_status;

/* Reads and checks the header. Returns false, with a reason in *why, if the file is not a
 * version 1 replay file in gal. */
bool replay_open(replay_reader *r, FILE *f, const char **why);

/* The next sample: its time in seconds after the first sample, then vertical and the two
 * horizontal axes in gal. On REPLAY_FAULT, *t is the row's time and sample is not to be used. */
replay_status replay_next(replay_reader *r, float *t, float sample[3]);

#endif
