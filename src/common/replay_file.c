#include "common/replay_file.h"

#include <math.h>
#include <string.h>

/* The file is little-endian; reading byte by byte keeps the reader independent of the host. */
static uint32_t le32(const unsigned char *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static unsigned le16(const unsigned char *p) { return (unsigned)p[0] | (unsigned)p[1] << 8; }

static float le_float(const unsigned char *p) {
    uint32_t u = le32(p);
    float f;
    memcpy(&f, &u, sizeof f);
    return f;
}

static double le_double(const unsigned char *p) {
    uint64_t u = (uint64_t)le32(p) | (uint64_t)le32(p + 4) << 32;
    double d;
    memcpy(&d, &u, sizeof d);
    return d;
}

bool replay_open(replay_reader *r, FILE *f, const char **why) {
    unsigned char b[REPLAY_HEADER_BYTES];
    if (fread(b, 1, sizeof b, f) != sizeof b) {
        *why = "too short for a replay header";
        return false;
    }
    if (memcmp(b + REPLAY_AT_MAGIC, "HSR1", 4) != 0 || le16(b + REPLAY_AT_VERSION) != 1 ||
        memcmp(b + REPLAY_AT_UNITS, "gal\0", 4) != 0) {
        *why = "not a version 1 replay file in gal";
        return false;
    }
    *r = (replay_reader){
        .f = f,
        .header = {
            .nominal_rate_hz = le_float(b + REPLAY_AT_RATE),
            .sample_count = le32(b + REPLAY_AT_COUNT),
            .start_unix = le_double(b + REPLAY_AT_START),
            .origin_unix = le_double(b + REPLAY_AT_ORIGIN),
            .ends_early = (le16(b + REPLAY_AT_FLAGS) & REPLAY_FLAG_ENDS_EARLY) != 0,
        },
    };
    memcpy(r->header.axes, b + REPLAY_AT_AXES, 3);
    memcpy(r->header.recording_id, b + REPLAY_AT_ID, 64);
    const replay_header *h = &r->header;
    if (!(h->nominal_rate_hz > 0.0f) || !isfinite(h->nominal_rate_hz) || strlen(h->axes) != 3) {
        *why = "the sample rate or the axes are not valid";
        return false;
    }
    return true;
}

replay_status replay_next(replay_reader *r, float *t, float sample[3]) {
    if (r->rows_read == r->header.sample_count)
        return fgetc(r->f) == EOF ? REPLAY_END : REPLAY_BAD;
    unsigned char b[REPLAY_ROW_BYTES];
    if (fread(b, 1, sizeof b, r->f) != sizeof b) return REPLAY_BAD;
    *t = le_float(b);
    bool in_order = r->rows_read == 0 ? *t == 0.0f : *t > r->last_t;
    if (!isfinite(*t) || !in_order) return REPLAY_BAD;
    r->last_t = *t;
    r->rows_read++;
    bool finite = true;
    for (int k = 0; k < 3; k++) {
        sample[k] = le_float(b + 4 + 4 * k);
        finite = finite && isfinite(sample[k]);
    }
    return finite ? REPLAY_ROW : REPLAY_FAULT;
}
