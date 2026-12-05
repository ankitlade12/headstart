/* sensord: replays one replay file into the trusted path (spec: How it works, Sense; ADR-0009).
 * Each sample goes to detectd at its own recorded time, on absolute deadlines from a timer that
 * delivers a pulse, so the replay never drifts. A sample with a value that is not finite is a
 * sensor fault: it gets a FAULT line at its time and never reaches detectd, and the replay goes
 * on. A row that breaks the replay file's other rules ends the replay. QNX only.
 *
 * Usage: sensord REPLAY.hsr
 * Exits 0 when every row was replayed, 1 otherwise. */
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#include <sys/neutrino.h>
#include <sys/siginfo.h>

#include "common/ipc.h"
#include "common/log.h"
#include "common/protocol.h"
#include "common/replay_file.h"
#include "sensord/replay_log.h"

#define CONNECT_TIMEOUT_S 5.0 /* how long to wait for detectd to attach its name */

/* A timer on the monotonic clock that pulses this thread when an absolute deadline comes. */
typedef struct {
    int chid;
    timer_t timer;
} deadline_timer;

/* Returns EOK, or the error number. */
static int deadline_timer_open(deadline_timer *dt) {
    dt->chid = ChannelCreate(_NTO_CHF_PRIVATE);
    if (dt->chid == -1) return errno;
    int coid = ConnectAttach(0, 0, dt->chid, _NTO_SIDE_CHANNEL, 0);
    if (coid == -1) return errno;
    /* The pulse carries this thread's own priority, given explicitly (ADR-0007). */
    struct sched_param param;
    int policy;
    int err = pthread_getschedparam(pthread_self(), &policy, &param);
    if (err != EOK) return err;
    struct sigevent ev;
    SIGEV_PULSE_INT_INIT(&ev, coid, param.sched_priority, HS_PULSE_SAMPLE_DUE, 0);
    return timer_create(CLOCK_MONOTONIC, &ev, &dt->timer) == 0 ? EOK : errno;
}

/* Waits until the monotonic clock reaches deadline_ns; a deadline already past returns at once.
 * Returns EOK, or the error number. */
static int wait_until(const deadline_timer *dt, uint64_t deadline_ns) {
    struct itimerspec at = {
        .it_value = {.tv_sec = (time_t)(deadline_ns / 1000000000u),
                     .tv_nsec = (long)(deadline_ns % 1000000000u)},
    };
    if (timer_settime(dt->timer, TIMER_ABSTIME, &at, NULL) == -1) return errno;
    for (;;) {
        struct _pulse pulse;
        if (MsgReceivePulse(dt->chid, &pulse, sizeof pulse, NULL) == -1) {
            if (errno == EINTR) continue;
            return errno;
        }
        if (pulse.code == HS_PULSE_SAMPLE_DUE) return EOK;
    }
}

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s REPLAY.hsr\n", argv[0]);
        return 2;
    }
    const char *path = argv[1];
    if (!log_open("sensord")) return 1;
    FILE *f = fopen(path, "rb");
    if (!f) {
        fprintf(stderr, "sensord: %s: %s\n", path, strerror(errno));
        return 1;
    }
    replay_reader reader;
    const char *why = "";
    if (!replay_open(&reader, f, &why)) {
        fprintf(stderr, "sensord: %s: %s\n", path, why);
        return 1;
    }
    if (reader.header.nominal_rate_hz != HS_SAMPLE_RATE_HZ) {
        fprintf(stderr, "sensord: %s: recorded at %g Hz; the trusted path runs at %g Hz\n", path,
                reader.header.nominal_rate_hz, HS_SAMPLE_RATE_HZ);
        return 1;
    }
    deadline_timer timer;
    int err = deadline_timer_open(&timer);
    if (err != EOK) {
        fprintf(stderr, "sensord: deadline timer: %s\n", strerror(err));
        return 1;
    }
    int detectd = ipc_connect(HS_DETECTD_NAME, CONNECT_TIMEOUT_S);
    if (detectd == -1) return 1;

    replay_log_start(log_line, &reader.header);
    const uint64_t start_ns = clock_gettime_mon_ns();
    hs_sample_msg msg = {.type = HS_MSG_SAMPLE};
    float t = 0.0f, last_t = 0.0f; /* the row just read; the last row replayed */
    long rows = 0;
    replay_status status;
    while ((status = replay_next(&reader, &t, msg.sample)) == REPLAY_ROW ||
           status == REPLAY_FAULT) {
        err = wait_until(&timer, start_ns + (uint64_t)llround((double)t * 1e9));
        if (err != EOK) {
            fprintf(stderr, "sensord: deadline timer: %s\n", strerror(err));
            return 1;
        }
        if (status == REPLAY_FAULT) { /* a sensor fault: the sample never reaches detectd */
            replay_log_fault(log_line, t, rows);
        } else {
            msg.index = (uint32_t)rows;
            msg.t_s = t;
            if (MsgSend(detectd, &msg, sizeof msg, NULL, 0) == -1) {
                fprintf(stderr, "sensord: MsgSend to detectd: %s\n", strerror(errno));
                return 1;
            }
        }
        last_t = t;
        rows++;
    }
    replay_log_end(log_line, last_t, rows);
    if (status == REPLAY_BAD) {
        fprintf(stderr, "sensord: %s: row %ld breaks the replay file format; the replay ends\n",
                path, rows + 1);
        return 1;
    }
    return 0;
}
