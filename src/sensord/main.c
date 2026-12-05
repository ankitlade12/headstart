/* sensord: replays one replay file into the trusted path (spec: How it works, Sense; ADR-0009).
 * Each sample goes to detectd at its own recorded time, on absolute deadlines from a timer that
 * delivers a pulse, so the replay never drifts. A sample with a value that is not finite is a
 * sensor fault: it gets a FAULT line at its time and never reaches detectd, and the replay goes
 * on. A row that breaks the replay file's other rules ends the replay. QNX only.
 *
 * Usage: sensord REPLAY.hsr START_NS [--resume]   (the supervisor runs it)
 *   START_NS  the monotonic time the first sample is due; the supervisor picks it a little ahead
 *   --resume  sensord was restarted during this replay (ADR-0006): it resumes at its wall-clock
 *             position, skipping the rows whose time passed while it was down
 * Exits 0 when every row was replayed, 1 otherwise. */
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include <sys/neutrino.h>
#include <sys/siginfo.h>

#include "common/ipc.h"
#include "common/log.h"
#include "common/protocol.h"
#include "common/replay_file.h"
#include "sensord/replay_log.h"

#define CONNECT_TIMEOUT_S 5.0 /* how long to wait for detectd to attach its name, or come back */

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

static int usage(const char *argv0) {
    fprintf(stderr, "usage: %s REPLAY.hsr START_NS [--resume]\n", argv0);
    return 2;
}

int main(int argc, char **argv) {
    bool resume = argc == 4 && strcmp(argv[3], "--resume") == 0;
    if (argc != 3 && !resume) return usage(argv[0]);
    char *end;
    errno = 0;
    const uint64_t start_ns = strtoull(argv[2], &end, 10);
    if (errno != 0 || *end != '\0' || start_ns == 0) return usage(argv[0]);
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
    ipc_client detectd;
    if (!ipc_client_open(&detectd, HS_DETECTD_NAME, CONNECT_TIMEOUT_S)) return 1;

    /* On a resume, the rows due before now passed while sensord was down: they are skipped. */
    const uint64_t resumed_ns = clock_gettime_mon_ns();
    const double resumed_t = resume && resumed_ns > start_ns ? (resumed_ns - start_ns) / 1e9 : 0.0;
    replay_log_start(log_line, resumed_t, &reader.header, start_ns);
    hs_sample_msg msg = {.type = HS_MSG_SAMPLE};
    float t = 0.0f, last_t = 0.0f; /* the row just read; the last row gone through */
    long rows = 0;
    replay_status status;
    while ((status = replay_next(&reader, &t, msg.sample)) == REPLAY_ROW ||
           status == REPLAY_FAULT) {
        const uint64_t due_ns = start_ns + (uint64_t)llround((double)t * 1e9);
        if (resume && due_ns < resumed_ns) { /* it fell due while sensord was down */
            last_t = t;
            rows++;
            continue;
        }
        err = wait_until(&timer, due_ns);
        if (err != EOK) {
            fprintf(stderr, "sensord: deadline timer: %s\n", strerror(err));
            return 1;
        }
        if (status == REPLAY_FAULT) { /* a sensor fault: the sample never reaches detectd */
            replay_log_fault(log_line, t, rows);
        } else {
            msg.index = (uint32_t)rows;
            msg.t_s = t;
            if (!ipc_send(&detectd, &msg, sizeof msg, CONNECT_TIMEOUT_S)) return 1;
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
