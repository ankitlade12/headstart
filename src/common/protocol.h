/* The trusted path's messages (spec: System architecture, "One protocol header"): every message
 * and pulse type the QNX processes exchange. QNX only. */
#ifndef HEADSTART_PROTOCOL_H
#define HEADSTART_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#include <devctl.h>
#include <sys/iomsg.h>
#include <sys/neutrino.h>

#include "detectd/forecast.h"

/* The names the servers attach, under /dev/name/local/. */
#define HS_DETECTD_NAME "headstart_detectd"
#define HS_ACTIOND_NAME "headstart_actiond"
#define HS_SUPERVISOR_NAME "headstart_supervisor"

/* statusd's file: reading it shows the latches; its devctl HS_DCMD_RESET sends the Reset. */
#define HS_STATUS_PATH "/dev/headstart/status"
#define HS_DCMD_RESET __DION(_DCMD_MISC, 0x01)

/* Each process's SCHED_FIFO priority (spec: System architecture): the supervisor starts each at
 * its own, and every pulse to one is sent at the receiver's priority (ADR-0007). image/
 * post_start.custom starts the supervisor at HS_SUPERVISOR_PRIORITY. */
enum {
    HS_SUPERVISOR_PRIORITY = 60,
    HS_ACTIOND_PRIORITY = 50,
    HS_DETECTD_PRIORITY = 45,
    HS_SENSORD_PRIORITY = 40,
    HS_STATUSD_PRIORITY = 10,
};

/* The sample rate the trusted path runs at: the legacy OpenEEW devices' 31.25 Hz (spec: Data).
 * sensord refuses a replay file recorded at any other rate, so detectd can count samples at it. */
#define HS_SAMPLE_RATE_HZ 31.25f

/* Message types start above _IO_MAX: up to it they are the system's. */
enum {
    HS_MSG_SAMPLE = _IO_MAX + 1, /* sensord to detectd: one sample */
    HS_MSG_DETECTOR_OUTPUT,      /* detectd to actiond: what one sample means for the actions */
    HS_MSG_REPLAY,               /* hsctl to the supervisor: replay a replay file */
};

/* Pulse codes, from the range the system leaves to programs. */
enum {
    HS_PULSE_SAMPLE_DUE = _PULSE_CODE_MINAVAIL, /* sensord's timer: the next sample is due */
    /* The supervisor's reaper thread, when a child process dies; the value is its pid. */
    HS_PULSE_CHILD_EXITED, /* it exited with status 0 */
    HS_PULSE_CHILD_FAILED, /* it exited with another status */
    HS_PULSE_CHILD_KILLED, /* a signal killed it */
    HS_PULSE_RETRY,        /* the supervisor's timer: start a child again; the value is which */
    HS_PULSE_RESET,        /* the Reset, to detectd and actiond (src/common/reset.c) */
    HS_PULSE_READY,        /* a server to the supervisor: it serves now; the value is its pid */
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

#define HS_PATH_BYTES 192 /* room for a replay file's path, its NUL included */

/* A request to replay a replay file. The supervisor replies when the replay ends, so the sender
 * waits for the whole replay; the reply is an hs_replay_reply. With reset_first, the supervisor
 * sends the Reset just before it starts the replay, and never while another replay is under way,
 * so a Reset meant for a new replay cannot end a running one's Event. */
typedef struct {
    uint16_t type; /* HS_MSG_REPLAY */
    uint16_t subtype;
    uint8_t reset_first;
    char path[HS_PATH_BYTES];
} hs_replay_msg;

typedef struct {
    int32_t status; /* sensord's exit status: 0 when every row was replayed */
} hs_replay_reply;

/* The size of a whole message of each type, or 0 for a type that is not Headstart's. */
static inline size_t hs_message_bytes(uint16_t type) {
    switch (type) {
    case HS_MSG_SAMPLE: return sizeof(hs_sample_msg);
    case HS_MSG_DETECTOR_OUTPUT: return sizeof(hs_detector_output_msg);
    case HS_MSG_REPLAY: return sizeof(hs_replay_msg);
    default: return 0;
    }
}

/* Anything that can arrive on a Headstart channel: a pulse, or one of Headstart's messages. */
typedef union {
    struct _pulse pulse;
    uint16_t type;
    hs_sample_msg sample;
    hs_detector_output_msg detector_output;
    hs_replay_msg replay;
} hs_received;

#endif
