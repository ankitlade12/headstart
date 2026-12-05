/* statusd: the status file and the reset devctl (spec: System architecture). A resource manager at
 * /dev/headstart/status: reading it shows each action's latch, taken from the latch store, which
 * statusd maps read-only and never locks, so actiond never waits on it (ADR-0006). Each open reads
 * one copy of the latches, taken at its first read, so no read mixes two states. A devctl on it
 * sends the Reset, the same as `hsctl reset`. statusd runs below every other Headstart process and
 * receives on an ordinary channel: its clients, the shell among them, rank above it, so priority
 * inheritance lifts it while it serves them (ADR-0007). QNX only.
 *
 * Usage: statusd   (the supervisor starts it) */
struct status_ocb;
#define IOFUNC_OCB_T struct status_ocb /* both before <sys/iofunc.h>, which ipc.h includes */
#define RESMGR_OCB_T struct status_ocb

#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <sys/iofunc.h> /* before <sys/dispatch.h> (docs/research/qnx-8-platform.md, fact 18) */
#include <sys/dispatch.h>
#include <sys/stat.h>

#include "common/ipc.h"
#include "common/latch_store.h"
#include "common/protocol.h"
#include "common/reset.h"
#include "statusd/status_text.h"

#define WAIT_FOR_STORE_S 5.0 /* actiond creates the latch store; statusd may start first */

/* One open of the status file, with the text its first read took. */
typedef struct status_ocb {
    iofunc_ocb_t hdr; /* first, as the iofunc layer needs */
    bool taken;
    size_t length;
    char text[STATUS_TEXT_BYTES];
} status_ocb;

static const latch_store *store;

static IOFUNC_OCB_T *ocb_calloc(resmgr_context_t *ctp, IOFUNC_ATTR_T *attr) {
    (void)ctp;
    (void)attr;
    return calloc(1, sizeof(status_ocb));
}

static void ocb_free(IOFUNC_OCB_T *ocb) { free(ocb); }

static int io_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, &ocb->hdr, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    if (!ocb->taken) {
        latches now;
        latch_store_read(store, &now);
        ocb->length = status_text(ocb->text, sizeof ocb->text, &now);
        ocb->taken = true;
    }
    const size_t offset =
        ocb->hdr.offset < (off_t)ocb->length ? (size_t)ocb->hdr.offset : ocb->length;
    size_t nbytes = ocb->length - offset;
    if (nbytes > _IO_READ_GET_NBYTES(msg)) nbytes = _IO_READ_GET_NBYTES(msg);
    ocb->hdr.offset += (off_t)nbytes;
    _IO_SET_READ_NBYTES(ctp, nbytes);
    SETIOV(ctp->iov, ocb->text + offset, nbytes); /* the OCB outlives the reply */
    return _RESMGR_NPARTS(nbytes ? 1 : 0);
}

static int io_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_devctl_default(ctp, msg, &ocb->hdr);
    if (status != _RESMGR_DEFAULT) return status;
    if (msg->i.dcmd != HS_DCMD_RESET) return ENOSYS;
    if (!(ocb->hdr.ioflag & _IO_FLAG_WR)) return EPERM; /* a Reset changes things: open to write */
    if (!reset_send(RESET_WAIT_S)) return EAGAIN;
    memset(&msg->o, 0, sizeof msg->o);
    return _RESMGR_PTR(ctp, &msg->o, sizeof msg->o);
}

int main(void) {
    store = latch_store_open_readonly(WAIT_FOR_STORE_S);
    if (!store) return 1;
    dispatch_t *dpp = dispatch_create(); /* an ordinary channel: priority inheritance stays */
    if (!dpp) {
        perror("statusd: dispatch_create");
        return 1;
    }
    /* resmgr_attach and the attribute keep pointers to these, so they are static. */
    static resmgr_connect_funcs_t connect_funcs;
    static resmgr_io_funcs_t io_funcs;
    static iofunc_funcs_t ocb_funcs = {
        .nfuncs = _IOFUNC_NFUNCS, .ocb_calloc = ocb_calloc, .ocb_free = ocb_free};
    static iofunc_mount_t mount = {.funcs = &ocb_funcs};
    static iofunc_attr_t attr;
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs);
    io_funcs.read = io_read;
    io_funcs.read64 = io_read;
    io_funcs.devctl = io_devctl;
    iofunc_attr_init(&attr, S_IFNAM | 0644, NULL, NULL);
    attr.mount = &mount;
    resmgr_attr_t resmgr_attr = {.nparts_max = 1, .msg_max_size = 2048};
    if (resmgr_attach(dpp, &resmgr_attr, HS_STATUS_PATH, _FTYPE_ANY, 0, &connect_funcs, &io_funcs,
                      &attr) == -1) {
        fprintf(stderr, "statusd: resmgr_attach %s: %s\n", HS_STATUS_PATH, strerror(errno));
        return 1;
    }
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    if (!ctp) {
        perror("statusd: dispatch_context_alloc");
        return 1;
    }
    ipc_report_ready();
    for (;;) {
        dispatch_context_t *ready = dispatch_block(ctp);
        if (!ready) {
            if (errno == EINTR) continue;
            perror("statusd: dispatch_block");
            return 1;
        }
        ctp = ready;
        dispatch_handler(ctp);
    }
}
