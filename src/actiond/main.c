/* actiond: the action policy, on the trusted path (spec: How it works, Decide and Act; Action
 * policy). It serves detectd on a fixed-priority channel (ADR-0007), replies to each message at
 * once, applies each sample's measured shaking (the measured-shaking override) and forecast to the
 * latches, and writes a FIRE line for each action it fires. The latches live in the latch store,
 * written before each FIRE line, so a restarted actiond fires no action twice; it writes the FIRE
 * line of any action latched before its line got out, so none is lost (ADR-0006). The reset
 * pulse clears every latch (ADR-0004). QNX only.
 *
 * Usage: actiond */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "actiond/actions.h"
#include "actiond/policy.h"
#include "actiond/policy_config.h"
#include "common/ipc.h"
#include "common/latch_store.h"
#include "common/log.h"
#include "common/protocol.h"

int main(void) {
    if (!log_open("actiond")) return 1;
    const policy_config cfg = policy_settings();
    latch_store *store = latch_store_open();
    if (!store) return 1;
    const unsigned unannounced = latch_store_unannounced(store);
    actions_log_fired(&store->latched, log_line, unannounced);
    store->announced |= unannounced;
    name_attach_t *att = ipc_serve(HS_ACTIOND_NAME);
    if (!att) return 1;
    ipc_report_ready();

    double last_t = 0.0; /* the replay time of the last sample actiond saw since the last Reset */
    for (;;) {
        hs_detector_output_msg m;
        ipc_taken taken = ipc_accept(att->chid, HS_MSG_DETECTOR_OUTPUT, &m, sizeof m);
        if (taken == IPC_FAILED) {
            fprintf(stderr, "actiond: MsgReceive: %s\n", strerror(errno));
            return 1;
        }
        if (taken == IPC_RESET) {
            latch_store_reset(store);
            actions_log_reset(log_line, last_t);
            last_t = 0.0;
            continue;
        }
        last_t = m.t_s;
        latch_store_begin_change(store);
        store->announced |= actions_on_sample(&store->latched, &cfg, log_line, m.t_s,
                                              m.measured_g,
                                              m.window >= 0 ? &m.window_forecast : NULL);
        latch_store_end_change(store);
    }
}
