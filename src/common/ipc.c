#include "common/ipc.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <sys/iomsg.h>

name_attach_t *ipc_serve(const char *name) {
    int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_UNBLOCK | _NTO_CHF_DISCONNECT);
    if (chid == -1) {
        fprintf(stderr, "%s: ChannelCreate: %s\n", name, strerror(errno));
        return NULL;
    }
    dispatch_t *dpp = dispatch_create_channel(chid, 0);
    if (!dpp) {
        fprintf(stderr, "%s: dispatch_create_channel: %s\n", name, strerror(errno));
        ChannelDestroy(chid);
        return NULL;
    }
    name_attach_t *att = name_attach(dpp, name, 0);
    if (!att) {
        fprintf(stderr, "%s: name_attach: %s\n", name, strerror(errno));
        dispatch_destroy(dpp);
    }
    return att;
}

/* name_open's errors while a server starts, or starts again after it died. */
static bool server_not_there_yet(int err) {
    return err == ENOENT || err == ESRCH || err == ECONNREFUSED;
}

int ipc_connect(const char *name, double timeout_s) {
    const double pause_s = 0.005;
    const struct timespec pause = {.tv_nsec = (long)(pause_s * 1e9)};
    for (double waited_s = 0.0;; waited_s += pause_s) {
        int coid = name_open(name, 0);
        if (coid != -1) return coid;
        if (!server_not_there_yet(errno) || waited_s >= timeout_s) {
            fprintf(stderr, "name_open %s: %s\n", name, strerror(errno));
            return -1;
        }
        nanosleep(&pause, NULL);
    }
}

bool ipc_client_open(ipc_client *c, const char *name, double timeout_s) {
    c->name = name;
    c->coid = ipc_connect(name, timeout_s);
    return c->coid != -1;
}

bool ipc_send(ipc_client *c, const void *msg, size_t bytes, double timeout_s) {
    const uint64_t deadline_ns = clock_gettime_mon_ns() + (uint64_t)(timeout_s * 1e9);
    for (;;) {
        if (MsgSend(c->coid, msg, bytes, NULL, 0) != -1) return true;
        /* ESRCH: the server died, or EBADF: its connection is gone. Either way the supervisor
         * restarts it: find the new one by its name. */
        if (errno != ESRCH && errno != EBADF) {
            fprintf(stderr, "MsgSend to %s: %s\n", c->name, strerror(errno));
            return false;
        }
        name_close(c->coid);
        const uint64_t now_ns = clock_gettime_mon_ns();
        if (now_ns >= deadline_ns) {
            fprintf(stderr, "MsgSend to %s: it did not come back within %.1f s\n", c->name,
                    timeout_s);
            return false;
        }
        c->coid = ipc_connect(c->name, (deadline_ns - now_ns) / 1e9);
        if (c->coid == -1) return false;
    }
}

void ipc_report_ready(void) {
    int coid = name_open(HS_SUPERVISOR_NAME, 0);
    if (coid == -1) return; /* started by hand: no supervisor to tell */
    MsgSendPulse(coid, HS_SUPERVISOR_PRIORITY, HS_PULSE_READY, (int)getpid());
    name_close(coid);
}

rcvid_t ipc_next(int chid, hs_received *rx) {
    for (;;) {
        struct _msg_info info;
        rcvid_t rcvid = MsgReceive(chid, rx, sizeof *rx, &info);
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (rcvid == 0) { /* a pulse: never replied to */
            if (rx->pulse.code != _PULSE_CODE_DISCONNECT) return 0;
            ConnectDetach(rx->pulse.scoid);
            continue;
        }
        size_t whole = hs_message_bytes(rx->type);
        if (rx->type == _IO_CONNECT) /* name_open() may send one */
            MsgReply(rcvid, EOK, NULL, 0);
        else if (whole == 0)
            MsgError(rcvid, ENOSYS);
        else if ((size_t)info.msglen < whole)
            MsgError(rcvid, EBADMSG);
        else
            return rcvid;
    }
}

ipc_taken ipc_accept(int chid, uint16_t type, void *msg, size_t bytes) {
    if (bytes != hs_message_bytes(type)) {
        errno = EINVAL;
        return IPC_FAILED;
    }
    for (;;) {
        hs_received rx;
        rcvid_t rcvid = ipc_next(chid, &rx);
        if (rcvid == -1) return IPC_FAILED;
        if (rcvid == 0) {
            if (rx.pulse.code == HS_PULSE_RESET) return IPC_RESET;
            continue; /* the trusted path's servers take no other pulse */
        }
        if (rx.type != type) {
            MsgError(rcvid, ENOSYS);
            continue;
        }
        memcpy(msg, &rx, bytes);
        MsgReply(rcvid, EOK, NULL, 0); /* before the work: the sender is never held */
        return IPC_MESSAGE;
    }
}
