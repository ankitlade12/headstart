/* supervisor: starts the trusted path's servers and statusd at their priorities, restarts any
 * process that dies, and runs each replay's sensord (spec: System architecture; ADR-0006). It
 * learns of a death from the kernel, through waitid() in a reaper thread, never from heartbeats.
 * It writes SPAWN for each start and RESTART for each restart, with down_ms: from the death to the
 * process being back. A restarted server says when it serves again, with a pulse (ipc_report_ready),
 * so the supervisor never waits on any of them; sensord is back once started. A process that dies within a second of being
 * started is started again a second later, not at once, so a process that cannot start does not
 * spin. QNX only.
 *
 * A replay is asked for with `hsctl replay [--reset] FILE`; with --reset, which run_demo uses, the
 * supervisor sends the Reset first, and never during another replay. It then picks the replay's
 * start, the
 * monotonic time its first sample is due, a little ahead so sensord can start first, and runs
 * `sensord FILE START_NS`. A sensord that a signal kills is started again with the same file and
 * start and --resume, so it resumes at its wall-clock position. When sensord exits by itself, the
 * replay is over and the supervisor answers hsctl with sensord's exit status.
 *
 * Usage: supervisor   (post_start runs it at HS_SUPERVISOR_PRIORITY) */
#include <errno.h>
#include <pthread.h>
#include <semaphore.h>
#include <spawn.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#include <sys/neutrino.h>
#include <sys/siginfo.h>
#include <sys/wait.h>

#include "common/ipc.h"
#include "common/log.h"
#include "common/protocol.h"
#include "common/reset.h"
#include "supervisor/supervisor_log.h"

#define REPLAY_LEAD_NS 250000000u     /* from a replay request to its start: sensord starts first */
#define QUICK_DEATH_NS 1000000000u    /* a death this soon after a start waits for a retry */
#define REPLAY_RESET_WAIT_S 1.0       /* how long the Reset before a replay may wait */
#define DEATHS 8                      /* deaths the reaper can hold for the main loop */

extern char **environ;

typedef struct {
    const char *name;
    bool serves;             /* it reports ready when it serves (not sensord, which serves none) */
    int priority;            /* SCHED_FIFO */
    pid_t pid;               /* 0 while it is not running */
    uint64_t started_ns;
    uint64_t died_ns;        /* when it died, which a restart's down_ms counts from */
    bool restarting;         /* started again after a death, and not yet reported ready */
    timer_t retry;           /* pulses HS_PULSE_RETRY to start it again */
} child;

enum { ACTIOND, DETECTD, STATUSD, SENSORD, CHILDREN };

static child children[CHILDREN] = {
    [ACTIOND] = {.name = "actiond", .serves = true, .priority = HS_ACTIOND_PRIORITY},
    [DETECTD] = {.name = "detectd", .serves = true, .priority = HS_DETECTD_PRIORITY},
    [STATUSD] = {.name = "statusd", .serves = true, .priority = HS_STATUSD_PRIORITY},
    [SENSORD] = {.name = "sensord", .priority = HS_SENSORD_PRIORITY},
};

/* The replay under way, if any. */
static struct {
    bool active;
    char path[HS_PATH_BYTES];
    uint64_t start_ns; /* the replay's start: sample t is due at start_ns + t */
    rcvid_t client;    /* hsctl, waiting for the replay to end; 0 once answered */
} replay;

/* The deaths the reaper saw, each with the time it saw it, until the main loop takes them. */
static struct {
    pthread_mutex_t lock;
    struct {
        pid_t pid;
        uint64_t died_ns;
    } seen[DEATHS];
} deaths = {.lock = PTHREAD_MUTEX_INITIALIZER};

static sem_t have_children; /* posted at each start; the reaper waits on it while it has none */
static int self_coid;       /* the supervisor's connection to its own channel, for pulses */

/* The replay time now, for the supervisor's lines: 0 with no replay under way. */
static double replay_t_s(void) {
    if (!replay.active) return 0.0;
    int64_t since_start_ns = (int64_t)(clock_gettime_mon_ns() - replay.start_ns);
    return since_start_ns > 0 ? (double)since_start_ns / 1e9 : 0.0;
}

/* Starts c at its priority: sensord with the replay's file and start, and --resume when it is
 * restarted; the servers with no arguments. Returns EOK or the error number. */
