/* hsctl: commands to Headstart on the target (spec: Repository layout, tools).
 *   hsctl reset                   the Reset (ADR-0004): clears every latch and re-arms the trigger
 *   hsctl reset --via-status      the same Reset, sent by statusd: the devctl on its file
 *   hsctl replay [--reset] FILE   asks the supervisor to replay a replay file and waits until the
 *                                 replay ends, so the supervisor can restart a killed sensord
 *                                 where the replay stands (ADR-0006); with --reset, the
 *                                 supervisor sends the Reset first, and refuses while another
 *                                 replay is under way
 * Exits 0 on success; for replay, with sensord's exit status: 0 when every row was replayed, 1
 * otherwise. 2 on a usage error, 3 if a process cannot be reached or refuses. QNX only. */
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include <fcntl.h>
#include <time.h>
#include <unistd.h>

#include "common/ipc.h"
#include "common/protocol.h"
#include "common/reset.h"

#define CONNECT_TIMEOUT_S 5.0

static int replay(const char *path, bool reset_first) {
    hs_replay_msg msg = {.type = HS_MSG_REPLAY, .reset_first = reset_first};
    if (strlen(path) >= sizeof msg.path) {
        fprintf(stderr, "hsctl: the path is longer than %zu bytes\n", sizeof msg.path - 1);
        return 2;
    }
    strcpy(msg.path, path);
    int supervisor = ipc_connect(HS_SUPERVISOR_NAME, CONNECT_TIMEOUT_S);
    if (supervisor == -1) return 3;
    hs_replay_reply reply;
    if (MsgSend(supervisor, &msg, sizeof msg, &reply, sizeof reply) == -1) {
        fprintf(stderr, "hsctl: replay %s: %s\n", path,
                errno == EBUSY     ? "a replay is already under way"
                : errno == EAGAIN ? "the Reset could not reach detectd and actiond"
                                  : strerror(errno));
        return 3;
    }
    return reply.status;
}

/* The Reset through statusd's devctl, waiting for statusd if it is restarting. */
static int reset_via_status(void) {
    const struct timespec pause = {.tv_nsec = 50 * 1000 * 1000};
    int fd = -1;
    for (double waited_s = 0.0; waited_s < RESET_WAIT_S; waited_s += 0.05) {
        fd = open(HS_STATUS_PATH, O_WRONLY);
        if (fd != -1 || errno != ENOENT) break;
        nanosleep(&pause, NULL);
    }
    if (fd == -1) {
        fprintf(stderr, "hsctl: %s: %s\n", HS_STATUS_PATH, strerror(errno));
        return 3;
    }
    int err = devctl(fd, HS_DCMD_RESET, NULL, 0, NULL);
    close(fd);
    if (err != EOK) {
        fprintf(stderr, "hsctl: the reset devctl: %s\n", strerror(err));
        return 3;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "reset") == 0) return reset_send(RESET_WAIT_S) ? 0 : 3;
    if (argc == 3 && strcmp(argv[1], "reset") == 0 && strcmp(argv[2], "--via-status") == 0)
        return reset_via_status();
    if (argc == 3 && strcmp(argv[1], "replay") == 0) return replay(argv[2], false);
    if (argc == 4 && strcmp(argv[1], "replay") == 0 && strcmp(argv[2], "--reset") == 0)
        return replay(argv[3], true);
    fprintf(stderr, "usage: %s reset [--via-status] | replay [--reset] REPLAY.hsr\n", argv[0]);
    return 2;
}
