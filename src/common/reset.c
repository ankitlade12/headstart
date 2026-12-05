#include "common/reset.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "common/ipc.h"
#include "common/protocol.h"

bool reset_send(double timeout_s) {
    static const struct {
        const char *name;
        int priority;
    } servers[] = {
        {HS_DETECTD_NAME, HS_DETECTD_PRIORITY},
        {HS_ACTIOND_NAME, HS_ACTIOND_PRIORITY},
    };
    enum { SERVERS = sizeof servers / sizeof servers[0] };
    int coid[SERVERS];
    for (int i = 0; i < SERVERS; i++) {
        coid[i] = ipc_connect(servers[i].name, timeout_s);
        if (coid[i] == -1) {
            while (i-- > 0) name_close(coid[i]);
            return false;
        }
    }
    /* Between replays no sample flows, so the order the two servers take their pulse in does not
     * matter; within a replay, the Reset ends the Event wherever it falls (ADR-0004). */
    bool sent = true;
    for (int i = 0; i < SERVERS; i++) {
        if (MsgSendPulse(coid[i], servers[i].priority, HS_PULSE_RESET, 0) == -1) {
            fprintf(stderr, "reset: MsgSendPulse to %s: %s\n", servers[i].name, strerror(errno));
            sent = false;
        }
        name_close(coid[i]);
    }
    return sent;
}