static int start(child *c, bool restart) {
    char path[64], start_arg[24];
    snprintf(path, sizeof path, "/system/bin/%s", c->name);
    snprintf(start_arg, sizeof start_arg, "%llu", (unsigned long long)replay.start_ns);
    char *argv[] = {(char *)c->name, NULL, NULL, NULL, NULL};
    if (c == &children[SENSORD]) {
        argv[1] = replay.path;
        argv[2] = start_arg;
        argv[3] = restart ? "--resume" : NULL;
    }
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    struct sched_param param = {.sched_priority = c->priority};
    posix_spawnattr_setschedpolicy(&attr, SCHED_FIFO);
    posix_spawnattr_setschedparam(&attr, &param);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSCHEDULER);
    int err = posix_spawn(&c->pid, path, NULL, &attr, argv, environ);
    posix_spawnattr_destroy(&attr);
    if (err != EOK) {
        c->pid = 0;
        fprintf(stderr, "supervisor: posix_spawn %s: %s\n", path, strerror(err));
        return err;
    }
    c->started_ns = clock_gettime_mon_ns();
    sem_post(&have_children);
    return EOK;
}

/* Starts c for the first time and writes its SPAWN line. */
static int launch(child *c) {
    int err = start(c, false);
    if (err == EOK) supervisor_log_spawn(log_line, 0.0, c->name);
    return err;
}

/* Starts c again a second from now. */
static void retry_later(child *c) {
    timer_settime(c->retry, 0, &(struct itimerspec){.it_value.tv_sec = 1}, NULL);
}

/* Its RESTART line: it is back. */
static void log_back(child *c) {
    c->restarting = false;
    supervisor_log_restart(log_line, replay_t_s(), c->name,
                           (double)(clock_gettime_mon_ns() - c->died_ns) / 1e6);
}

/* Starts c again after its death. A server's RESTART line waits for its ready pulse; sensord's
 * is written at once. If it cannot be started, it is tried again a second later. */
static void restart(child *c) {
    c->restarting = true;
    if (start(c, true) != EOK) {
        retry_later(c);
        return;
    }
    if (!c->serves) log_back(c);
}

/* A server reports it serves again. */
static void on_ready(pid_t pid) {
    for (int i = 0; i < CHILDREN; i++)
        if (children[i].pid == pid && children[i].restarting) log_back(&children[i]);
}

/* Waits for each child's death and pulses the supervisor with its pid, after noting the time. */
static void *reap(void *unused) {
    (void)unused;
    for (;;) {
        siginfo_t si;
        if (waitid(P_ALL, 0, &si, WEXITED) == -1) {
            if (errno == ECHILD) sem_wait(&have_children); /* no child until the next start */
            continue;
        }
        const uint64_t died_ns = clock_gettime_mon_ns();
        pthread_mutex_lock(&deaths.lock);
        for (int i = 0; i < DEATHS; i++)
            if (deaths.seen[i].pid == 0) {
                deaths.seen[i].pid = si.si_pid;
                deaths.seen[i].died_ns = died_ns;
                break;
            }
        pthread_mutex_unlock(&deaths.lock);
        int code = si.si_code != CLD_EXITED ? HS_PULSE_CHILD_KILLED
                   : si.si_status == 0      ? HS_PULSE_CHILD_EXITED
                                            : HS_PULSE_CHILD_FAILED;
        while (MsgSendPulse(self_coid, HS_SUPERVISOR_PRIORITY, code, si.si_pid) == -1) {
            perror("supervisor: MsgSendPulse"); /* a lost pulse would lose a restart: retry */
            nanosleep(&(struct timespec){.tv_nsec = 10000000}, NULL);
        }
    }
    return NULL;
}

/* When the reaper saw pid die; now if it holds no record of it. */
static uint64_t died_at(pid_t pid) {
    uint64_t died_ns = clock_gettime_mon_ns();
    pthread_mutex_lock(&deaths.lock);
    for (int i = 0; i < DEATHS; i++)
        if (deaths.seen[i].pid == pid) {
            died_ns = deaths.seen[i].died_ns;
            deaths.seen[i].pid = 0;
            break;
        }
    pthread_mutex_unlock(&deaths.lock);
    return died_ns;
}

static void end_replay(int32_t status) {
    if (replay.client != 0) {
        const hs_replay_reply reply = {.status = status};
        MsgReply(replay.client, EOK, &reply, sizeof reply);
    }
    replay.client = 0;
    replay.active = false;
}

