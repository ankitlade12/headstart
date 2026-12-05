/* QNX target tool: a message round trip between two processes, the toolchain check (spec: Mac setup).
 * "roundtrip serve" attaches a name and answers each request; "roundtrip send TEXT" sends TEXT to
 * it and prints the reply and how long the round trip took. The image's start script runs both, so
 * the guest console shows QNX message passing working end to end. QNX only. */
#include <ctype.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <sys/iofunc.h> /* before <sys/dispatch.h> (docs/research/qnx-8-platform.md, fact 18) */
#include <sys/dispatch.h>
#include <sys/iomsg.h>
#include <sys/neutrino.h>

#define ROUNDTRIP_NAME "headstart_roundtrip" /* /dev/name/local/headstart_roundtrip */
#define ROUNDTRIP_MSG (_IO_MAX + 1)          /* message types up to _IO_MAX are the system's */
#define TEXT_BYTES 64 /* a text buffer, its NUL included */

typedef struct {
    uint16_t type;
    uint16_t subtype;
    char text[TEXT_BYTES];
} roundtrip_request;

typedef struct {
    uint32_t count;      /* requests answered so far, this one included */
    char text[TEXT_BYTES]; /* the request's text, upper-cased */
} roundtrip_reply;

typedef union {
    uint16_t type;
    struct _pulse pulse;
    roundtrip_request request;
} roundtrip_received;

static int serve(void) {
    name_attach_t *att = name_attach(NULL, ROUNDTRIP_NAME, 0);
    if (!att) {
        perror("roundtrip: name_attach");
        return 1;
    }
    printf("roundtrip: pid %d serving on /dev/name/local/%s\n", (int)getpid(), ROUNDTRIP_NAME);
    fflush(stdout);
    uint32_t count = 0;
    for (;;) {
        roundtrip_received rx;
        struct _msg_info info;
        rcvid_t rcvid = MsgReceive(att->chid, &rx, sizeof rx, &info);
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            perror("roundtrip: MsgReceive");
            return 1;
        }
        if (rcvid == 0) { /* a pulse: never replied to */
            if (rx.pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(rx.pulse.scoid);
            continue;
        }
        if (rx.type == _IO_CONNECT) { /* name_open() may send one */
            MsgReply(rcvid, EOK, NULL, 0);
            continue;
        }
        if (rx.type != ROUNDTRIP_MSG) {
            MsgError(rcvid, ENOSYS);
            continue;
        }
        if (info.msglen < (ssize_t)sizeof rx.request) {
            MsgError(rcvid, EBADMSG);
            continue;
        }
        roundtrip_reply reply = {.count = ++count};
        for (size_t i = 0; i < TEXT_BYTES - 1 && rx.request.text[i] != '\0'; i++)
            reply.text[i] = (char)toupper((unsigned char)rx.request.text[i]);
        MsgReply(rcvid, EOK, &reply, sizeof reply);
    }
}

static long elapsed_us(const struct timespec *from, const struct timespec *to) {
    return (long)(to->tv_sec - from->tv_sec) * 1000000L + (to->tv_nsec - from->tv_nsec) / 1000L;
}

static int send_text(const char *text) {
    int coid = -1;
    for (int tries = 0; tries < 100; tries++) { /* the server may still be starting: ENOENT */
        coid = name_open(ROUNDTRIP_NAME, 0);
        if (coid != -1 || errno != ENOENT) break;
        nanosleep(&(struct timespec){.tv_nsec = 100000000L}, NULL);
    }
    if (coid == -1) {
        perror("roundtrip: name_open");
        return 1;
    }
    roundtrip_request request = {.type = ROUNDTRIP_MSG};
    strncpy(request.text, text, TEXT_BYTES - 1);
    roundtrip_reply reply;
    struct timespec sent, answered;
    clock_gettime(CLOCK_MONOTONIC, &sent);
    long status = MsgSend(coid, &request, sizeof request, &reply, sizeof reply);
    clock_gettime(CLOCK_MONOTONIC, &answered);
    name_close(coid);
    if (status == -1) {
        perror("roundtrip: MsgSend");
        return 1;
    }
    reply.text[TEXT_BYTES - 1] = '\0';
    printf("roundtrip: pid %d sent \"%s\", reply %u \"%s\" in %ld us\n", (int)getpid(),
           request.text, (unsigned)reply.count, reply.text, elapsed_us(&sent, &answered));
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "serve") == 0) return serve();
    if (argc == 3 && strcmp(argv[1], "send") == 0) return send_text(argv[2]);
    fprintf(stderr, "usage: %s serve | send TEXT\n", argv[0]);
    return 2;
}
