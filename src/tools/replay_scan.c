/* Host tool: replays one replay file through detectd's detector, as detectd would, and prints the
 * event lines (spec: Dashboard). The training pipeline, the trigger scoring and the parity tests
 * read them.
 *
 * Usage: replay_scan [--model MODEL.txt] REPLAY.hsr
 *   --model  a forecast model that model/export_c.py wrote, instead of the compiled one
 * Lines: REPLAY, ARMED, TRIGGER, CONFIRMED, WITHDRAWN, FEATURES, FORECAST, STRONG, then END and
 * PEAK (the largest measured shaking of the whole recording). Exits 2 if a file breaks its
 * format. */
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "actiond/policy_config.h"
#include "common/event_log.h"
#include "common/replay_file.h"
#include "detectd/detector.h"
#include "tools/forecast_model_file.h"

/* The kind of event line for each trigger report. */
static const char *const TRIGGER_LINE[] = {
    [TRIGGER_NONE] = "NONE",
    [TRIGGER_ON] = "TRIGGER",
    [TRIGGER_CONFIRMED] = "CONFIRMED",
    [TRIGGER_WITHDRAWN] = "WITHDRAWN",
};

static int usage(const char *argv0) {
    fprintf(stderr, "usage: %s [--model MODEL.txt] REPLAY.hsr\n", argv0);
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

/* The event lines for one sample's output. */
static void print_output(const detector_output *out, const forecast_model *m, double t, long i) {
    if (out->trigger != TRIGGER_NONE)
        event_line(stdout, t, "detectd", TRIGGER_LINE[out->trigger], "sample=%ld", i);
    if (out->window >= 0) {
        const window_features *f = &out->features;
        event_line(stdout, t, "detectd", "FEATURES",
                   "window=%g sample=%ld pa_g=%.6g pv_cm_s=%.6g pd_cm=%.6g tau_c_s=%.6g "
                   "cav_cm_s=%.6g",
                   m->window_s[out->window], i, f->pa_g, f->pv_cm_s, f->pd_cm, f->tau_c_s,
                   f->cav_cm_s);
        event_line(stdout, t, "detectd", "FORECAST", "window=%g median_g=%.6g sigma=%.6g",
                   m->window_s[out->window], pow(10.0, out->forecast.median_log10_g),
                   out->forecast.sigma_log10);
    }
    if (out->strong)
        event_line(stdout, t, "detectd", "STRONG", "measured_g=%.6g sample=%ld", out->measured_g,
                   i);
}

int main(int argc, char **argv) {
    forecast_model loaded;
    const forecast_model *model = &FORECAST_MODEL;
    int arg = 1;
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
    if (h->origin_unix != 0.0)
        event_line(stdout, 0.0, "sensord", "REPLAY", "recording=%s samples=%u origin_t=%.3f",
                   h->recording_id, (unsigned)h->sample_count, h->origin_unix - h->start_unix);
    else
        event_line(stdout, 0.0, "sensord", "REPLAY", "recording=%s samples=%u",
                   h->recording_id, (unsigned)h->sample_count);
    detector d;
    if (!detector_init(&d, h->nominal_rate_hz, model, policy_settings().strong_level_g)) {
        fprintf(stderr, "%s: the forecast model's first window ends before the confirmation\n",
                argv[arg]);
        fclose(f);
        return 2;
    }
    bool armed = false;
    float peak_g = 0.0f, t = 0.0f, sample[3];
    long peak_sample = 0, i = 0;
    replay_status status;
    while ((status = replay_next(&reader, &t, sample)) == REPLAY_ROW) {
        detector_output out = detector_push(&d, sample);
        print_output(&out, model, t, i);
        if (!armed && detector_armed(&d)) {
            armed = true;
            event_mark(stdout, t, "detectd", "ARMED");
        }
        if (out.measured_g > peak_g) {
            peak_g = out.measured_g;
            peak_sample = i;
        }
        i++;
    }
    fclose(f);
    if (status == REPLAY_BAD) {
        fprintf(stderr, "%s: row %ld breaks the replay file format\n", argv[arg], i + 1);
        return 2;
    }
    event_line(stdout, t, "sensord", "END", "samples=%ld", i);
    event_line(stdout, t, "detectd", "PEAK", "measured_g=%.6g sample=%ld", peak_g, peak_sample);
    return 0;
}
