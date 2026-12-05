/* detectd: the trigger, measured shaking and the forecast, on the trusted path (spec: How it works,
 * Detect and Forecast; ADR-0001). It serves sensord on a fixed-priority channel (ADR-0007),
 * replies to each sample at once, runs the detector, writes its event lines, and sends actiond the
 * part of the detector output that actiond acts on. The reset pulse re-arms the trigger from
 * scratch, filters and averages included, for the next recording (ADR-0004). QNX only.
 *
 * Usage: detectd */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "actiond/policy_config.h"
#include "common/ipc.h"
#include "common/log.h"
#include "common/protocol.h"
#include "detectd/detector.h"
#include "detectd/detector_log.h"

#define CONNECT_TIMEOUT_S 5.0 /* how long to wait for actiond to attach its name, or come back */

int main(void) {
    if (!log_open("detectd")) return 1;
    const policy_config cfg = policy_settings();
    detector d;
    if (!detector_init(&d, HS_SAMPLE_RATE_HZ, &FORECAST_MODEL, cfg.strong_level_g)) {
        fprintf(stderr, "detectd: the compiled forecast model is not valid\n");
        return 1;
    }
    name_attach_t *att = ipc_serve(HS_DETECTD_NAME);
    if (!att) return 1;
    ipc_client actiond;
    if (!ipc_client_open(&actiond, HS_ACTIOND_NAME, CONNECT_TIMEOUT_S)) return 1;
    ipc_report_ready();

    detector_log lines = {.with_features = false};
    for (;;) {
        hs_sample_msg s;
        ipc_taken taken = ipc_accept(att->chid, HS_MSG_SAMPLE, &s, sizeof s);
        if (taken == IPC_FAILED) {
            fprintf(stderr, "detectd: MsgReceive: %s\n", strerror(errno));
            return 1;
        }
        if (taken == IPC_RESET) {
            detector_reset(&d);
            detector_log_reset(&lines);
            continue;
        }
        detector_output out = detector_push(&d, s.sample);
        detector_log_sample(&lines, log_line, s.t_s, (long)s.index, &d, &out);
        const hs_detector_output_msg msg = {.type = HS_MSG_DETECTOR_OUTPUT,
                                            .t_s = s.t_s,
                                            .measured_g = out.measured_g,
                                            .window = out.window,
                                            .window_forecast = out.forecast};
        if (!ipc_send(&actiond, &msg, sizeof msg, CONNECT_TIMEOUT_S)) return 1;
    }
}
