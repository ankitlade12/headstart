/* The trusted path's messages (spec: System architecture, "One protocol header"): every message
 * and pulse type the QNX processes exchange. QNX only. */
#ifndef HEADSTART_PROTOCOL_H
#define HEADSTART_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#include <sys/iomsg.h>
#include <sys/neutrino.h>

#include "detectd/forecast.h"

/* The names the servers attach, under /dev/name/local/. */
#define HS_DETECTD_NAME "headstart_detectd"
#define HS_ACTIOND_NAME "headstart_actiond"

/* The sample rate the trusted path runs at: the legacy OpenEEW devices' 31.25 Hz (spec: Data).
 * sensord refuses a replay file recorded at any other rate, so detectd can count samples at it. */
#define HS_SAMPLE_RATE_HZ 31.25f

/* Message types start above _IO_MAX: up to it they are the system's. */
enum {
    HS_MSG_SAMPLE = _IO_MAX + 1, /* sensord to detectd: one sample */
    HS_MSG_DETECTOR_OUTPUT,      /* detectd to actiond: what one sample means for the actions */
};

/* Pulse codes, from the range the system leaves to programs. */
enum {
    HS_PULSE_SAMPLE_DUE = _PULSE_CODE_MINAVAIL, /* sensord's timer: the next sample is due */
};

/* One sample, as sensord read it from the replay file: finite, since sensord skips any sample
 * that is not (spec: Data). */
typedef struct {
    uint16_t type; /* HS_MSG_SAMPLE */
    uint16_t subtype;
    uint32_t index;  /* the sample's row in the replay file */
    float t_s;       /* replay time: seconds after the recording's first sample */
    float sample[3]; /* vertical, then the two horizontal axes, in gal */
} hs_sample_msg;

/* The part of one sample's detector output that actiond acts on: the measured shaking, for the
 * measured-shaking override, and the forecast of the feature window the sample completed. */
typedef struct {
    uint16_t type; /* HS_MSG_DETECTOR_OUTPUT */
    uint16_t subtype;
    float t_s;
    float measured_g;         /* measured shaking (GLOSSARY) at this sample */
    int32_t window;           /* the feature window this sample completed, or -1 */
    forecast window_forecast; /* that window's forecast, when window >= 0 */
} hs_detector_output_msg;

/* The size of a whole message of each type, or 0 for a type that is not Headstart's. */
static inline size_t hs_message_bytes(uint16_t type) {
    switch (type) {
    case HS_MSG_SAMPLE: return sizeof(hs_sample_msg);
    case HS_MSG_DETECTOR_OUTPUT: return sizeof(hs_detector_output_msg);
    default: return 0;
    }
}

#endif
