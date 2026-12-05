#include "common/log.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <sys/slog2.h>

static int port = -1;
static slog2_buffer_t slog;
static bool slog_ready; /* registered with slogger2 */

bool log_open(const char *process) {
    port = open(LOG_EVENT_PORT, O_WRONLY);
    if (port == -1) {
        fprintf(stderr, "%s: %s: %s\n", process, LOG_EVENT_PORT, strerror(errno));
        return false;
    }
    slog2_buffer_set_config_t config = {
        .num_buffers = 1,
        .buffer_set_name = process,
        .verbosity_level = SLOG2_INFO,
        .buffer_config = {{.buffer_name = "events", .num_pages = 4}},
    };
    slog_ready = slog2_register(&config, &slog, 0) == 0;
    if (!slog_ready)
        fprintf(stderr, "%s: slog2_register: %s; event lines go to %s only\n", process,
                strerror(errno), LOG_EVENT_PORT);
    return true;
}

/* Writes the whole line to the port in one write, so lines from different processes do not
 * interleave: a line is far shorter than the serial driver's output buffer, so a blocking write
 * queues it whole. The loop only finishes a write that a signal cut short. */
static void write_line(const char *process, const char *line, size_t n) {
    for (size_t done = 0; done < n;) {
        ssize_t wrote = write(port, line + done, n - done);
        if (wrote == -1 && errno == EINTR) continue;
        if (wrote <= 0) {
            fprintf(stderr, "%s: event line not written to %s (%s): %s", process, LOG_EVENT_PORT,
                    wrote == -1 ? strerror(errno) : "nothing written", line);
            return;
        }
        done += (size_t)wrote;
    }
}

void log_line(double t_s, const char *process, const char *kind, const char *fields) {
    char stamped[EVENT_LINE_BYTES], line[EVENT_LINE_BYTES];
    snprintf(stamped, sizeof stamped, "%s%smono_ns=%llu", fields, fields[0] != '\0' ? " " : "",
             (unsigned long long)clock_gettime_mon_ns());
    event_format(line, t_s, process, kind, stamped);
    size_t n = strlen(line);
    if (port != -1) write_line(process, line, n);
    if (slog_ready) {
        line[n - 1] = '\0'; /* slog2 keeps lines, not newlines */
        slog2c(slog, 0, SLOG2_INFO, line);
    }
}
