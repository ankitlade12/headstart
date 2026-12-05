/* actiond: the action policy, on the trusted path (spec: How it works, Decide and Act; Action
 * policy). It serves detectd on a fixed-priority channel (ADR-0007), replies to each message at
 * once, applies each sample's measured shaking (the measured-shaking override) and forecast to the
 * latches, and writes a FIRE line for each action it fires. QNX only.
 *
 * Usage: actiond */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "actiond/actions.h"
#include "actiond/policy.h"
#include "actiond/policy_config.h"
#include "common/ipc.h"
#include "common/log.h"
#include "common/protocol.h"

int main(void) {
    if (!log_open("actiond")) return 1;
    const policy_config cfg = policy_settings();
    latches latched;
    policy_clear_latches(&latched);
    name_attach_t *att = ipc_serve(HS_ACTIOND_NAME);
    if (!att) return 1;

    for (;;) {
        hs_detector_output_msg m;
        if (ipc_receive(att->chid, HS_MSG_DETECTOR_OUTPUT, &m, sizeof m) == -1) {
            fprintf(stderr, "actiond: MsgReceive: %s\n", strerror(errno));
            return 1;
        }
        actions_on_sample(&latched, &cfg, log_line, m.t_s, m.measured_g,
                          m.window >= 0 ? &m.window_forecast : NULL);
    }
}
