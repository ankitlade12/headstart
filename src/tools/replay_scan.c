/* Host tool: replays one replay file through detectd's detector and actiond's policy, as the
 * trusted path would, and prints the event lines (spec: Dashboard). The training pipeline, the
 * evaluation, the trigger scoring and the parity tests read them.
 *
 * Usage: replay_scan [--model MODEL.txt] REPLAY.hsr
 *        replay_scan --policy
 *   --model   a forecast model that model/export_c.py wrote, instead of the compiled one
 *   --policy  print the compiled policy settings as one POLICY line and exit
 * Lines: REPLAY, ARMED, TRIGGER, CONFIRMED, WITHDRAWN, FEATURES, FORECAST, STRONG, FIRE, then END
 * and PEAK: the largest measured shaking of the whole recording and, once an Event has started,
 * the largest from its trigger sample on (the forecast's label). On a sample that brings both,
 * this replay gives the policy the measured shaking before the forecast. Exits 2 if a file
 * breaks its format. */
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "actiond/policy.h"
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

static const char *const ACTION_NAME[ACTION_COUNT] = {
    [ACTION_ALARM] = "alarm",
    [ACTION_ELEVATOR] = "elevator",
    [ACTION_EXITS] = "exits",
    [ACTION_GAS] = "gas",
};

static const char *const CAUSE_NAME[] = {
    [CAUSE_NONE] = "none",
    [CAUSE_FORECAST] = "forecast",
    [CAUSE_OVERRIDE] = "override",
};

/* actiond's part of the replay: the policy settings and the latches, kept across the samples. */
typedef struct {
    policy_config cfg;
    latches latched;
} policy_state;

/* The FIRE lines for the actions a policy call newly fired, with the value that fired them. */
static void print_fired(const policy_state *ps, unsigned fired, double t, double value) {
    for (int a = 0; a < ACTION_COUNT; a++) {
        if (!(fired & ACTION_BIT(a))) continue;
        fire_cause cause = ps->latched.cause[a];
        event_line(stdout, t, "actiond", "FIRE", "action=%s cause=%s %s=%.3g", ACTION_NAME[a],
                   CAUSE_NAME[cause], cause == CAUSE_FORECAST ? "p" : "measured_g", value);
    }
}

static void act(policy_state *ps, const detector_output *out, float t) {
    print_fired(ps, policy_on_measured_shaking(&ps->latched, &ps->cfg, out->measured_g, t), t,
                out->measured_g);
    if (out->window >= 0) {
        float p = policy_strong_shaking_probability(&ps->cfg, out->forecast.median_log10_g,
                                                    out->forecast.sigma_log10);
        print_fired(ps, policy_on_forecast(&ps->latched, &ps->cfg, p, t), t, p);
    }
}

/* The POLICY line: the strong level, then each action's probability threshold and trip level. */
static void print_policy(const policy_config *cfg) {
    char rules[256] = "";
    size_t used = 0;
    for (int a = 0; a < ACTION_COUNT; a++)
        used += (size_t)snprintf(rules + used, sizeof rules - used, " %s=%.3g/%.3g",
                                 ACTION_NAME[a], cfg->rules[a].probability_threshold,
                                 cfg->rules[a].trip_level_g);
    event_line(stdout, 0.0, "actiond", "POLICY", "strong_level_g=%.3g%s", cfg->strong_level_g,
               rules);
}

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
    if (argc == 2 && strcmp(argv[1], "--policy") == 0) {
        const policy_config cfg = policy_settings();
        print_policy(&cfg);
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
    if (h->origin_unix != 0.0)
        event_line(stdout, 0.0, "sensord", "REPLAY", "recording=%s samples=%u origin_t=%.3f",
                   h->recording_id, (unsigned)h->sample_count, h->origin_unix - h->start_unix);
    else
        event_line(stdout, 0.0, "sensord", "REPLAY", "recording=%s samples=%u",
                   h->recording_id, (unsigned)h->sample_count);
    policy_state ps = {.cfg = policy_settings()};
    policy_clear_latches(&ps.latched);
    detector d;
    if (!detector_init(&d, h->nominal_rate_hz, model, ps.cfg.strong_level_g)) {
        fprintf(stderr, "%s: the forecast model's first window ends before the confirmation\n",
                argv[arg]);
        fclose(f);
        return 2;
    }
    bool armed = false, in_event = false;
    float peak_g = 0.0f, since_trigger_g = 0.0f, t = 0.0f, sample[3];
    long peak_sample = 0, i = 0;
    replay_status status;
    while ((status = replay_next(&reader, &t, sample)) == REPLAY_ROW) {
        detector_output out = detector_push(&d, sample);
        print_output(&out, model, t, i);
        act(&ps, &out, t);
        if (out.trigger == TRIGGER_ON) since_trigger_g = 0.0f;
        if (out.trigger == TRIGGER_CONFIRMED) in_event = true;
        since_trigger_g = fmaxf(since_trigger_g, out.measured_g);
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
    if (in_event)
        event_line(stdout, t, "detectd", "PEAK", "measured_g=%.6g sample=%ld event_peak_g=%.6g",
                   peak_g, peak_sample, since_trigger_g);
    else
        event_line(stdout, t, "detectd", "PEAK", "measured_g=%.6g sample=%ld", peak_g,
                   peak_sample);
    return 0;
}