/* A child died: restart it, unless it was sensord ending its replay by itself. */
static void on_death(pid_t pid, int code) {
    const uint64_t died_ns = died_at(pid);
    child *c = NULL;
    for (int i = 0; i < CHILDREN; i++)
        if (children[i].pid == pid) c = &children[i];
    if (!c) return; /* not one of ours */
    c->pid = 0;
    if (!c->restarting) c->died_ns = died_ns; /* a death while restarting: down since the first */
    if (c == &children[SENSORD] && code != HS_PULSE_CHILD_KILLED) {
        end_replay(code == HS_PULSE_CHILD_EXITED ? 0 : 1);
        return;
    }
    if (died_ns - c->started_ns < QUICK_DEATH_NS) { /* it could not start, so do not spin */
        fprintf(stderr, "supervisor: %s died %.0f ms after it started; retrying in 1 s\n",
                c->name, (double)(died_ns - c->started_ns) / 1e6);
        retry_later(c);
        return;
    }
    restart(c);
}

static void on_retry(child *c) {
    if (c->pid != 0) return; /* already running again */
    if (c == &children[SENSORD] && !replay.active) return;
    restart(c);
}

static void on_replay_request(rcvid_t rcvid, const hs_replay_msg *m) {
    if (replay.active) {
        MsgError(rcvid, EBUSY);
        return;
    }
    if (memchr(m->path, '\0', sizeof m->path) == NULL) {
        MsgError(rcvid, ENAMETOOLONG);
        return;
    }
    if (m->reset_first && !reset_send(REPLAY_RESET_WAIT_S)) {
        MsgError(rcvid, EAGAIN);
        return;
    }
    strcpy(replay.path, m->path);
    replay.start_ns = clock_gettime_mon_ns() + REPLAY_LEAD_NS;
    replay.client = rcvid; /* answered when the replay ends */
    replay.active = true;
    int err = launch(&children[SENSORD]);
    if (err != EOK) {
        replay.client = 0;
        replay.active = false;
        MsgError(rcvid, err);
    }
}

static void on_pulse(const struct _pulse *p) {
    switch (p->code) {
    case HS_PULSE_CHILD_EXITED:
    case HS_PULSE_CHILD_FAILED:
    case HS_PULSE_CHILD_KILLED: on_death((pid_t)p->value.sival_int, p->code); break;
    case HS_PULSE_RETRY:
        if (p->value.sival_int >= 0 && p->value.sival_int < CHILDREN)
            on_retry(&children[p->value.sival_int]);
        break;
    case HS_PULSE_READY: on_ready((pid_t)p->value.sival_int); break;
    case _PULSE_CODE_UNBLOCK: /* hsctl wants to stop waiting, on a signal: the replay goes on */
        if (replay.client != 0 && (rcvid_t)p->value.sival_long == replay.client) {
            MsgError(replay.client, EINTR);
            replay.client = 0;
        }
        break;
    default: break;
    }
}

/* Each child's retry timer: a one-shot that pulses the supervisor with the child's index. */
static bool create_retry_timers(void) {
    for (int i = 0; i < CHILDREN; i++) {
        struct sigevent ev;
        SIGEV_PULSE_INT_INIT(&ev, self_coid, HS_SUPERVISOR_PRIORITY, HS_PULSE_RETRY, i);
        if (timer_create(CLOCK_MONOTONIC, &ev, &children[i].retry) == -1) {
            perror("supervisor: timer_create");
            return false;
        }
    }
    return true;
}

int main(void) {
    if (!log_open("supervisor")) return 1;
    if (sem_init(&have_children, 0, 0) == -1) {
        perror("supervisor: sem_init");
        return 1;
    }
    name_attach_t *att = ipc_serve(HS_SUPERVISOR_NAME);
    if (!att) return 1;
    self_coid = ConnectAttach(0, 0, att->chid, _NTO_SIDE_CHANNEL, 0);
    if (self_coid == -1) {
        perror("supervisor: ConnectAttach");
        return 1;
    }
    if (!create_retry_timers()) return 1;
    for (int i = ACTIOND; i <= STATUSD; i++) /* actiond first: detectd and statusd need it */
        if (launch(&children[i]) != EOK) return 1;
    pthread_t reaper;
    int err = pthread_create(&reaper, NULL, reap, NULL); /* at the supervisor's priority */
    if (err != EOK) {
        fprintf(stderr, "supervisor: pthread_create: %s\n", strerror(err));
        return 1;
    }
    for (;;) {
        hs_received rx;
        rcvid_t rcvid = ipc_next(att->chid, &rx);
        if (rcvid == -1) {
            perror("supervisor: MsgReceive");
            return 1;
        }
        if (rcvid == 0)
            on_pulse(&rx.pulse);
        else if (rx.type == HS_MSG_REPLAY)
            on_replay_request(rcvid, &rx.replay);
        else
            MsgError(rcvid, ENOSYS);
    }
}
