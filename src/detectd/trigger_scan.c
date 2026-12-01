/* Host tool: runs the trigger over one replay file and prints what it reports, so the training
 * pipeline and the checks use the same C trigger, on the same samples, as detectd (spec: Training
 * rules; ADR-0003).
 *
 * Usage: trigger_scan REPLAY.hsr
 * Prints ARMED once, when the warm-up ends, then one line per report: ON, CONFIRMED or WITHDRAWN.
 * Each line ends with the sample's time in seconds after the recording's earthquake origin (after
 * its first sample when it has no origin). Exits 2 if the file breaks the replay file format. */
#include <stdbool.h>
#include <stdio.h>

#include "common/replay_file.h"
#include "detectd/trigger.h"

static const char *const NAMES[] = {
    [TRIGGER_NONE] = "NONE",
    [TRIGGER_ON] = "ON",
    [TRIGGER_CONFIRMED] = "CONFIRMED",
    [TRIGGER_WITHDRAWN] = "WITHDRAWN",
};

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s REPLAY.hsr\n", argv[0]);
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) {
        perror(argv[1]);
        return 2;
    }
    replay_reader reader;
    const char *why = "";
    if (!replay_open(&reader, f, &why)) {
        fprintf(stderr, "%s: %s\n", argv[1], why);
        fclose(f);
        return 2;
    }
    const replay_header *h = &reader.header;
    const trigger_config cfg = trigger_settings(h->nominal_rate_hz);
    trigger trig;
    trigger_init(&trig, &cfg);
    const double report_zero_unix = h->origin_unix != 0.0 ? h->origin_unix : h->start_unix;
    bool armed = false;
    float t, sample[3];
    replay_status status;
    while ((status = replay_next(&reader, &t, sample)) == REPLAY_ROW) {
        double at_s = h->start_unix + (double)t - report_zero_unix;
        trigger_report report = trigger_push(&trig, sample[0]);
        if (report != TRIGGER_NONE) printf("%s %.3f\n", NAMES[report], at_s);
        if (!armed && trigger_warmed_up(&trig)) {
            armed = true;
            printf("ARMED %.3f\n", at_s);
        }
    }
    fclose(f);
    if (status == REPLAY_BAD) {
        fprintf(stderr, "%s: row %u breaks the replay file format\n", argv[1],
                (unsigned)reader.rows_read + 1);
        return 2;
    }
    return 0;
}
