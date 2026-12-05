#include "common/ipc.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#include <sys/iomsg.h>

#include "common/protocol.h"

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

int ipc_connect(const char *name, double timeout_s) {
    const struct timespec pause = {.tv_nsec = 50 * 1000 * 1000};
    for (double waited_s = 0.0;; waited_s += 0.05) {
        int coid = name_open(name, 0);
        if (coid != -1) return coid;
        if (errno != ENOENT || waited_s >= timeout_s) { /* ENOENT: not attached yet */
            fprintf(stderr, "name_open %s: %s\n", name, strerror(errno));
            return -1;
        }
        nanosleep(&pause, NULL);
    }
}

/* Anything that can arrive on a trusted-path channel. */
typedef union {
    struct _pulse pulse;
    uint16_t type;
    hs_sample_msg sample;
    hs_detector_output_msg detector_output;
} received;

int ipc_receive(int chid, uint16_t type, void *msg, size_t bytes) {
    if (bytes != hs_message_bytes(type)) {
        errno = EINVAL;
        return -1;
    }
    for (;;) {
        received rx;
        struct _msg_info info;
        rcvid_t rcvid = MsgReceive(chid, &rx, sizeof rx, &info);
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (rcvid == 0) { /* a pulse: never replied to */
            if (rx.pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(rx.pulse.scoid);
            continue;
        }
        if (rx.type == _IO_CONNECT) { /* name_open() may send one */
            MsgReply(rcvid, EOK, NULL, 0);
        } else if (rx.type != type) {
            MsgError(rcvid, ENOSYS);
        } else if ((size_t)info.msglen < bytes) {
            MsgError(rcvid, EBADMSG);
        } else {
            memcpy(msg, &rx, bytes);
            MsgReply(rcvid, EOK, NULL, 0); /* before the work: the sender is never held */
            return 0;
        }
    }
}
