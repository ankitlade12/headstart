# Build a supervised message passing pipeline on QNX 8.0

In this codelab you start from an empty folder and end with three programs running on QNX 8.0 in QEMU:

- `counter`, a server that answers each request with the number of requests it has answered;
- `ticker`, a client that asks the counter once a second and prints the answer;
- `keeper`, a supervisor that starts both, each at its own priority, and starts again whichever one dies.

Then you kill each program and watch it come back. Once the SDP is installed, it takes about half an hour.

These are the same ideas Headstart's trusted path is built on, cut down to what fits in a tutorial: synchronous message passing, names, fixed priorities and restart on death.

## What you need

- **A myQNX account and the free non-commercial QNX 8.0 licence**, from [qnx.com/getqnx](https://www.qnx.com/getqnx).
- **QNX SDP 8.0**, with its host tools `qcc` and `mkqnximage`.
  - **On Linux**, install it with QNX Software Center (about an hour the first time), then load its environment in each shell: `source ~/qnx800/qnxsdp-env.sh`. You also need `make`.
  - **On a Mac**, the host tools no longer run natively. Clone this repository and set up its build container once, as its [README](../../README.md#set-up-a-mac-for-qnx-80) describes; that installs the SDP too. Then, from your clone, open a shell in the container in your home folder: `scripts/container.sh shell ~`. The container sees your home folder at the same path under `/home/<you>`, and the shell has the SDP environment loaded. Run steps 1 to 6 in that shell, and step 7, QEMU, on the Mac, in the folder step 1 makes: `~/pipeline`.
- **QEMU** for x86_64: `sudo apt install qemu-system-x86` on Ubuntu, `brew install qemu` on a Mac.

Check both, `qcc` where you build and QEMU where you boot:

```sh
qcc -V 2>&1 | head -2
qemu-system-x86_64 --version
```

Headstart's `scripts/check-codelab.sh` tests this page by following it on a Mac, in a new build container (Ubuntu 24.04 with the packages in its [Dockerfile](../../scripts/container/Dockerfile)) and in QEMU 11.1.

## 1. An empty folder and a shared header

```sh
mkdir pipeline && cd pipeline
```

The counter and the ticker share one header: the name the counter attaches, and the message they exchange. Message types up to `_IO_MAX` belong to the system, so yours start above it. Save this as `pipeline.h`:

```c pipeline.h
#ifndef PIPELINE_H
#define PIPELINE_H

#include <stdint.h>

#include <sys/iomsg.h>

#define COUNTER_NAME "pipeline_counter" /* it appears as /dev/name/local/pipeline_counter */
#define COUNT_REQUEST (_IO_MAX + 1)     /* types up to _IO_MAX are the system's */

typedef struct {
    uint16_t type; /* COUNT_REQUEST */
    uint16_t subtype;
} count_request;

typedef struct {
    uint32_t count; /* requests answered so far, this one included */
} count_reply;

#endif
```

## 2. The server

The counter creates a channel, attaches a name to it, and answers each message in a loop. Two details matter on QNX 8.0:

- **A fixed-priority channel.** By default a server thread takes the priority of the last message it received, downward as well as upward, so a low-priority client can pull a server down. `_NTO_CHF_FIXED_PRIORITY` keeps the server at its own priority.
- **Pulses and system messages arrive too.** A disconnect pulse means a client went away: detach its connection, or connections leak. `name_open()` may send `_IO_CONNECT`, which you accept.

Save this as `counter.c`:

```c counter.c
/* counter: answers each request with the number of requests it has answered. */
#include <errno.h>
#include <stdio.h>
#include <unistd.h>

#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>

#include "pipeline.h"

int main(void) {
    /* A fixed-priority channel: the counter keeps its own priority whoever sends to it. */
    int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_DISCONNECT);
    dispatch_t *dpp = chid == -1 ? NULL : dispatch_create_channel(chid, 0);
    name_attach_t *att = dpp ? name_attach(dpp, COUNTER_NAME, 0) : NULL;
    if (!att) {
        perror("counter");
        return 1;
    }
    printf("counter: pid %d serving\n", (int)getpid());
    fflush(stdout);
    uint32_t count = 0;
    for (;;) {
        union {
            uint16_t type;
            struct _pulse pulse;
            count_request request;
        } msg;
        struct _msg_info info;
        rcvid_t rcvid = MsgReceive(att->chid, &msg, sizeof msg, &info);
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            perror("counter: MsgReceive");
            return 1;
        }
        if (rcvid == 0) { /* a pulse, never replied to */
            if (msg.pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(msg.pulse.scoid);
            continue;
        }
        if (msg.type == _IO_CONNECT) { /* name_open() may send one */
            MsgReply(rcvid, EOK, NULL, 0);
            continue;
        }
        if (msg.type != COUNT_REQUEST || info.msglen < (ssize_t)sizeof msg.request) {
            MsgError(rcvid, ENOSYS);
            continue;
        }
        const count_reply reply = {.count = ++count};
        MsgReply(rcvid, EOK, &reply, sizeof reply);
    }
}
```

## 3. The client

The ticker finds the counter by its name and sends it a request once a second. `MsgSend()` blocks until the counter replies, so there is no queue in between. If the counter dies, `MsgSend()` fails with `ESRCH` or `EBADF`; the ticker then looks the name up again, which finds the counter the keeper has restarted. Save this as `ticker.c`:

```c ticker.c
/* ticker: asks the counter once a second, prints the answer, and finds the counter again if it
 * is restarted. */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>

#include "pipeline.h"

static int connect_counter(void) {
    for (;;) { /* the counter may be starting, or starting again */
        int coid = name_open(COUNTER_NAME, 0);
        if (coid != -1) return coid;
        nanosleep(&(struct timespec){.tv_nsec = 100000000}, NULL);
    }
}

int main(void) {
    int coid = connect_counter();
    const count_request request = {.type = COUNT_REQUEST};
    for (;;) {
        count_reply reply;
        if (MsgSend(coid, &request, sizeof request, &reply, sizeof reply) == -1) {
            printf("ticker: lost the counter (%s), finding it again\n", strerror(errno));
            name_close(coid);
            coid = connect_counter();
            continue;
        }
        printf("ticker: pid %d, count %u\n", (int)getpid(), (unsigned)reply.count);
        fflush(stdout);
        nanosleep(&(struct timespec){.tv_sec = 1}, NULL);
    }
}
```

## 4. The supervisor

The keeper starts each program with `posix_spawn()`, at its own `SCHED_FIFO` priority, then blocks in `waitpid()`. The kernel tells it when a child dies, so it needs no heartbeats: it starts the dead child again at once. Save this as `keeper.c`:

```c keeper.c
/* keeper: starts the counter and the ticker, each at its own priority, and starts again
 * whichever one dies. */
#include <errno.h>
#include <sched.h>
#include <spawn.h>
#include <stdio.h>
#include <string.h>

#include <sys/wait.h>

extern char **environ;

typedef struct {
    const char *path;
    int priority; /* SCHED_FIFO */
    pid_t pid;
} child;

static child children[] = {
    {"/system/bin/counter", 20, 0}, /* above the ticker, below the keeper */
    {"/system/bin/ticker", 15, 0},
};

enum { CHILDREN = sizeof children / sizeof children[0] };

static int start(child *c) {
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    struct sched_param param = {.sched_priority = c->priority};
    posix_spawnattr_setschedpolicy(&attr, SCHED_FIFO);
    posix_spawnattr_setschedparam(&attr, &param);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSCHEDULER);
    char *argv[] = {(char *)c->path, NULL};
    int err = posix_spawn(&c->pid, c->path, NULL, &attr, argv, environ);
    posix_spawnattr_destroy(&attr);
    if (err != EOK) fprintf(stderr, "keeper: %s: %s\n", c->path, strerror(err));
    return err;
}

int main(void) {
    for (int i = 0; i < CHILDREN; i++)
        if (start(&children[i]) == EOK)
            printf("keeper: started %s, pid %d\n", children[i].path, (int)children[i].pid);
    fflush(stdout);
    for (;;) {
        int status;
        pid_t pid = waitpid(-1, &status, 0); /* the kernel reports each child's death */
        if (pid == -1) {
            if (errno == EINTR) continue;
            perror("keeper: waitpid");
            return 1;
        }
        for (int i = 0; i < CHILDREN; i++)
            if (children[i].pid == pid && start(&children[i]) == EOK)
                printf("keeper: %s died; started it again, pid %d\n", children[i].path,
                       (int)children[i].pid);
        fflush(stdout);
    }
}
```

## 5. Build

`qcc` is QNX's compiler driver; `-Vgcc_ntox86_64` picks GCC for x86_64. Strict C11 hides QNX's own declarations unless you also define `_QNX_SOURCE`. Save this as `Makefile`; its recipe lines start with a tab:

```make Makefile
# make, in a shell where qnxsdp-env.sh is loaded.
CC = qcc -Vgcc_ntox86_64
CFLAGS = -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2

all: counter ticker keeper

counter ticker: %: %.c pipeline.h
	$(CC) $(CFLAGS) -o $@ $<

keeper: keeper.c
	$(CC) $(CFLAGS) -o $@ $<
```

```sh
make
ls -l counter ticker keeper
```

## 6. An image that starts the keeper

`mkqnximage` builds a bootable QEMU image. Snippets in `local/snippets` add your files to it and commands to its start script: `system_files.custom` puts the three programs in `/system/bin`, and `post_start.custom` starts the keeper at priority 30 once the system is up. Paths in `system_files.custom` must be absolute.

```sh
mkdir -p image/local/snippets
for program in counter ticker keeper; do
  echo "[perms=555] bin/$program=$PWD/$program"
done > image/local/snippets/system_files.custom
echo 'on -p 30f /system/bin/keeper &' > image/local/snippets/post_start.custom
(cd image && mkqnximage --type=qemu --arch=x86_64 --ssh-ident=none --noprompt --build)
ls -l image/output/ifs.bin image/output/disk-qemu
```

mkqnximage may say that it could not determine the build machine's IP address. The image needs no network: you use its console.

## 7. Boot it, and kill each program

Boot the image in QEMU, with the console on your terminal (on a Mac, from the folder on the Mac, outside the container):

```sh
qemu-system-x86_64 -smp 1 -cpu max -m 1G -no-reboot -display none -serial mon:stdio \
  -drive file=image/output/disk-qemu,format=raw,if=ide -kernel image/output/ifs.bin
```

The disk is the file `disk-qemu`, booted raw. mkqnximage also writes `disk-qemu.vmdk`, a description of that file which QEMU rewrites in each boot that writes to the disk, and after about 20 boots QEMU can no longer read it.

At the end of the boot the keeper starts both programs, and the ticker prints a count each second:

```text
keeper: started /system/bin/counter, pid 266258
counter: pid 266258 serving
keeper: started /system/bin/ticker, pid 266259
ticker: pid 266259, count 1
ticker: pid 266259, count 2
```

The console is a root shell. Kill the counter with `slay counter` and press Enter. The keeper starts it again at once, and the ticker finds it again. Its connection was to the old counter, so its next `MsgSend()` fails, here with `EBADF`. The count starts again from 1, because the count lived in the process that died:

```text
keeper: /system/bin/counter died; started it again, pid 352274
counter: pid 352274 serving
ticker: lost the counter (Bad file descriptor), finding it again
ticker: pid 266259, count 1
```

Now kill the ticker with `slay ticker`. The keeper starts a new one, with a new pid, and the count goes on from where the counter was, since the counter is still the same process:

```text
keeper: /system/bin/ticker died; started it again, pid 299027
ticker: pid 299027, count 4
```

Check the priorities with `pidin -p keeper -F "%N %p"` and the same for `counter` and `ticker`: 30, 20 and 15, each with `f` for FIFO. Quit QEMU with Ctrl-A, then X.

## Where to go from here

- **State that survives a restart.** The counter's count died with it. Headstart keeps its latches in shared memory (`shm_open`, `mmap`) and writes each one before acting on it, so a restarted process carries on without firing an action twice.
- **A process that cannot start.** If a program dies right after it starts, this keeper restarts it in a tight loop. Headstart's supervisor waits a second before it tries again.
- **Restart without waiting.** The keeper does one thing at a time: while `posix_spawn()` starts one child, the death of another waits until the keeper calls `waitpid()` again. Headstart's supervisor learns of deaths in a separate reaper thread and of each restarted server being ready from a pulse, so its main loop never waits for a child to come back.
- **Read Headstart's code.** `src/common/ipc.c` (channels, names, reconnecting clients), `src/supervisor/main.c` (spawn, death notification, restart) and `src/common/latch_store.c` (state in shared memory).
