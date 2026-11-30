/* STA/LTA P wave trigger on the vertical axis (spec: Detection and forecast, Trigger layer).
 * Plain C, fixed size state, no allocation, so host tests compile it natively. */
#ifndef HEADSTART_TRIGGER_H
#define HEADSTART_TRIGGER_H

#include <stdbool.h>

typedef struct {
    float sample_rate_hz; /* samples per second, from the recording header */
    float sta_s;          /* short-term average window, seconds */
    float lta_s;          /* long-term average window, seconds */
    float on_ratio;       /* fires when STA/LTA exceeds this ratio */
    float highpass_hz;    /* corner of the filter that removes the sensor offset */
} trigger_config;

/* Private state: use the functions below. */
typedef struct {
    trigger_config cfg;
    float hp_alpha;     /* high-pass coefficient for the offset filter */
    float hp_in, hp_out; /* previous filter input and output */
    bool hp_started;    /* the filter has seen its first sample */
    float c_sta, c_lta; /* recursive weights: 1 / window length in samples */
    float sta, lta;     /* recursive averages of squared acceleration */
    long seen;          /* samples pushed so far, up to the warm-up length */
    long warmup;        /* samples before the trigger arms: one long window */
    bool fired;         /* latched after firing, until the next event */
} trigger;

void trigger_init(trigger *t, const trigger_config *cfg);

/* Feeds one vertical acceleration sample. Returns true on the one sample where the
 * trigger fires; it then stays silent for the rest of the event. Samples must be finite:
 * a non-finite sample never fires, but it leaves the trigger silent until trigger_init(),
 * so the code that reads the sensor rejects non-finite samples before they arrive here. */
bool trigger_push(trigger *t, float vertical);

/* Arms the trigger for the next event. The event lifecycle calls this after quiet. */
void trigger_rearm(trigger *t);

#endif
