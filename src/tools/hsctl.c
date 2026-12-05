/* hsctl: commands to Headstart on the target (spec: Repository layout, tools). `hsctl replay FILE`
 * asks the supervisor to replay a replay file and waits until the replay ends, so the supervisor
 * can restart a killed sensord where the replay stands (ADR-0006). QNX only.
 *
 * Usage: hsctl replay REPLAY.hsr
 * Exits with sensord's exit status: 0 when every row was replayed, 1 otherwise; 2 on a usage
 * error, 3 if the supervisor cannot be reached or refuses. */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "common/ipc.h"
#include "common/protocol.h"

#define CONNECT_TIMEOUT_S 5.0

static int replay(const char *path) {
    hs_replay_msg msg = {.type = HS_MSG_REPLAY};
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
                errno == EBUSY ? "a replay is already under way" : strerror(errno));
        return 3;
    }
    return reply.status;
}

int main(int argc, char **argv) {
    if (argc == 3 && strcmp(argv[1], "replay") == 0) return replay(argv[2]);
    fprintf(stderr, "usage: %s replay REPLAY.hsr\n", argv[0]);
    return 2;
}
