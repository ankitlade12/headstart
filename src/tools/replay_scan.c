/* Host tool: replays one replay file through detectd's detector and actiond's policy, as the
 * trusted path would, and prints the event lines (spec: Dashboard). The training pipeline, the
 * evaluation, the trigger scoring and the parity tests read them.
 *
 * Usage: replay_scan [--model MODEL.txt] REPLAY.hsr
 *        replay_scan --policy
 *   --model   a forecast model that model/export_c.py wrote, instead of the compiled one
 *   --policy  print the compiled policy settings as one POLICY line and exit
 * Lines: REPLAY, ARMED, TRIGGER, CONFIRMED, WITHDRAWN, FEATURES, FORECAST, STRONG, FIRE, and FAULT
 * for a sample that is not finite, which is skipped; then END and PEAK: the largest measured
 * shaking of the whole recording and, once an Event has started, the largest from its trigger
 * sample on (the forecast's label). It shares sensord's, detectd's and actiond's line code, so
 * apart from FEATURES and PEAK these are the lines the target writes. If a row breaks the replay
 * file's rules, the replay ends there with END, and the tool exits 2. */
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "actiond/actions.h"
#include "actiond/policy.h"
#include "actiond/policy_config.h"
#include "common/event_log.h"
#include "common/replay_file.h"
#include "detectd/detector.h"
#include "detectd/detector_log.h"
#include "sensord/replay_log.h"
#include "tools/forecast_model_file.h"

static int usage(const char *argv0) {
    fprintf(stderr, "usage: %s [--model MODEL.txt] REPLAY.hsr | --policy\n", argv0);
    return 2;
}

static bool load_model(const char *path, forecast_model *m) {
    FILE *f = fopen(path, "r");
    if (!f) {
        perror(path);
        return false;
    }
    const char *why = "";
    bool ok = forecast_model_read(f, m, &why);
    if (!ok) fprintf(stderr, "%s: %s\n", path, why);
    fclose(f);
    return ok;
}

int main(int argc, char **argv) {
    forecast_model loaded;
    const forecast_model *model = &FORECAST_MODEL;
    int arg = 1;
    if (argc == 2 && strcmp(argv[1], "--policy") == 0) {
        const policy_config cfg = policy_settings();
        actions_log_policy(&cfg, event_print);
        return 0;
    }
    if (argc == 4 && strcmp(argv[1], "--model") == 0) {
        if (!load_model(argv[2], &loaded)) return 2;
        model = &loaded;
        arg = 3;
    } else if (argc != 2) {
        return usage(argv[0]);
    }
    FILE *f = fopen(argv[arg], "rb");
    if (!f) {
        perror(argv[arg]);
        return 2;
    }
    replay_reader reader;
    const char *why = "";
    if (!replay_open(&reader, f, &why)) {
        fprintf(stderr, "%s: %s\n", argv[arg], why);
        fclose(f);
        return 2;
    }
    const replay_header *h = &reader.header;
    replay_log_start(event_print, 0.0, h, 0);
    const policy_config cfg = policy_settings();
    latches latched;
    policy_clear_latches(&latched);
    detector d;
    if (!detector_init(&d, h->nominal_rate_hz, model, cfg.strong_level_g)) {
        fprintf(stderr, "%s: the forecast model's first window ends before the confirmation\n",
                argv[arg]);
        fclose(f);
        return 2;
    }
    detector_log lines = {.with_features = true};
    bool in_event = false;
    float peak_g = 0.0f, since_trigger_g = 0.0f, t = 0.0f, last_t = 0.0f, sample[3];
    long peak_sample = 0, i = 0;
    replay_status status;
    while ((status = replay_next(&reader, &t, sample)) == REPLAY_ROW || status == REPLAY_FAULT) {
        last_t = t;
        if (status == REPLAY_FAULT) { /* a sensor fault: the sample is skipped, as sensord does */
            replay_log_fault(event_print, t, i++);
            continue;
        }
        detector_output out = detector_push(&d, sample);
        detector_log_sample(&lines, event_print, t, i, &d, &out);
        actions_on_sample(&latched, &cfg, event_print, t, out.measured_g,
                          out.window >= 0 ? &out.forecast : NULL);
        if (out.trigger == TRIGGER_ON) since_trigger_g = 0.0f;
        if (out.trigger == TRIGGER_CONFIRMED) in_event = true;
        since_trigger_g = fmaxf(since_trigger_g, out.measured_g);
        if (out.measured_g > peak_g) {
            peak_g = out.measured_g;
            peak_sample = i;
        }
        i++;
    }
    fclose(f);
    replay_log_end(event_print, last_t, i);
    if (status == REPLAY_BAD) {
        fprintf(stderr, "%s: row %ld breaks the replay file format\n", argv[arg], i + 1);
        return 2;
    }
    if (in_event)
        event_write(event_print, last_t, "detectd", "PEAK",
                    "measured_g=%.6g sample=%ld event_peak_g=%.6g", peak_g, peak_sample,
                    since_trigger_g);
    else
        event_write(event_print, last_t, "detectd", "PEAK", "measured_g=%.6g sample=%ld", peak_g,
                    peak_sample);
    return 0;
}
