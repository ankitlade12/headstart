# QNX 8.0 platform facts for Headstart

Research notes for writing Headstart's six C processes before the QNX SDP is installed. Everything here was read on 2026-11-29 from the QNX SDP 8.0 documentation (pages stamped "Page updated: November 05, 2026"), the QNX 8.0 release and migration notes, QNX's own GitLab and blog, and the source of the referenced GitHub repos.

How to read the citations:

- **QNX** marks a primary QNX source (8.0 docs, release notes, QNX GitLab, QNX blog).
- **Community** marks a third-party repo or article. Code from those repos was compiled for QNX 8.0 with `-Wall -Wextra -Werror` by their authors, so it is good evidence that an API compiles, but it is not QNX's word.
- **UNVERIFIED** means no QNX 8.0 source confirms it. The note says what it rests on (often QNX 7.x docs or a community report).
- Section names in citations are the headings on the cited page.

---

## Key facts and gotchas

These are the facts most likely to break code written without a compiler.

1. **Compile with `-std=c11 -D_QNX_SOURCE`, or with `-std=gnu11`/the default `gnu17`.** Strict `-std=c11` hides POSIX and QNX declarations. With it, `SETIOV`, `clock_gettime`, `shm_open` and the like are not declared ([qcc › -std][qcc]; [Conforming to standards][conf]). The codelab's troubleshooting section shows the actual failure: `implicit declaration of function 'SETIOV'` ([codelab README › If something fails][cl-readme], Community).
2. **Receive IDs are `rcvid_t` (64-bit signed), not `int`.** Comparing a saved 32-bit rcvid with `ctp->rcvid` silently fails ([Migration › Receive ID data type][migk]). `MsgReceive()` returns `rcvid_t` ([MsgReceive][mr]), and `MsgReply`, `MsgError` and `MsgInfo` take one ([MsgReply][mrep]; [MsgError][merr]; [MsgInfo][mi]).
3. **`MsgSend()` returns `long`, and `MsgSendPulse()` takes a `long` value.** The 8.0 prototypes are `long MsgSend(...)` and `int MsgSendPulse(int coid, int priority, int code, long value)` ([MsgSend][ms]; [MsgSendPulse][msp]).
4. **Several calls return an error number instead of -1 with `errno`.** These are `posix_spawn*()`, `pthread_setschedparam()`, `devctl()` and `procmgr_ability()` ([posix_spawn › Returns][pspawn]; [pthread_setschedparam › Returns][psp]; [devctl › Returns][devctl]; [procmgr_ability › Returns][pa]). `sched_setscheduler()` returns the *previous policy* on success and -1 on error ([sched_setscheduler › Returns][ssch]).
5. **The `MsgReceive()` buffer must be at least `sizeof(struct _pulse)`.** If it is smaller, the call fails with `EFAULT` and the pulse is lost ([MsgReceive › Description, Errors][mr]). `rcvid == 0` means a pulse, and you must never reply to it ([MsgReceive][mr]).
6. **Your own message types must be greater than `_IO_MAX` (511).** Values 0 to 511 are reserved for system messages ([name_attach › Caveats][na]).
7. **`name_attach(NULL, ...)` creates its channel with `_NTO_CHF_COID_DISCONNECT | _NTO_CHF_UNBLOCK | _NTO_CHF_DISCONNECT`, so you must handle those pulses.** In particular, on `_PULSE_CODE_DISCONNECT` you must call `ConnectDetach(pulse.scoid)`, or server connection IDs leak ([name_attach › Description][na]; [ChannelCreate › _NTO_CHF_DISCONNECT][cc]).
8. **With `_NTO_CHF_UNBLOCK` set (the default for `name_attach` and resource managers), a REPLY-blocked client cannot leave its call on a signal or timeout until you reply.** So a blocking `read()` that you never answer makes Ctrl-C on `cat` hang. You need an unblock handler ([ChannelCreate › _NTO_CHF_UNBLOCK][cc]; [Handling client unblocking][sigunb]).
9. **Priority inheritance moves the server thread down as well as up, and it does not revert after the reply.** A server thread runs at the priority of the last message *or pulse* it received ([Priority inheritance and messages][pim]). The codelab saw a `SCHED_FIFO` 20 server drop to `10f` after serving a shell `cat` ([codelab README › 7][cl-readme], Community). Use `_NTO_CHF_FIXED_PRIORITY` to stop this ([ChannelCreate › _NTO_CHF_FIXED_PRIORITY][cc]).
10. **A pulse's priority becomes the receiving thread's priority.** Give timer and heartbeat pulses the priority you want the handler to run at ([Priority inheritance and messages][pim]; [sigevent › SIGEV_PULSE][sev]).
11. **Every public channel needs `PROCMGR_AID_PUBLIC_CHANNEL`.** That covers `ChannelCreate()` without `_NTO_CHF_PRIVATE`, `name_attach()` and `dispatch_create()`. The ability is non-privileged, so root and non-root both have it by default. `resmgr_attach()` needs `PROCMGR_AID_PATHSPACE`, which is privileged (root has it by default) ([ChannelCreate][cc]; [Abilities Reference][abref]; [Abilities › Root and non-root][ab]; [resmgr_attach][ra]).
12. **QNX 8.0 drops events that a different process delivers unless they are registered** with `MsgRegisterEvent()`. There is no `-U` or `_NTO_COF_UNREGEVENTS` escape hatch in 8.0 ([Migration › Unregistered events][migk]). Timer events need no registration ([timer_create › evp][tc]). `procmgr_event_notify()` events must be registered with `SYSMGR_COID` ([procmgr_event_notify][pen]). The `sigevent` page still mentions `procnto -U`, but that is stale; 8.0's `procnto` has no `-U` ([sigevent][sev]; [procnto › Syntax][procnto]).
13. **Mutexes, condvars and semaphores in shared memory need `PTHREAD_PROCESS_SHARED` in 8.0.** They are no longer shareable between processes by default ([Migration › Synchronization primitives sharing][migk]).
14. **`shm_open("/name")` maps to `/dev/shmem/name`, but `shm_open("name")` with no slash maps to `/dev/shmem/<cwd>/name`.** The object outlives a crashed creator until it is unlinked and unreferenced ([shm_open › Description][shmo]).
15. **`SCHED_SPORADIC` exists in 8.0, but the adaptive partitioning scheduler (APS) is discontinued** ([sched_param][sp]; [Sporadic scheduling][spor]; [Discontinuation › General/system][dng]; [IDE › Configuring APS][ide-tn]). QNX's sporadic scheduler keeps at most **one** pending replenishment per thread ([Sporadic scheduling][spor]).
16. **By default, priorities 1–63 are unprivileged.** 64–253 need `PROCMGR_AID_PRIORITY`, 254 is the clock IST, 255 the IPI ISTs and 0 the idle thread ([procnto › -P][procnto]; [on › -p][on]; [Migration › Reserved higher priority levels][migk]). The System Architecture page says "63 (the default)", which disagrees by one ([Scheduling priority][spr]). See Open uncertainties.
17. **A spawned child inherits the spawner's policy and priority unless you set `POSIX_SPAWN_SETSCHEDULER` or `POSIX_SPAWN_SETSCHEDPARAM`.** `posix_spawn()` also blocks until the child finishes initializing, at the child's priority ([posix_spawn › Description, CAUTION][pspawn]).
18. **Include `<sys/iofunc.h>` before `<sys/dispatch.h>` and `<sys/resmgr.h>`,** or `RESMGR_OCB_T` and `RESMGR_HANDLE_T` come out wrong ([resmgr_attach › Note][ra]; [resmgr_io_funcs_t][rio]). Resource manager functions are in libc, so no extra `-l` is needed ([resmgr_attach › Library][ra]).
19. **Call `dispatch_context_alloc()` after every `resmgr_attach()`, `pulse_attach()` and `message_attach()`.** You cannot grow the message size afterwards ([dispatch_create › Note][dc]; [codelab README › If something fails][cl-readme], Community). On a resource manager's dispatch handle, `pulse_attach()` cannot take `_PULSE_CODE_UNBLOCK` or `_PULSE_CODE_DISCONNECT` ([pulse_attach][pat]).
20. **To reply to a deferred `_IO_READ` later, save `ctp->rcvid`, return `_RESMGR_NOREPLY`, and later call `MsgReply(rcvid, nbytes, buf, nbytes)`.** The status must be the byte count, and `resmgr_msgreply()` is unsafe at that point ([Methods of returning and replying][rwret]).
21. **A `devctl()` handler must send back an `_io_devctl_reply` header.** Returning `EOK` alone is not enough. Don't trust `msg->i.nbytes`; check `ctp->size` and `ctp->info.dstmsglen` ([Getting Started › devctl example][gsdevs]; [Handling devctl()][mdev]; [Device control I/O handler][gsdev]).
22. **`SIGEV_PULSE_INIT()` stores its value in `sival_ptr`.** For an integer value, use `SIGEV_PULSE_INT_INIT()` ([sigevent › SIGEV_PULSE][sev]).
23. **`__QNXNTO__` is deprecated in favour of `__QNX__`.** `ThreadCreate()` needs a pre-allocated stack, so use `pthread_create()`. `InterruptAttach()`, the `*sleepon*` functions, `itoa()` and friends, `MsgReceivePulsev()`, libmq and runtime `ClockPeriod()` changes are all gone ([Discontinuation › General/system][dng], [Kernel][dnk], [APIs][dna]; [Migration › Kernel][migk]; [Migration › C apps][migc]).
24. **GCC 12.2 turns some old warnings into errors that cannot be suppressed** ([Migration › Toolchain][migt]). Some QNX doc examples are not `-Wall -Werror` clean. For example, the OCB-extension example has `main (void)` with no return type and assignments inside `if` ([Extending the OCB][xocb]). Don't paste them verbatim.
25. **The kernel is tickless.** `CLOCK_MONOTONIC` has hardware granularity, and `clock_gettime_mon_ns()` is new ([Migration › Clock tick and granularity][migk]; [clock_gettime_ns][cgns]). On x86_64, the `ClockCycles()` frequency is estimated at boot and can vary from boot to boot ([ClockCycles][ccy]).
26. **macOS host support is discontinued in SDP 8.0, and `mkqnximage` runs only on Linux and Windows.** On a Mac, `qcc` and `mkqnximage` run in a Linux x86_64 container ([Discontinuation › Toolchain][dnt]; [mkqnximage › Runs on][mkq]; [QNX blog][blog]).
27. **Ubuntu 20.04 hosts are discontinued (use 22.04 or 24.04), yet QNX's docker-mac `Dockerfile` still says `FROM ubuntu:20.04`** ([Discontinuation › Toolchain][dnt]; [docker-mac Dockerfile][dm-dockerfile]). One community report says that image no longer builds, because the Python 3.11 PPA dropped focal ([qnx-macos-qemu PITFALLS §1][eva-pit], Community).
28. **`mkqnximage --run` for QEMU uses bridge networking (`virbr0`), which does not work from Docker on a Mac.** Run Homebrew QEMU yourself on `output/ifs.bin` and `output/disk-qemu.vmdk` instead ([QNX Everywhere QEMU › Upgrade to QEMU 10, Launching QEMU][qe]; [codelab boot.sh][cl-boot], Community).
29. **On Apple silicon everything runs under TCG.** An x86_64 guest cannot use HVF. Two community reports say the 8.0 aarch64le image stops in its GIC startup under `-accel hvf`; no QNX source covers it ([qnx-macos-qemu PITFALLS §9][eva-pit]; [elixir-qnx README › aarch64][elixir], Community). QEMU timing is therefore not real-time evidence.
30. **From SDP 8.0.2, `mkqnximage` puts binaries in `/system/bin`, not `/system/xbin`** ([Migration › mkqnximage][migm]). The OpenSSH 9.9p2 package update needs an extra `sshd-session` snippet before `sshd` works in an mkqnximage image ([8.0.2 Networking release notes › OpenSSH Update][rn802]).

---

## 1. Message passing

### Prototypes and headers (all 8.0, `#include <sys/neutrino.h>` unless noted)

```c
int     ChannelCreate(unsigned flags);                        /* chid, or -1 + errno */
int     ConnectAttach(uint32_t reserved, pid_t pid, int chid, unsigned index, int flags);
long    MsgSend(int coid, const void *smsg, size_t sbytes, void *rmsg, size_t rbytes);
rcvid_t MsgReceive(int chid, void *msg, size_t bytes, struct _msg_info *info);
int     MsgReply(rcvid_t rcvid, long status, const void *msg, size_t bytes);
int     MsgError(rcvid_t rcvid, int error);
int     MsgSendPulse(int coid, int priority, int code, long value);
int     MsgReceivePulse(int chid, void *pulse, size_t bytes, struct _msg_info *info);
int     MsgInfo(rcvid_t rcvid, struct _msg_info *info);

/* <sys/iofunc.h> + <sys/dispatch.h> */
name_attach_t *name_attach(dispatch_t *dpp, const char *path, unsigned flags);
int name_open(const char *name, int flags);
int name_close(int coid);
int name_detach(name_attach_t *attach, unsigned flags);
```

Sources: [ChannelCreate][cc], [ConnectAttach][ca], [MsgSend][ms], [MsgReceive][mr], [MsgReply][mrep], [MsgError][merr], [MsgSendPulse][msp], [MsgReceivePulse][mrp], [MsgInfo][mi], [name_attach][na], [name_open][no], [name_close][nc], [name_detach][nd]. Every one of these has a `*_r()` variant that returns `-errno` and leaves `errno` alone.

### ChannelCreate flags (8.0 list)

| Flag | Effect | Pulse code (value) |
|---|---|---|
| `_NTO_CHF_UNBLOCK` | A REPLY-blocked client that tries to unblock (signal or timeout) stays blocked, and you get a pulse. "In most cases, you'll set" it. | `_PULSE_CODE_UNBLOCK` (rcvid) |
| `_NTO_CHF_DISCONNECT` | A pulse arrives when a client has detached all its connections, or died. You **must** call `ConnectDetach(scoid)`. | `_PULSE_CODE_DISCONNECT` (none; `scoid` field) |
| `_NTO_CHF_COID_DISCONNECT` | A pulse arrives on this channel when a channel *you* are connected to is destroyed. Check that it isn't stale with `ConnectServerInfo(0, coid, NULL) != coid`. | `_PULSE_CODE_COIDDEATH` (coid) |
| `_NTO_CHF_THREAD_DEATH` | A pulse arrives when any thread in the owning process dies. | `_PULSE_CODE_THREADDEATH` (tid) |
| `_NTO_CHF_FIXED_PRIORITY` | Turns off priority inheritance on receive. | — |
| `_NTO_CHF_PRIVATE` | Other processes' `ConnectAttach()` fails with `EPERM`. Needs no `PUBLIC_CHANNEL` ability. | — |
| `_NTO_CHF_INHERIT_RUNMASK` | The receiver takes the sender's runmask. | — |
| `_NTO_CHF_PULSE_POOL` | Private pulse pool, configured with `ChannelCtl(_NTO_CCTL_PULSE_POOL)` or `ChannelCreatePulsePool()`. | — |

Source: [ChannelCreate › Arguments, flag descriptions][cc]. `_NTO_CHF_NET_MSG` is discontinued ([Discontinuation › APIs][dna]).

Pulse-pool and allocation behaviour ([ChannelCreate › Creating a private pulse pool][cc]; [MsgSendPulse › Description][msp]):

- By default, queued pulses come from a global pool. If memory runs out, `MsgSendPulse()` fails with `EAGAIN`.
- If you opt into a *private* pool and it runs dry, the channel owner is killed with `SIGKILL` unless `_NTO_CHO_CUSTOM_EVENT` is set.
- Unblock pulses don't use pool entries.
- The kernel may compress identical consecutive pulses (same priority, code and value) into one queue entry with a 16-bit count.

### Errors that matter

- `ChannelCreate`:
  - `EPERM`: public channel without the ability.
  - `EAGAIN`: out of channels (see `RLIMIT_CHANNELS_NP`).
  - `ENOTSUP`: unsupported flag ([ChannelCreate › Errors][cc]).
- `name_attach`:
  - `EEXIST`: name already attached.
  - `EINVAL`: leading `/`, empty name, or `..`.
  - `EPERM`: missing ability ([name_attach › Errors][na]).
- `name_open`: `ENOENT` when the server isn't up yet, so retry ([name_open › Errors][no]).
- `MsgSend`:
  - `ESRCH`: the server died while you were SEND- or REPLY-blocked.
  - `EBADF`: connection gone.
  - `EINTR`.
  - `ETIMEDOUT` (with `TimerTimeout()`).
  - Whatever the server passed to `MsgError()` ([MsgSend › Errors][ms]).
- `MsgReply` status must not be negative; use `MsgError()` for errors ([MsgReply › Arguments][mrep]). `MsgError(rcvid, -1)` is valid **only** while handling an unblock pulse. It hands the client the `EINTR` or `ETIMEDOUT` that the kernel recorded ([MsgError › Description][merr]).
- `MsgSendPulse`:
  - `EAGAIN`: no memory to queue.
  - `EPERM`: cross-UID without `PROCMGR_AID_CONNECTION`.
  - `ENXIO`: receiver terminating ([MsgSendPulse › Errors][msp]).
  - Priority `-1` means "caller's priority", and 0 becomes 1.
  - Use codes from `_PULSE_CODE_MINAVAIL` to `_PULSE_CODE_MAXAVAIL`; negative codes are the kernel's.

### `struct _pulse` and telling pulses from messages

```c
struct _pulse {
    uint16_t     type;      /* _PULSE_TYPE (0) */
    uint16_t     subtype;   /* _PULSE_SUBTYPE (0) */
    int8_t       code;      /* < 0 = system, _PULSE_CODE_MINAVAIL.._MAXAVAIL = yours */
    uint8_t      zero[3];
    union sigval value;     /* sival_int, sival_ptr, sival_long, sival_ulong */
    int32_t      scoid;
};
```

Source: [_pulse][pulse]. `MsgReceive()` returns `> 0` (an rcvid) for a message, `0` for a pulse, and `-1` for an error. `_msg_info` isn't filled for pulses ([MsgReceive › Description][mr]).

### What a `name_attach()` server receives

- **`_PULSE_CODE_DISCONNECT`**: when a client `name_close()`s every connection, or dies. Call `ConnectDetach(pulse.scoid)` ([name_attach › Examples][na]).
- **`_PULSE_CODE_UNBLOCK`**: a REPLY-blocked client wants out; `value` holds its rcvid. If you reply synchronously you can ignore it. If you hold clients, see §8 ([name_attach › Examples][na]; [_pulse][pulse]).
- **`_PULSE_CODE_COIDDEATH`**: a channel you are connected to died ([ChannelCreate › _NTO_CHF_COID_DISCONNECT][cc]).
- **`_IO_CONNECT`: handle it defensively.** The 8.0 `name_attach()` example doesn't handle `_IO_CONNECT`; it answers every message with `type <= _IO_MAX` with `MsgError(..., ENOSYS)` ([name_attach › Examples][na]). The 8.0 `MsgDeliverEvent()` example still does `case _IO_CONNECT: MsgReply(rcvid, 0, NULL, 0);` ([MsgDeliverEvent › Examples][mde]). The QNX 7.0 docs say name_open sends `_IO_CONNECT` only "if the global name service, gns, is running" ([7.0 name_open][no70]). In 8.0 names are local only: `name_attach` flags are "Currently not used" and `name_open` lists no global flag. So the safe pattern is to reply `EOK` to `_IO_CONNECT` and `ENOSYS` to any other system message. **UNVERIFIED** whether 8.0 ever sends it.
- Names live at `/dev/name/local/<path>`. `name_open()` takes the same short name. Anyone may attach a local name first; if that is a concern, use `resmgr_attach()` instead ([name_attach › Description][na]; [name_open › Description][no]).

### Sketch: server and client

```c
#include <errno.h>
#include <stdint.h>
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/iomsg.h>              /* _IO_CONNECT, _IO_MAX */
#include <sys/neutrino.h>

#define HS_MSG_GET     (_IO_MAX + 1)              /* user message types start above 511 */
#define HS_PULSE_KICK  (_PULSE_CODE_MINAVAIL + 0)
typedef struct { uint16_t type; uint16_t subtype; int32_t arg; } hs_req_t;
typedef union  { uint16_t type; struct _pulse pulse; hs_req_t req; } hs_rx_t; /* >= sizeof(struct _pulse) */

/* server */
name_attach_t *att = name_attach(NULL, "headstart_core", 0);   /* /dev/name/local/headstart_core */
if (att == NULL) { /* errno: EEXIST (name taken), EPERM, EAGAIN, ... */ }
for (;;) {
    hs_rx_t rx; struct _msg_info info;
    rcvid_t rcvid = MsgReceive(att->chid, &rx, sizeof rx, &info);
    if (rcvid == -1) { if (errno == EINTR) continue; break; }
    if (rcvid == 0) {                                  /* pulse: never reply */
        if (rx.pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(rx.pulse.scoid);
        continue;                                      /* UNBLOCK/COIDDEATH/HS_PULSE_KICK ... */
    }
    if (rx.type == _IO_CONNECT) { MsgReply(rcvid, EOK, NULL, 0); continue; }  /* defensive */
    if (rx.type <= _IO_MAX)     { MsgError(rcvid, ENOSYS);       continue; }
    if (info.msglen < (ssize_t)sizeof rx.req) { MsgError(rcvid, EBADMSG); continue; }
    int32_t out = rx.req.arg + 1;
    MsgReply(rcvid, EOK, &out, sizeof out);
}

/* client */
int coid = name_open("headstart_core", 0);             /* -1/ENOENT until the server is up */
hs_req_t req = { .type = HS_MSG_GET, .arg = 41 }; int32_t out;
if (MsgSend(coid, &req, sizeof req, &out, sizeof out) == -1) { /* ESRCH = server died */ }
MsgSendPulse(coid, -1, HS_PULSE_KICK, 0);              /* non-blocking; -1 = my priority */
name_close(coid);
```

When you create a connection yourself, use `ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0)`. In 8.0 the first argument is `reserved` and must be 0. Without `_NTO_SIDE_CHANNEL` the coid lands in the fd space and can collide with stdout ([ConnectAttach › Arguments, Description][ca]).

---

## 2. Priority inheritance through message passing (8.0)

- **Up and down.** A server thread takes the priority of the highest-priority sender, and the change happens *at send time* when the sender outranks it. The priority is **lowered** when it receives from a lower-priority thread or a lower-priority pulse. It **does not revert** on reply; it stays until the next receive or an explicit `pthread_setschedparam()` or `pthread_setschedprio()` ([Priority inheritance and messages][pim]).
- **Privileged cap.** If the sender's priority is privileged and the server lacks `PROCMGR_AID_PRIORITY`, the server is boosted only to the highest unprivileged priority ([Priority inheritance and messages][pim]).
- **Busy server (no RECEIVE-blocked thread).** The kernel boosts an associated server thread even though it is working for someone else.
  - The [Server boost][sb] page says "the kernel boosts the priority of one server thread that's associated with the channel". A thread is associated with the last channel it received on; `MsgReceive(-1, ...)` dissociates it.
  - [ChannelCreate › Description][cc] says it boosts "all threads in the process that have received a message from the channel in the past".
  - Either way the boost is a workaround: QNX calls it a symptom of a poorly configured server. Keep at least one thread RECEIVE-blocked ([Server boost][sb]).
- **Pulses.** Receiving threads "inherit the priorities of the sending threads and pulses" ([Priority inheritance and messages][pim]).
  - Pulses queue in priority order, then time order ([ChannelCreate › Creating a private pulse pool][cc]; [MsgReceive][mr]).
  - `MsgSendPulse(..., -1, ...)` uses the caller's priority ([MsgSendPulse][msp]).
  - A `SIGEV_PULSE` carries `sigev_priority`. `SIGEV_PULSE_PRIO_INHERIT` means "the initial priority of the process". An out-of-range priority fails (`EPERM`/`EINVAL`) unless `procnto -P ...s` saturates it ([sigevent › SIGEV_PULSE][sev]; [MsgDeliverEvent › Description][mde]).
- **Disable per channel** with `ChannelCreate(_NTO_CHF_FIXED_PRIORITY | ...)`, and hand the channel to the dispatch layer with `dispatch_create_channel(chid, 0)` ([ChannelCreate][cc]; [dispatch_create_channel][dcc]). For a resource manager, set at least `_NTO_CHF_UNBLOCK | _NTO_CHF_DISCONNECT` on a channel you create yourself ([dispatch_create_channel › Description][dcc]).
- **Sporadic threads should receive on `_NTO_CHF_FIXED_PRIORITY` channels**, or inheritance will move their priority off N and L ([Sporadic scheduling › Effect of priority inheritance][spor]).

```c
int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_UNBLOCK | _NTO_CHF_DISCONNECT);
dispatch_t *dpp = dispatch_create_channel(chid, 0);   /* thread priority no longer follows clients */
```

The codelab measured this on 8.0 under QEMU. With `dispatch_create()`, `pidin` showed `10f` after a shell `cat`; with the fixed-priority channel it stayed `20f` ([codelab README › 7][cl-readme], [ticks.c][cl-ticks], Community).

---

## 3. Scheduling: SCHED_FIFO and SCHED_SPORADIC

- **Policies in 8.0:** `SCHED_FIFO`, `SCHED_RR` (timeslice of 4 × the clock period), `SCHED_OTHER` (the same as RR; not recommended) and `SCHED_SPORADIC`. There are also two special policies: `SCHED_HIGH_PRIORITY_IST` (ISTs only) and `SCHED_OFFLINING` (needs the `runstate` ability) ([pthread_setschedparam › policy][psp]; [Programmer's Guide › Scheduling policies][pgs]).
- **SCHED_SPORADIC is supported in 8.0.** Evidence:
  - It is documented in [sched_param][sp], [pthread_setschedparam][psp], [SchedSet][ss], [sched_setscheduler][ssch] and [Sporadic scheduling][spor].
  - `pidin` shows policy letter `s` ([pidin › p][pidin]).
  - `on -p` accepts `s:low_priority:max_repl:repl_period:init_budget`, times in ms ([on › -p][on]).
  - This was **not run** by anyone in the cited sources (see Open uncertainties).
- **APS is gone.** "Adaptive partitioning scheduler (APS) — Discontinued — Alternative: N/A" ([Discontinuation › General/system][dng]). "QNX OS 8.0 does not support adaptive partitioning" ([IDE › Configuring APS][ide-tn]). To get capped CPU use, use sporadic scheduling.

### `struct sched_param` (8.0, `<sched.h>`)

```c
struct sched_param {
    int32_t sched_priority;       /* set this */
    int32_t sched_curpriority;    /* read-only: current (inherited) priority */
    union { int32_t reserved[8];
            struct { int32_t __ss_low_priority; int32_t __ss_max_repl;
                     struct timespec __ss_repl_period; struct timespec __ss_init_budget; } __ss;
    } __ss_un;
};
#define sched_ss_low_priority  __ss_un.__ss.__ss_low_priority
#define sched_ss_max_repl      __ss_un.__ss.__ss_max_repl
#define sched_ss_repl_period   __ss_un.__ss.__ss_repl_period
#define sched_ss_init_budget   __ss_un.__ss.__ss_init_budget
```

Source: [sched_param › Synopsis][sp].

Limits:

- `sched_priority > sched_ss_low_priority`.
- `sched_ss_init_budget` < `sched_ss_repl_period`.
- `sched_ss_max_repl` in 1 to `SS_REPL_MAX`. The value of `SS_REPL_MAX` is not documented.
- Otherwise `EINVAL` ([sched_param › Note][sp]; [pthread_attr_setschedparam › Returns][pasp]).
- QNX allows at most one pending replenishment and tops the budget back up to C at each replenishment ([Sporadic scheduling][spor]).

Wrap a priority in `SCHED_PRIO_LIMIT_ERROR(p)` or `SCHED_PRIO_LIMIT_SATURATE(p)` to choose what happens when it is out of range ([sched_param › sched_priority][sp]).

### Setting it

```c
/* this thread: sporadic, N=30, L=10, C=2 ms every T=10 ms */
struct sched_param sp = { .sched_priority = 30 };
sp.sched_ss_low_priority = 10;
sp.sched_ss_init_budget  = (struct timespec){ .tv_sec = 0, .tv_nsec =  2000000 };
sp.sched_ss_repl_period  = (struct timespec){ .tv_sec = 0, .tv_nsec = 10000000 };
sp.sched_ss_max_repl     = 4;
int err = pthread_setschedparam(pthread_self(), SCHED_SPORADIC, &sp);   /* returns EOK or an errno value */

/* a child process at SCHED_FIFO 20 (main thread) */
posix_spawnattr_t a; posix_spawnattr_init(&a);
struct sched_param cp = { .sched_priority = 20 };
posix_spawnattr_setschedpolicy(&a, SCHED_FIFO);
posix_spawnattr_setschedparam(&a, &cp);
posix_spawnattr_setflags(&a, POSIX_SPAWN_SETSCHEDULER);  /* POSIX flags only; QNX flags via setxflags */
pid_t pid; err = posix_spawn(&pid, "/system/bin/hs_sensor", NULL, &a, argv, NULL);  /* errno value */
posix_spawnattr_destroy(&a);
```

Sources: [pthread_setschedparam][psp]; [posix_spawnattr_setschedpolicy][psaspol]; [posix_spawnattr_setschedparam][psasp]; [posix_spawnattr_setflags][psaf]; [posix_spawn › Attributes table][pspawn].

- For new threads, `pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED)` is required, or the policy attribute is ignored ([sched_param › Examples][sp]; [pthread_attr_setschedpolicy][paspol]).
- `SchedSet(pid, tid, policy, &param)` is the kernel call; QNX recommends the pthread functions ([SchedSet][ss]).
- `sched_setscheduler()` and `sched_setparam()` act on thread 1 of `pid`, or on the caller when `pid == 0` ([Programmer's Guide › Scheduling policies][pgs]).
- **Privilege:** raising a priority above the unprivileged maximum needs `PROCMGR_AID_PRIORITY`. Changing another UID's process needs `PROCMGR_AID_SCHEDULE` ([Abilities Reference › priority, schedule][abref]). Root has every ability by default ([Abilities › Root and non-root][ab]).
- **From a startup script:** `on -p 20f cmd` runs at FIFO 20. The sporadic form is `on -p 30s:10:4:10:2 cmd`; the exact concatenation is assumed from `-p priority[policy]` and is **UNVERIFIED** ([on › -p][on]).

---

## 4. Timers that deliver pulses

```c
#include <signal.h>
#include <time.h>
#include <sys/neutrino.h>
int timer_create(clockid_t clock_id, struct sigevent *evp, timer_t *timerid);           /* 0 / -1+errno */
int timer_settime(timer_t timerid, int flags, const struct itimerspec *value, struct itimerspec *ovalue);
```

Sources: [timer_create][tc], [timer_settime][ts].

- `CLOCK_MONOTONIC` "always increases at a constant rate and can't be adjusted". With `TIMER_ABSTIME` its epoch is kernel initialization ([timer_create › clock_id][tc]; [timer_settime › TIMER_ABSTIME][ts]).
- **Registration:** the timer's event "doesn't need to be registered" ([timer_create › evp][tc]). Registration (`MsgRegisterEvent(&ev, coid)`) is needed for events that another process delivers, such as a server calling `MsgDeliverEvent()`. In 8.0 unregistered cross-process events are not delivered ([Migration › Unregistered events][migk]; [MsgRegisterEvent][mre]; [MsgDeliverEvent › Errors EACCES][mde]).
  - `MsgRegisterEvent()` replaces your struct with a handle, so keep a copy if you'll re-register ([MsgRegisterEvent › Description][mre]).
  - `SIGEV_MAKE_UPDATEABLE(&ev)` lets the server set the value. `SIGEV_FLAG_CODE_UPDATEABLE` lets it set the code ([sigevent › Extra bits][sev]).
- **Limit:** at most 50 timer events fire per clock tick; the rest wait for the next tick ([timer_create › Note][tc]).
- A timer that pulses a process owned by a different user needs `PROCMGR_AID_CONNECTION` ([timer_create › Note][tc]).

```c
int chid = ChannelCreate(_NTO_CHF_PRIVATE);                 /* internal-only channel, no PUBLIC_CHANNEL needed */
int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
struct sigevent ev;
SIGEV_PULSE_INIT(&ev, coid, 20 /* pulse prio = handler prio */, HS_PULSE_TICK, 0); /* value -> sival_ptr */
timer_t tid;
if (timer_create(CLOCK_MONOTONIC, &ev, &tid) == -1) { /* errno */ }
struct itimerspec its = { .it_value = {0, 10000000}, .it_interval = {0, 10000000} };      /* 10 ms period */
timer_settime(tid, 0, &its, NULL);
/* MsgReceive(chid, ...) == 0 && pulse.code == HS_PULSE_TICK */
```

Sources: [timer_create › Examples][tc]; [sigevent › SIGEV_PULSE][sev]; [procmgr_event_notify › Examples][pen] (same private-channel pattern). Inside a dispatch loop, use `code = pulse_attach(dpp, MSG_FLAG_ALLOC_PULSE, 0, handler, NULL)` and `coid = message_connect(dpp, MSG_FLAG_SIDE_CHANNEL)` instead ([pulse_attach][pat]; [message_connect][mcon]; [codelab ticks.c][cl-ticks], Community).

For client-side timeouts on a blocking call, call `TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, &ev, &ns, NULL)` immediately before `MsgSend()`. It fails with `ETIMEDOUT` ([TimerTimeout][tt]).

---

## 5. ClockCycles() and converting to seconds

```c
#include <sys/neutrino.h>
#include <sys/syspage.h>
#include <inttypes.h>
uint64_t t0 = ClockCycles();
/* ... */
uint64_t cycles = ClockCycles() - t0;
double secs = (double)cycles / (double)SYSPAGE_ENTRY(qtime)->cycles_per_sec;
```

Sources: [ClockCycles][ccy]; [SYSPAGE_ENTRY › qtime][spe].

- On x86, `ClockCycles()` reads the TSC; on ARM it reads `CNTVCT_EL0`. QNX requires the counter to be synchronized across cores ([ClockCycles][ccy]).
- On x86_64 the frequency "is not exact and may vary from boot to boot" unless startup is given `-f`. AArch64 reads it from a register ([ClockCycles][ccy]).
- For timestamps in ns, prefer `uint64_t clock_gettime_mon_ns(void)` from `<time.h>`. It is new in 8.0, with hardware granularity, because the kernel is tickless. The `qtime` `nsec` field is obsolete ([clock_gettime_ns][cgns]; [Migration › Clock tick and granularity][migk]). It is a QNX extension, so it needs `_QNX_SOURCE` under `-std=c11` ([qcc › -std][qcc]).

---

## 6. Shared memory

```c
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>
int   shm_open(const char *name, int oflag, mode_t mode);          /* fd, or -1 + errno */
int   ftruncate(int fd, off_t length);
void *mmap(void *addr, size_t len, int prot, int flags, int fd, off_t off);  /* MAP_FAILED on error */
int   shm_unlink(const char *name);
```

Sources: [shm_open][shmo], [ftruncate][ftr], [mmap][mmap], [shm_unlink][shmu].

- **Naming:** `"/x"` maps to `/dev/shmem/x`, and `"x"` maps to `/dev/shmem/<cwd>/x`. Always use a leading slash ([shm_open › Description][shmo]).
- **Persistence:** "The state of the shared memory object, including all data associated with it, persists until the object is unlinked and all other references are gone." A crashed creator leaves the object in place ([shm_open][shmo]). `shm_unlink()` removes the name, and the memory goes when the last fd or mapping goes ([shm_unlink][shmu]).
- Other behaviour:
  - `shm_open()` sets `FD_CLOEXEC`, so spawned children don't inherit the fd ([shm_open][shmo]).
  - `O_CREAT | O_EXCL` atomically detects "I'm first" ([shm_open › oflag][shmo]).
  - `mmap()` with neither `MAP_SHARED` nor `MAP_PRIVATE` fails with `EINVAL`; use `MAP_SHARED` for shm ([mmap][mmap]).
- **Cross-process locks:** initialize with `PTHREAD_PROCESS_SHARED` and keep them in the shared mapping ([Migration › Synchronization primitives sharing][migk]).
  - The discontinuation table names "POSIX robust mutexes" as the replacement for `SyncMutexEvent` and `SyncMutexRevive` ([Discontinuation › Kernel][dnk]). That suggests robust mutexes exist in 8.0, but their API was not checked (**UNVERIFIED**).
  - A lock-free C11 `_Atomic` seqlock in `/dev/shmem` was run across processes on 8.0 by hack-qnx ([hack-qnx src/qnx/README.md][hq-qnxreadme], Community).

```c
int fd = shm_open("/headstart_state", O_RDWR | O_CREAT, 0660);
if (fd == -1 || ftruncate(fd, sizeof(hs_state_t)) == -1) { /* errno */ }
hs_state_t *st = mmap(NULL, sizeof *st, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
close(fd);                                       /* the mapping stays valid */
if (st == MAP_FAILED) { /* errno */ }
```

---

## 7. Process supervision

### posix_spawn on 8.0

```c
#include <spawn.h>
int posix_spawn (pid_t *pid, const char *path, const posix_spawn_file_actions_t *fa,
                 const posix_spawnattr_t *attrp, char *const argv[], char *const envp[]);
int posix_spawnp(pid_t *pid, const char *file, ...same...);          /* both return EOK or errno value */
int posix_spawnattr_setflags (posix_spawnattr_t *attrp, short flags);      /* POSIX flags only */
int posix_spawnattr_setxflags(posix_spawnattr_t *attrp, uint32_t flags);   /* POSIX + QNX flags */
```

Sources: [posix_spawn][pspawn], [posix_spawnattr_setflags][psaf], [posix_spawnattr_setxflags][psax].

- **Defaults:** the child uses the *calling thread's* policy and parameters, inherits ignored signals (including an ignored `SIGCHLD`) and the signal mask, gets a 512 KB main stack, and "becomes a zombie on its death" ([posix_spawn › Description][pspawn]).
- `argv` may be `NULL` as a QNX extension, meaning `{path, NULL}`, and `envp == NULL` inherits the environment ([posix_spawn › Arguments][pspawn]).
- **Scheduling at spawn:**
  - `POSIX_SPAWN_SETSCHEDULER` with `posix_spawnattr_setschedpolicy()` and `posix_spawnattr_setschedparam()` sets policy and parameters.
  - `POSIX_SPAWN_SETSCHEDPARAM` alone keeps the parent's policy.
  - `posix_spawn()` "blocks until the initialization of the child process is complete", at the child's priority. That inverts priority if the child is lower than the parent ([posix_spawn › CAUTION, table][pspawn]).
- QNX extended flags (set with `setxflags`) include `POSIX_SPAWN_SETSTACKMAX`, `POSIX_SPAWN_SETCWD`, `POSIX_SPAWN_NOZOMBIE`, `POSIX_SPAWN_SEARCH_PATH` and `POSIX_SPAWN_HOLD` ([posix_spawnattr_setxflags][psax]).
- Abilities checked: `PROCMGR_AID_SPAWN`, plus `PROCMGR_AID_PRIORITY` for a child above the unprivileged maximum ([posix_spawn › abilities table][pspawn]).

### Detecting child death

- **`waitpid()` and `waitid()`** (`<sys/wait.h>`) block until a child changes state.
  - `waitid(P_ALL, 0, &si, WEXITED)` fills `si.si_pid`, `si.si_code` and `si.si_status` (`si_signo` is always `SIGCHLD`).
  - **Don't set `SIGCHLD` to `SIG_IGN`**: children then never become zombies and `wait*()` can't see them.
  - `ECHILD` means there are no children ([waitpid][wp]; [waitid][wid]).
- **`procmgr_event_notify(PROCMGR_EVENT_PROCESS_DEATH, &ev)`** fires for *any* process death.
  - It needs `MsgRegisterEvent(&ev, SYSMGR_COID)`.
  - It gives the pid in `sigev_value` only when `SIGEV_MAKE_UPDATEABLE` is set.
  - `procmgr_event_notify_add()` allows more than one request ([procmgr_event_notify][pen]; [procmgr_event_notify_add][pena]).
  - You still need `waitpid()` to reap zombies.
- **Disconnect pulse:** if each child keeps a `name_open()` connection to the supervisor, the kernel detaches it when the child dies and the supervisor gets `_PULSE_CODE_DISCONNECT` with that client's `scoid` ([ChannelCreate › _NTO_CHF_DISCONNECT][cc]). This is derived from the docs, not tested.
- **QPLMS** (QNX Process Launch and Monitor Service) replaces the deprecated HAM ([Discontinuation › General/system][dng]). hack-qnx found `plms` and `plmsctrl` absent from its mkqnximage target ([hack-qnx src/qnx/README.md][hq-qnxreadme], Community).

### Recommended pattern for fast restarts (derived from the docs above)

1. Set up the supervisor first. Its main thread runs at a high `SCHED_FIFO` priority, owns a `name_attach()` channel for heartbeats, and keeps one `posix_spawnattr_t` per child so restarts do no set-up work.
2. A reaper thread blocks in `waitid(P_ALL, 0, &si, WEXITED)`. For each death it sends `MsgSendPulse(self_coid, prio, HS_PULSE_CHILD_EXIT, si.si_pid)` to the supervisor's own channel, and the main loop respawns at once.
3. For hung children rather than dead ones, use heartbeat pulses checked by a periodic timer pulse. Then `kill(pid, SIGKILL)`, and the reaper takes it from there.

```c
static void *reaper(void *arg) {               /* arg: side-channel coid to our own channel */
    int coid = *(int *)arg;
    for (;;) {
        siginfo_t si;
        if (waitid(P_ALL, 0, &si, WEXITED) == 0)
            MsgSendPulse(coid, HS_SUP_PRIO, HS_PULSE_CHILD_EXIT, (long)si.si_pid);
        else if (errno == ECHILD)
            sem_wait(&g_have_children);        /* main posts after each successful spawn */
    }
    return NULL;
}
```

hack-qnx's supervisor used a plain blocking `waitpid(-1, &status, 0)` loop with `posix_spawn` and restarted workers on 8.0 ([hack-qnx qw_supervisor.c][hq-sup], Community).

---

## 8. Resource manager: `/dev/headstart/status` and `/dev/headstart/events`

### Prototypes (8.0)

```c
#include <sys/iofunc.h>      /* first */
#include <sys/dispatch.h>
dispatch_t *dispatch_create(void);                          /* = dispatch_create_channel(-1, 0); public channel */
dispatch_t *dispatch_create_channel(int chid, unsigned flags);
void iofunc_func_init(unsigned nconnect, resmgr_connect_funcs_t *connect, unsigned nio, resmgr_io_funcs_t *io);
#define iofunc_attr_init(attr, mode, dattr, info) ...       /* iofunc_attr_init_sized() underneath */
int  resmgr_attach(dispatch_t *dpp, resmgr_attr_t *attr, const char *path, enum _file_type file_type,
                   unsigned flags, const resmgr_connect_funcs_t *connect_funcs,
                   const resmgr_io_funcs_t *io_funcs, RESMGR_HANDLE_T *handle);   /* link id or -1 */
int  iofunc_read_verify(resmgr_context_t *ctp, io_read_t *msg, iofunc_ocb_t *ocb, int *nonblock);
int  iofunc_unblock_default(resmgr_context_t *ctp, io_pulse_t *msg, iofunc_ocb_t *ocb);
int  iofunc_close_dup_default(resmgr_context_t *ctp, io_close_t *msg, iofunc_ocb_t *ocb);
int  iofunc_devctl_default(resmgr_context_t *ctp, io_devctl_t *msg, iofunc_ocb_t *ocb);
/* io table: int (*read)(resmgr_context_t*, io_read_t*, RESMGR_OCB_T*); likewise write, devctl,
   unblock(io_pulse_t*), close_dup(io_close_t*), read64, write64, ... */
```

Sources: [dispatch_create][dc], [dispatch_create_channel][dcc], [iofunc_func_init][iffi], [iofunc_attr_init][iai], [resmgr_attach][ra], [iofunc_read_verify][irv], [iofunc_unblock_default][iud], [iofunc_close_dup_default][icdd], [iofunc_devctl_default][idd], [resmgr_io_funcs_t][rio].

Notes:

- `resmgr_attach()` stores *pointers* to the function tables and the handle, so make them static or global ([resmgr_attach › Using POSIX functions][ra]).
- It needs `PROCMGR_AID_PATHSPACE`, and it fails with `EINVAL` if called after `dispatch_context_alloc()` with bigger sizes ([resmgr_attach › Note, Errors][ra]).
- `resmgr_attr_t` is `{ unsigned flags; unsigned nparts_max; size_t msg_max_size; int (*other_func)(...); unsigned reserved[4]; }`. The examples use `nparts_max = 1` and `msg_max_size = 2048` ([resmgr_attach › resmgr_attr_t][ra]).
- 8.0 adds `read64` and `write64` slots. The client sends `_IO_READ64` only for reads over 4 GB, but QNX's samples set `io_funcs.read64 = io_read;` too. Read the size with `_IO_READ_GET_NBYTES(msg)` ([Handling the _IO_READ message][rwread]; [Sample _IO_READ][rwsample]).

### Two files under one directory

Call `resmgr_attach()` twice on one `dpp`, once for `"/dev/headstart/status"` and once for `"/dev/headstart/events"`, each with its own `iofunc_attr_t` and, if needed, its own `resmgr_io_funcs_t`.

- Two file paths that share a parent are allowed: "File /a/b, File /a/b/c → Yes" ([resmgr_attach › _RESMGR_FLAG_DIR tables][ra]).
- Tell the files apart in shared handlers with `ocb->hdr.attr == &events_attr`.
- The alternative is one `_RESMGR_FLAG_DIR` attach at `/dev/headstart` with a custom open handler ([resmgr_attach › flags][ra]).
- **UNVERIFIED for 8.0:** that `ls /dev/headstart` lists both entries (procnto synthesizing the directory).

### Per-open state: extend the OCB

```c
struct hs_ocb;
#define IOFUNC_OCB_T struct hs_ocb        /* both before <sys/iofunc.h> */
#define RESMGR_OCB_T struct hs_ocb
#include <sys/iofunc.h>
#include <sys/dispatch.h>
typedef struct hs_ocb { iofunc_ocb_t hdr; /* MUST be first */ uint64_t next_seq; } hs_ocb_t;

static IOFUNC_OCB_T *hs_ocb_calloc(resmgr_context_t *ctp, IOFUNC_ATTR_T *attr) {
    (void)ctp; (void)attr;                                    /* -Wextra -Werror: unused parameters */
    hs_ocb_t *o = calloc(1, sizeof *o);
    if (o) o->next_seq = ring_oldest_seq();                   /* or ring_next_seq() for "new events only" */
    return o;
}
static void hs_ocb_free(IOFUNC_OCB_T *o) { waiters_forget(o); free(o); }
static iofunc_funcs_t ocb_funcs = { .nfuncs = _IOFUNC_NFUNCS, .ocb_calloc = hs_ocb_calloc, .ocb_free = hs_ocb_free };
static iofunc_mount_t mount = { .funcs = &ocb_funcs };       /* set status_attr.mount = events_attr.mount = &mount */
```

Sources: [Extending the OCB and attribute structures][xocb]. Designated-initializer form taken from code that compiled on 8.0 ([hack-qnx qw_resmgr.c][hq-resmgr], Community). The `iofunc_*` helpers take `iofunc_ocb_t *`, so pass `&ocb->hdr`.

The plain `ocb->offset` (`off_t`) also works as a cursor, but `iofunc_lseek_default()` will move it ([iofunc_ocb_t][ocb]).

### Blocking "tail -f" read with unblock handling

These are the rules from QNX's docs:

- Check `iofunc_read_verify(..., &nonblock)`, and return `EAGAIN` if `O_NONBLOCK` is set.
- Otherwise save `ctp->rcvid` and return `_RESMGR_NOREPLY`.
- Later, reply with `MsgReply(saved_rcvid, nbytes, buf, nbytes)`.
- Keep a list of blocked clients.
- Unblock them in `close_dup`, matching `ctp->info.coid` and `ctp->info.scoid`, with `MsgError(rcvid, EBADF)`. `close_dup` runs **without** the attr locked.
- In the `unblock` handler, call `iofunc_unblock_default()` first, confirm with `MsgInfo()` and `_NTO_MI_UNBLOCK_REQ`, then `MsgError(rcvid, -1)`.

Sources: [Methods of returning and replying › Leaving the client blocked][rwret]; [Unblocking if someone closes a file descriptor][rwunb]; [Handling client unblocking][sigunb].

```c
typedef struct { rcvid_t rcvid; hs_ocb_t *ocb; size_t want; int32_t coid, scoid; } waiter_t;
static waiter_t g_wait[16];                       /* rcvid 0 = free slot (0 is never a message rcvid) */
static char     g_out[2048];

static int events_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int nonblock = 0, st = iofunc_read_verify(ctp, msg, &ocb->hdr, &nonblock);
    if (st != EOK) return st;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    size_t want = _IO_READ_GET_NBYTES(msg);
    size_t n = want ? ring_copy(ocb, g_out, want) : 0;   /* whole events from ocb->next_seq, at most
                                                            min(want, sizeof g_out) bytes; advances it */
    if (n > 0 || want == 0) { _IO_SET_READ_NBYTES(ctp, n); SETIOV(ctp->iov, g_out, n); return _RESMGR_NPARTS(n ? 1 : 0); }
    if (nonblock) return EAGAIN;
    if (!waiter_add(ctp->rcvid, ocb, want, ctp->info.coid, ctp->info.scoid)) return EAGAIN;
    return _RESMGR_NOREPLY;                               /* client stays REPLY-blocked */
}

static void publish(const hs_event_t *e) {                /* runs on the resmgr thread (pulse/write handler) */
    ring_push(e);
    for (size_t i = 0; i < 16; i++) {
        waiter_t *w = &g_wait[i];
        if (!w->rcvid) continue;
        size_t n = ring_copy(w->ocb, g_out, w->want);
        if (n) { MsgReply(w->rcvid, (long)n, g_out, n); w->rcvid = 0; }   /* status MUST = byte count */
    }
}

static int events_unblock(resmgr_context_t *ctp, io_pulse_t *msg, RESMGR_OCB_T *ocb) {
    int st = iofunc_unblock_default(ctp, msg, &ocb->hdr);
    if (st != _RESMGR_DEFAULT) return st;
    struct _msg_info info;
    if (MsgInfo(ctp->rcvid, &info) == -1 || !(info.flags & _NTO_MI_UNBLOCK_REQ)) return _RESMGR_NOREPLY;
    for (size_t i = 0; i < 16; i++)
        if (g_wait[i].rcvid == ctp->rcvid) { MsgError(ctp->rcvid, -1); g_wait[i].rcvid = 0; }  /* EINTR/ETIMEDOUT */
    return _RESMGR_NOREPLY;
}

static int events_close_dup(resmgr_context_t *ctp, io_close_t *msg, RESMGR_OCB_T *ocb) {
    for (size_t i = 0; i < 16; i++) {
        waiter_t *w = &g_wait[i];
        if (w->rcvid && w->coid == ctp->info.coid && w->scoid == ctp->info.scoid) { MsgError(w->rcvid, EBADF); w->rcvid = 0; }
    }
    return iofunc_close_dup_default(ctp, msg, &ocb->hdr);
}
```

Wiring and the main loop:

```c
static resmgr_connect_funcs_t cf; static resmgr_io_funcs_t status_io, events_io;
iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &cf, _RESMGR_IO_NFUNCS, &status_io);
iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &cf, _RESMGR_IO_NFUNCS, &events_io);
events_io.read = events_io.read64 = events_read;
events_io.unblock = events_unblock;  events_io.close_dup = events_close_dup;
status_io.read = status_io.read64 = status_read;  status_io.devctl = hs_devctl;
resmgr_attr_t ra = { .nparts_max = 1, .msg_max_size = 2048 };
/* resmgr_attach(dpp, &ra, "/dev/headstart/status", _FTYPE_ANY, 0, &cf, &status_io, &status_attr); ... events ... */
/* pulse_attach(...) for producers/timers, THEN: */
dispatch_context_t *ctp = dispatch_context_alloc(dpp);
for (;;) { dispatch_context_t *n = dispatch_block(ctp); if (!n) { if (errno == EINTR) continue; break; }
           ctp = n; dispatch_handler(ctp); }
```

Sources: [resmgr_attach › Examples][ra]; [Sample _IO_READ][rwsample]; [codelab hello.c][cl-hello] and [ticks.c][cl-ticks] (Community; compiled with `-Werror`).

- Keep the resource manager single-threaded, so handlers never run at the same time and need no locks ([codelab README › 4][cl-readme], Community).
- A thread pool needs attr and OCB locking. In particular, set up all OCB fields before `resmgr_open_bind()` ([Handling client unblocking][sigunb]; [Multithreaded example][mt]).
- **`xtype`:** reject anything other than `_IO_XTYPE_NONE`. `pread` uses `_IO_XTYPE_OFFSET` and `readcond` uses `_IO_XTYPE_READCOND` ([xtype][xtype]). Getting Started says to return `EINVAL`, while the QNX samples return `ENOSYS` ([Read I/O handler][gsread]).

### Custom devctl

The `<devctl.h>` macros: `__DIOF(class, cmd, type)` reads from the device, `__DIOT` writes to it, `__DIOTF` does both and `__DION` passes no data.

- Bits: class in bits 15..8, cmd in bits 7..0, `sizeof(type)` in bits 29..16 (must be < 16 KB), direction in bits 31..30 ([Handling devctl() messages][mdev]; [devctl › Device-control commands][devctl]).
- `get_device_command()`, `get_device_direction()` and `get_device_size()` decode a command ([devctl][devctl]).
- **Command numbers:** QNX's own samples use `_DCMD_MISC` (`__DIOT(_DCMD_MISC, 0x54, ...)` in [Handling devctl() messages][mdev], and `MY_CMD_CODE + n` in [Sample _IO_DEVCTL][mdevs]). Getting Started says "0x0000 through 0x0FFF inclusive is reserved for QNX" ([Device control I/O handler › Available dcmd values][gsdev]). Those two statements conflict; see Open uncertainties. hack-qnx used `__DIOTF(_DCMD_MISC, 1, ...)` on 8.0 ([hack-qnx qw_ipc.h][hq-ipc], Community).
- **Handler rules:**
  - Call `iofunc_devctl_default()` first and pass on anything except `_RESMGR_DEFAULT`.
  - Check permissions per command with `ocb->hdr.ioflag & _IO_FLAG_RD/_IO_FLAG_WR`.
  - The input length is `ctp->size - sizeof(msg->i)`.
  - Check `ctp->info.dstmsglen` before you reply.
  - The payload is at `_IO_INPUT_PAYLOAD(msg)`, and output data goes at the same offset.
  - Always reply with the header.
  - `iofunc_devctl_verify()` is deprecated.
  - Unknown commands return `ENOSYS`, which the client sees as `ENOTTY`.
  - Sources: [Getting Started devctl example][gsdevs]; [Device control I/O handler][gsdev]; [Sample _IO_DEVCTL][mdevs]; [Discontinuation › APIs][dna].

```c
#define HS_DCMD_GET_STATUS __DIOF(_DCMD_MISC, 0x01, hs_status_t)    /* shared header */

static int hs_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int st = iofunc_devctl_default(ctp, msg, &ocb->hdr);
    if (st != _RESMGR_DEFAULT) return st;
    switch (msg->i.dcmd) {
    case HS_DCMD_GET_STATUS: {
        if (!(ocb->hdr.ioflag & _IO_FLAG_RD)) return EPERM;
        if (ctp->info.dstmsglen < (ssize_t)(sizeof msg->o + sizeof(hs_status_t))) return EINVAL;
        hs_status_t *out = _IO_INPUT_PAYLOAD(msg);        /* same offset in input and output */
        fill_status(out);
        memset(&msg->o, 0, sizeof msg->o);
        return _RESMGR_PTR(ctp, &msg->o, sizeof msg->o + sizeof *out);
    }
    default: return ENOSYS;
    }
}
/* client */
hs_status_t s; int err = devctl(fd, HS_DCMD_GET_STATUS, &s, sizeof s, NULL);   /* EOK or errno value */
```

In a startup script, run `waitfor /dev/headstart/status 10` after starting the manager in the background, or the first `cat` races it ([codelab README › 5][cl-readme], Community). QNX prefers `secpol_resmgr_attach()` to avoid that race when you use security policies ([Migration › Security › resmgr_attach()][migs]).

---

## 9. slog2

```c
#include <sys/slog2.h>          /* link with -lslog2 */
int slog2_register(slog2_buffer_set_config_t *config, slog2_buffer_t *handles, uint32_t flags); /* 0 / -1+errno */
int slog2f(slog2_buffer_t buffer, uint16_t code, uint8_t severity, const char *format, ...);   /* 0 / -1 */
int slog2c(slog2_buffer_t buffer, uint16_t code, uint8_t severity, const char *data);          /* fastest */
typedef struct { const char *buffer_name; int num_pages; } slog2_buffer_config_t;              /* 4 KB pages */
typedef struct { int num_buffers; const char *buffer_set_name; uint8_t verbosity_level;
                 slog2_buffer_config_t buffer_config[SLOG2_MAX_BUFFERS]; uint32_t max_retries; }
        slog2_buffer_set_config_t;
```

Sources: [slog2_register][s2r], [slog2f][s2f], [slog2c][s2c].

- The severity levels are `SLOG2_SHUTDOWN` (0), `CRITICAL`, `ERROR`, `WARNING`, `NOTICE`, `INFO`, `DEBUG1` and `DEBUG2` (7).
- `verbosity_level` is the least severe level that still gets logged; anything less severe (a higher number) is dropped ([slog2_register][s2r]; [slog2info › -s][s2i]).
- `slogger2` must be running; `slog2_register()` fails with `ENOENT` otherwise ([slog2_register › Errors][s2r]).
- Strings are truncated at 512 bytes by default (`slogger2 -M`, range 32 to 2048, or `SLOG2_MAX_LOG_SIZE=` per process) ([slog2f][s2f]; [slogger2 › -M][slogger2]).
- Pass `NULL` as the buffer to use `slog2_set_default_buffer()`'s buffer ([slog2f › Arguments][s2f]).
- `syslogd` is discontinued, and its API logs to slogger2 ([Discontinuation › General/system][dng]).

```c
static slog2_buffer_t g_log;
slog2_buffer_set_config_t cfg = { .num_buffers = 1, .buffer_set_name = "hs_core", .verbosity_level = SLOG2_INFO };
cfg.buffer_config[0].buffer_name = "main";
cfg.buffer_config[0].num_pages   = 4;
if (slog2_register(&cfg, &g_log, 0) == -1) { /* errno; ENOENT = slogger2 not running */ }
slog2f(g_log, 0, SLOG2_INFO, "started pid=%d", (int)getpid());
slog2c(g_log, 0, SLOG2_WARNING, "constant message");
```

Reading the log on the target ([slog2info][s2i]):

- `slog2info -b hs_core` shows only that buffer set (repeat `-b` for more).
- `-w` streams new entries after the old ones, and `-W` streams only new ones.
- `-S` prints severity names.
- `-c` clears the log.

hack-qnx captured its logs with `slog2info -b quietward` on 8.0 ([hack-qnx src/qnx/README.md][hq-qnxreadme], Community).

---

## 10. Dropping abilities, and kernel traces

### procmgr_ability

```c
#include <sys/procmgr.h>
int procmgr_ability(pid_t pid, unsigned ability, ...);   /* list ends with PROCMGR_AID_EOL; returns EOK or errno value */
```

Each entry is an ability identifier (`PROCMGR_AID_*`), ORed with operations (`PROCMGR_AOP_DENY`, `_ALLOW`, `_SUBRANGE`, `_LOCK`, `_INHERIT_YES` or `_INHERIT_NO`) and domains (`PROCMGR_ADN_ROOT`, `_NONROOT`).

- Don't OR identifiers together; give one entry per ability.
- ORing an operation into `PROCMGR_AID_EOL` applies it to every unlocked ability you didn't list.
- Changes are **not inherited across spawn or exec by default**, so every child must drop its own.
- Sources: [procmgr_ability][pa].

The root set starts with every ability and the non-root set with the non-privileged subset ([Abilities › Root and non-root][ab]). In 8.0, `procmgr_ability()` calls that name locked abilities don't fail by default; `procnto -b~l` restores the old behaviour ([Migration › Specifying locked abilities][migk]). Verify the result with `pidin -p <name> abilities` ([pidin][pidin]).

```c
/* after ChannelCreate/name_attach/resmgr_attach and priority set-up: keep spawning, drop the rest */
int rc = procmgr_ability(0,
        PROCMGR_ADN_ROOT | PROCMGR_AOP_ALLOW | PROCMGR_AID_SPAWN,
        PROCMGR_ADN_ROOT | PROCMGR_AOP_DENY  | PROCMGR_AOP_LOCK | PROCMGR_AID_EOL);
if (rc != EOK) { /* rc is the error */ }
```

The `EOL` deny also removes non-privileged abilities such as `SPAWN`, `FORK` and `PUBLIC_CHANNEL`. That is inferred from "all the unlocked abilities that you didn't specify", so list what you still need.

Abilities Headstart will touch ([Abilities Reference][abref]):

| Ability | Privileged? | Needed for |
|---|---|---|
| `PUBLIC_CHANNEL` | No | creating a public channel |
| `PATHSPACE` | Yes | `resmgr_attach()` |
| `PRIORITY` | Yes | priorities above 63 |
| `SCHEDULE` | Yes | other UIDs' scheduling |
| `CONNECTION` | Yes | pulses to other UIDs |
| `SPAWN` | No | spawning children |
| `WAIT` | Yes | waiting on other UIDs' children |
| `SIGNAL` | Yes | signalling other UIDs |
| `TRACE` | Yes | tracing |
| `SIGEV_THREAD` | No | `SIGEV_THREAD` events |

QNX recommends security policies over `procmgr_ability()` ([Migration › Security policies][migs]).

### tracelogger and traceprinter

- `tracelogger` must run as root and needs the instrumented kernel. 8.0 ships only `procnto-smp-instr` ([tracelogger › Note][tl]; [procnto][procnto]).
- Default output is `/dev/shmem/tracebuffer.kev`. Run only one instance at a time ([tracelogger › Description][tl]).
- Examples from the doc:
  - `tracelogger -f /dev/shmem/my_tracebuffer.kev -n 12 -w`: wide mode, 12 buffers.
  - `tracelogger -r -b 5`: ring mode.
  - `-s 3`: log for 3 seconds.
  - `tracelogger -d1 -c -E -w -F2`: the program controls tracing ([tracelogger › Options, Examples][tl]).
- In 8.0, events are captured per CPU, and capture needs only the `TRACE` ability ([Migration › Event tracing][migk]).
- To decode, run `traceprinter -f file.kev [-o out.txt]`, which runs on QNX, Linux and Windows. Or open the `.kev` in the IDE's System Profiler ([traceprinter][tp]).
- Community notes from a WSL2 walk-through: `ssh -p 2222 root@localhost 'tracelogger -w -s 3 -f /tmp/test.kev'` worked. `/tmp` sits on the small `/data` partition (about 50 MB free), and a full disk truncated the trace silently ([dev.to WSL2 article][devto], Community).

---

## 11. Toolchain

- **Targets:** `-Vgcc_ntox86_64` (the default) and `-Vgcc_ntoaarch64le`, plus `_cxx` and `_gpp` variants. Run `qcc -V` to list them, or use `-V12.0,gcc_ntoaarch64le` for an explicit version ([qcc › -V][qcc]).
  - A community host shows `12.2.0,gcc_ntox86_64 (default)` and `12.2.0,gcc_ntoaarch64le` ([qnx-macos-qemu versions.txt][eva-ver], Community).
  - The SDP supports GCC 12.x ([Migration › Toolchain][migt]).
  - QNX's docker-mac build calls the `ntoaarch64-gcc` driver directly ([docker-mac build.sh][dm-build]).
- **Standard and feature macros:**
  - `-std=c11` restricts libc to ISO C, so add `-D_QNX_SOURCE` to see POSIX and QNX declarations.
  - `gnu11` and `gnu17` (the default) define `_QNX_SOURCE` automatically.
  - Sources: [qcc › -std][qcc]; [Conforming to standards][conf].
  - The flag set `-std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2` compiled cleanly for 8.0 in two community projects ([codelab build-image.sh][cl-build]; [hack-qnx Makefile][hq-make], Community).
- **Libraries:**
  - libc is automatic, and it includes message passing, the resource manager and dispatch layers, `name_*`, `posix_spawn`, shm and timers ([e.g., resmgr_attach › Library][ra]; [name_attach › Library][na]).
  - Add `-lslog2` for slog2 ([slog2_register › Library][s2r]) and `-lm` for libm.
  - The tools search per-CPU library directories such as `x86_64/lib` and ignore `/lib` and `/usr/lib`. For your own libraries elsewhere, pass `-L` ([qcc › -L][qcc]).
- **Output layout:** `-o name` (default `a.out`) ([qcc › Examples][qcc]). QNX's recursive-make convention is `project/OS/CPU/VARIANT`, generated with `addvariant` ([Structure of a multiplatform source tree][mkstruct]). For Headstart, a flat `build/x86_64/` and `build/aarch64le/` split is simpler and fine.
- **Environment:** `source ~/qnx800/qnxsdp-env.sh` sets `QNX_HOST` and `QNX_TARGET` before calling `qcc` ([docker-mac welcome.sh][dm-welcome]).
- Binaries from earlier QNX versions don't run on 8.0; rebuild everything ([Migration › C apps][migc]).

```sh
source ~/qnx800/qnxsdp-env.sh
CFLAGS="-std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2"
qcc -Vgcc_ntox86_64    $CFLAGS -o build/x86_64/hs_core    src/hs_core.c -lslog2
qcc -Vgcc_ntoaarch64le $CFLAGS -o build/aarch64le/hs_core src/hs_core.c -lslog2
```

---

## 12. Images and booting on a Mac

### mkqnximage (8.0 reference)

The documented options are `--type=vmware|vbox|qemu|qvm` (mandatory), `--arch=x86_64|aarch64le`, `--assumed-ip`, `--build`, `--clean`, `--config`, `--defaults`, `--extra-dirs`, `--getip`, `--graphics`, `--help[=option|brief]`, `--hostname`, `--options`, `--policy`, `--qvm`, `--repos`, `--run[=-h]`, `--ssh-ident=path`, `--stop` and `--wipe` ([mkqnximage › Syntax, Options][mkq]).

- QEMU guests are supported on an Ubuntu host for x86-64 and AArch64 ([mkqnximage › Description][mkq]).
- More options exist behind `--help=brief`. Community scripts use `--noprompt`, `--data-size=<MB>` and `--sys-size`; **UNVERIFIED**, so check `--help=brief` ([codelab build-image.sh][cl-build]; [qnx-macos-qemu build-image.sh][eva-build], Community).

What it produces ([mkqnximage › Image directory, Customizing an image][mkq]):

- `local/` holds `options` and `snippets/`.
- `output/` holds the image and the generated build files in `output/build/`, which are regenerated on every build.
- On QEMU the boot files are `output/ifs.bin` and `output/disk-qemu.vmdk` ([codelab README › 5][cl-readme], Community).
- Filesystems: a system partition at `/system` (sometimes read-only) and a read-write data partition at `/data`.
- Users are `root`, `qnxuser` and `user1` to `user6`, each with password equal to the user name. `sshd` permits root logins, and the image is deliberately insecure.
- `--build` rebuilds `/data` as well ([dev.to WSL2 article][devto], Community).

**Adding your files.** Edit `local/snippets/<prefix>.custom` and rebuild ([mkqnximage › Customizing an image][mkq]).

| Prefix | Puts content into | Format |
|---|---|---|
| `ifs_files` | the IFS | mkifs buildfile |
| `system_files` | `/system` | mkqnx6fsimg buildfile |
| `data_files` | `/data` | mkqnx6fsimg buildfile |
| `ifs_env` | env vars and `procmgr_symlink` at the start of the IFS startup | mkifs script |
| `post_start` | end of startup | ksh commands |
| `profile` | login profile | ksh |
| `passwd_file`, `group_file` | passwd and group files | — |
| `options` | bash variables; `PROC_OPTIONS` adds `procnto` options | bash |

From 8.0.2 on, executables go in `bin`, not `xbin` ([Migration › mkqnximage][migm]).

```text
# local/snippets/system_files.custom   -> /system/bin/hs_supervisor
[perms=555] bin/hs_supervisor=/work/build/x86_64/hs_supervisor
# local/snippets/post_start.custom
/system/bin/hs_supervisor &
waitfor /dev/headstart/status 10
```

The pattern is taken from [codelab build-image.sh][cl-build] (Community), which follows the snippet formats in [mkqnximage › Customizing an image][mkq].

**Enabling SSH.**

- `--ssh-ident=<pubkey path>` bakes your key in for root ([mkqnximage › --ssh-ident][mkq]). The key must exist at build time, and its path must be valid *inside* the container ([qnx-macos-qemu PITFALLS §8][eva-pit], Community).
- For OpenSSH 9.9p2 and later, QNX says to add `procmgr_symlink /system/bin/sshd-session /usr/libexec/sshd-session` to `ifs_env.custom` and `bin/sshd-session=usr/libexec/sshd-session` to `system_files.custom` ([8.0.2 Networking › OpenSSH Update][rn802]).
- Community reports say newer images also need `sshd-auth` added the same way ([qnx-macos-qemu PITFALLS §6][eva-pit]; [dev.to][devto], Community).
- One report also says the stock `sshd` crashes because of `UsePAM yes`, and runs its own `sshd` with PAM off ([dev.to › Step 6][devto], Community).

**Guest IP.** The reference page documents no option for a static IP. `--getip` resolves the address, by multicast DNS for physical targets, and `--assumed-ip` overrides it ([mkqnximage › --getip, --assumed-ip][mkq]).

- `mkqnximage --run` on Ubuntu uses a `virbr0` bridge, configured through `/etc/qemu/bridge.conf` with `allow virbr0` ([QNX Everywhere QEMU][qe]).
- Under QEMU user networking the guest came up as `vtnet0 10.0.2.15` by DHCP ([dev.to › Step 5][devto], Community). Reach it with `hostfwd`, for example `localhost:2222` to guest port 22.

### Docker on a Mac: QNX's docker-mac and the QNX blog

- **Why a container:** "Host tools … are not available for macOS with QNX SDP 8.0", so the blog uses an Ubuntu container ([QNX blog][blog]). macOS host support is discontinued ([Discontinuation › Toolchain][dnt]).
- **Setup:** install the SDP on the Mac with QNX Software Center for macOS into `~/qnx800`, then add "QNX SDP Host Tools (Linux 64-bit)" ([docker-mac README][dm-readme]; [QNX blog][blog]).
- **Container scripts:** `docker-build-qnx-image.sh` builds the `qnx800` image with `--platform linux/amd64`. The `Dockerfile` is `FROM ubuntu:20.04` and creates a user that matches your Mac uid and gid.
- **Container:** `docker-create-container.sh` creates the `qnx-build` container with `--net=host --privileged -v $HOME:/home/$USER/`, and `welcome.sh` sources `$HOME/qnx800/qnxsdp-env.sh` ([docker-mac scripts][dm-create]; [Dockerfile][dm-dockerfile]; [welcome.sh][dm-welcome]).
- **File sharing:** your Mac home appears at `/home/$USER` in the container. Paths under `/Users/...` don't exist there ([docker-mac create script][dm-create]; [qnx-macos-qemu PITFALLS §7][eva-pit], Community).
- **Building:** the Makefile runs `docker exec -it qnx-build ~/qnxprojects/my-project/build.sh`, which calls `ntoaarch64-gcc`. Deployment is by `scp` or `ssh` as `qnxuser` ([docker-mac Makefile][dm-make]; [build.sh][dm-build]).
- **Where mkqnximage runs:** neither docker-mac nor the blog covers it. `mkqnximage` is a Linux host tool, so it runs in the container. QEMU then runs natively on macOS from Homebrew ([mkqnximage › Runs on][mkq]; [codelab README][cl-readme]; [qnx-macos-qemu build-image.sh][eva-build], Community).
- The blog mentions a Docker-on-macOS malware false-positive issue and warns that emulating amd64 on ARM is slower ([QNX blog › Closing Thoughts][blog]).
- **The codelab's variant:** it installs the SDP headless inside an `ubuntu:24.04` container with `qnxsoftwarecenter_clt -cleanInstall -installBaseline com.qnx.qnx800`, into a named volume `qnx-home:/root`. It builds with `docker run --rm -v qnx-home:/root -v "$PWD":/work -v "$PWD/vm":/vm qnx-host ...`, and recommends not passing `--platform` to `docker run` on Docker Desktop 4.97 ([codelab install-sdp.sh][cl-install]; [README › 2, 5][cl-readme], Community).
- **For aarch64le images:** install the packages `com.qnx.qnx800.target.qemuvirt` (`startup-qemu-virt`) and `com.qnx.qnx800.target.driver.virtio.devb` (`devb-virtio`). Homebrew's QEMU 11 has no `virt-4.2` machine, so use `-machine virt` ([qnx-macos-qemu PITFALLS §2–4][eva-pit]; [elixir-qnx README][elixir], Community).

### QEMU flags that are known to work

The x86_64 command from the codelab's `scripts/boot.sh` runs headless, with no network and the serial console sent to a file ([codelab boot.sh][cl-boot], Community):

```sh
qemu-system-x86_64 -smp 2 -cpu max -m 1G -no-reboot -display none -monitor none \
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 -kernel output/ifs.bin -serial file:"$LOG" \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 </dev/null &
```

To add SSH with x86_64 user networking, the WSL2 article reproduces what `mkqnximage --run` does without KVM ([dev.to › Step 5][devto], Community):

```sh
  -netdev user,id=net0,hostfwd=tcp::2222-:22 -device virtio-net-pci,netdev=net0,mac=52:54:00:ff:98:86
```

On the Mac, bind the forward to `127.0.0.1`, so guest SSH and qconn (which has no authentication) are not exposed to the LAN ([qnx-macos-qemu run.sh][eva-run], Community).

The aarch64le command boots under TCG on Apple silicon ([qnx-macos-qemu run.sh][eva-run], Community):

```sh
qemu-system-aarch64 -machine virt -cpu cortex-a57 -smp 2 -accel tcg -m 1G \
  -drive file=output/disk-qemu.vmdk,if=none,id=drv0 -device virtio-blk-device,drive=drv0 \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-device,netdev=net0 \
  -nographic -serial file:output/serial.log -monitor none -kernel output/ifs.bin \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-device,rng=rng0
```

**HVF on Apple silicon:**

- An x86_64 guest can't use HVF on an ARM host.
- The aarch64le guest **does not boot** with `-accel hvf -cpu host` in two community reports. Startup asserts `gic_v3.c:966 -- ASSERT((use_memory_mapped_callouts == 0) || (gicc_paddr_base != (~(paddr_t)0))) failed!` and SSH never comes up. The fix in both is TCG ([qnx-macos-qemu PITFALLS §9][eva-pit]; [elixir-qnx README › aarch64][elixir], Community).
- No QNX source addresses this. Treat HVF as unavailable.

### How hack-qnx ran QNX 8.0 in a GitHub Codespace

- **Devcontainer:** `mcr.microsoft.com/devcontainers/base:ubuntu-24.04` with 2 CPUs and the sshd feature. `postCreateCommand` installs `qemu-system-x86 build-essential python3 openssh-client tmux curl unzip` ([hack-qnx devcontainer.json][hq-dev], Community).
- **Build:** `source ~/qnx800/qnxsdp-env.sh && make qnx-check && make qnx`, then the image with `mkqnximage --type=qemu --arch=x86_64`, booted with `qemu-system-x86_64 -accel tcg -cpu IvyBridge -smp 2 -m 2048` ([hack-qnx README › QNX 8.0 Target, Toolchain & Build/Run][hq-readme], Community).
- **Deploy and result:** artifacts went over `scp -P 2222 ... qnxuser@localhost:/data/quietward/bin/`. The guest reported `QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64`.
- **Not published:** the exact `-netdev` flags (port 2222 implies user-net `hostfwd`) and how the SDP got into the Codespace (**UNVERIFIED**).
- **Timing:** TCG timer jitter measured `p50=0.789 ms`, `p99=2.613 ms`; the repo treats QEMU time as logical, not real-time ([hack-qnx src/qnx/README.md][hq-qnxreadme], Community).

---

## Open uncertainties

1. **Does `name_open()` send `_IO_CONNECT` in 8.0?** The 8.0 `name_attach` example implies no, and the 8.0 `MsgDeliverEvent` example still handles it ([name_attach][na]; [MsgDeliverEvent][mde]; [7.0 name_open][no70]). Reply `EOK` to it defensively.
2. **Unprivileged priority ceiling, 63 or 62?** `procnto -P` (default 64, so unprivileged 1 to 63) and `on` (1 to 63) disagree with System Architecture ("63 (the default)", so unprivileged 1 to 62) ([procnto][procnto]; [on][on]; [Scheduling priority][spr]). Stay at 62 or below for non-root code, or run as root, which has `PROCMGR_AID_PRIORITY`.
3. **Server boost targets "one server thread" or "all threads" that received on the channel?** The two QNX pages disagree ([Server boost][sb]; [ChannelCreate][cc]). Don't rely on it; keep a thread RECEIVE-blocked.
4. **Sporadic details are unconfirmed.** Neither `SS_REPL_MAX`'s value nor budget accounting precision on the tickless 8.0 kernel is documented. No cited source *ran* a `SCHED_SPORADIC` thread on 8.0, or set one through `posix_spawn` or the `on -p ...s:...` string.
5. **dcmd numbering is ambiguous.** QNX's samples use `_DCMD_MISC` while Getting Started says `0x0000`–`0x0FFF` are reserved for QNX. `_DCMD_MISC`'s value wasn't checked. After installing the SDP, `grep` `<devctl.h>` and `<sys/dcmd_*.h>` before picking a class.
6. **Which `union sigval` member carries the rcvid in `_PULSE_CODE_UNBLOCK`?** It is undocumented, and `rcvid_t` is 64-bit. Read `sival_long`, which overlays `sival_ptr` on LP64. hack-qnx used `(rcvid_t)(intptr_t)value.sival_ptr` ([hack-qnx qw_alarm_mgr.c][hq-alarm], Community).
7. **mkqnximage's full option list is not on the reference page.** That includes static IP, disk and RAM sizes and `--noprompt`; use `mkqnximage --help=brief`. Whether the default image enables a security policy (`--policy`) that restricts abilities is unknown.
8. **SSH readiness in the stock image depends on package versions.** It needs `sshd-session` per QNX, and `sshd-auth` and a PAM workaround per community reports. Plan on using the serial console (`-serial file:` plus `post_start` echo lines) as the primary channel, as the codelab does.
9. **`ls /dev/headstart` listing both attached files** (procnto synthesizing the directory) is expected, but no 8.0 doc text confirms it.
10. **The Getting Started combine-message check is unclear.** It says "check whether `ctp->rcvid` is zero" to refuse combine messages ([Device control I/O handler][gsdev]), and its interaction with deferred replies is undocumented. Don't defer replies for combine messages.
11. **Is `min()` defined under `-std=c11 -D_QNX_SOURCE`?** The QNX read sample uses it ([Sample _IO_READ][rwsample]). Define your own macro.
12. **`posix_spawn` with `SCHED_SPORADIC` parameters** is not explicitly documented. The spawn code applies `sched_setscheduler()` semantics, which list `SCHED_SPORADIC` ([posix_spawn › Errors][pspawn]; [sched_setscheduler][ssch]).
13. **HVF for x86_64 guests on Intel Macs** is untested, and no source covers it.
14. **Robust mutexes (`pthread_mutexattr_setrobust`, `EOWNERDEAD`) in 8.0** are implied by the discontinuation notice only ([Discontinuation › Kernel][dnk]).

---

## Sources

QNX SDP 8.0 C Library Reference (`https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/…`):

[cc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html
[ca]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/connectattach.html
[na]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_attach.html
[no]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_open.html
[nc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_close.html
[nd]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_detach.html
[ms]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html
[mr]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreceive.html
[mrep]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreply.html
[merr]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgerror.html
[msp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsendpulse.html
[mrp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreceivepulse.html
[mi]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msginfo.html
[mre]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgregisterevent.html
[mde]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgdeliverevent.html
[pulse]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/_pulse.html
[pa]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/procmgr_ability.html
[pen]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/procmgr_event_notify.html
[pena]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/procmgr_event_notify_add.html
[psp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pthread_setschedparam.html
[paspol]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pthread_attr_setschedpolicy.html
[pasp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pthread_attr_setschedparam.html
[sp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/sched_param.html
[ss]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/schedset.html
[ssch]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/sched_setscheduler.html
[pspawn]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/posix_spawn.html
[psasp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/posix_spawnattr_setschedparam.html
[psaspol]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/posix_spawnattr_setschedpolicy.html
[psaf]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/posix_spawnattr_setflags.html
[psax]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/posix_spawnattr_setxflags.html
[tc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timer_create.html
[ts]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timer_settime.html
[tt]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html
[sev]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/sigevent.html
[ccy]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/clockcycles.html
[spe]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/syspage_entry.html
[cgns]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/clock_gettime_ns.html
[shmo]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/shm_open.html
[shmu]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/shm_unlink.html
[ftr]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/f/ftruncate.html
[mmap]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/mmap.html
[wp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/w/waitpid.html
[wid]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/w/waitid.html
[ra]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/r/resmgr_attach.html
[rio]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/r/resmgr_io_funcs_t.html
[iffi]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_func_init.html
[iai]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_attr_init.html
[ocb]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_ocb_t.html
[dc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/d/dispatch_create.html
[dcc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/d/dispatch_create_channel.html
[irv]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_read_verify.html
[iud]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_unblock_default.html
[icdd]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_close_dup_default.html
[idd]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/iofunc_devctl_default.html
[devctl]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/d/devctl.html
[pat]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pulse_attach.html
[mcon]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/message_connect.html
[s2r]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2_register.html
[s2f]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2f.html
[s2c]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2c.html

- C Library Reference pages:
  - Message passing: [ChannelCreate][cc] · [ConnectAttach][ca] · [name_attach][na] · [name_open][no] · [name_close][nc] · [name_detach][nd] · [MsgSend][ms] · [MsgReceive][mr] · [MsgReply][mrep] · [MsgError][merr] · [MsgSendPulse][msp] · [MsgReceivePulse][mrp] · [MsgInfo][mi] · [MsgRegisterEvent][mre] · [MsgDeliverEvent][mde] · [_pulse][pulse]
  - Abilities and process events: [procmgr_ability][pa] · [procmgr_event_notify][pen] · [procmgr_event_notify_add][pena]
  - Scheduling and spawning: [pthread_setschedparam][psp] · [pthread_attr_setschedpolicy][paspol] · [pthread_attr_setschedparam][pasp] · [sched_param][sp] · [SchedSet][ss] · [sched_setscheduler][ssch] · [posix_spawn][pspawn] · [posix_spawnattr_setschedparam][psasp] · [posix_spawnattr_setschedpolicy][psaspol] · [posix_spawnattr_setflags][psaf] · [posix_spawnattr_setxflags][psax]
  - Timers and clocks: [timer_create][tc] · [timer_settime][ts] · [TimerTimeout][tt] · [sigevent][sev] · [ClockCycles][ccy] · [SYSPAGE_ENTRY][spe] · [clock_gettime_ns][cgns]
  - Memory and waiting: [shm_open][shmo] · [shm_unlink][shmu] · [ftruncate][ftr] · [mmap][mmap] · [waitpid][wp] · [waitid][wid]
  - Resource managers: [resmgr_attach][ra] · [resmgr_io_funcs_t][rio] · [iofunc_func_init][iffi] · [iofunc_attr_init][iai] · [iofunc_ocb_t][ocb] · [dispatch_create][dc] · [dispatch_create_channel][dcc] · [iofunc_read_verify][irv] · [iofunc_unblock_default][iud] · [iofunc_close_dup_default][icdd] · [iofunc_devctl_default][idd] · [devctl][devctl] · [pulse_attach][pat] · [message_connect][mcon]
  - Logging: [slog2_register][s2r] · [slog2f][s2f] · [slog2c][s2c]

[procnto]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/p/procnto.html
[qcc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/q/qcc.html
[mkq]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkqnximage.html
[s2i]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slog2info.html
[slogger2]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slogger2.html
[tl]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/t/tracelogger.html
[tp]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/t/traceprinter.html
[on]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/o/on.html
[pidin]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/p/pidin.html

- Utilities Reference: [procnto][procnto] · [qcc][qcc] · [mkqnximage][mkq] · [slog2info][s2i] · [slogger2][slogger2] · [tracelogger][tl] · [traceprinter][tp] · [on][on] · [pidin][pidin]

[pim]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Priority_inheritance_messages.html
[sb]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Server_boost.html
[spr]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_Scheduling_priority.html
[spor]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_Sporadic_scheduling.html
[pgs]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.prog/topic/overview_SCHEDS.html
[conf]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.prog/topic/devel_ConformingToStandards.html
[mkstruct]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.prog/topic/make_convent_STRUCTURE.html
[abref]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.security.system/topic/manual/abilities_reference.html
[ab]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.security.system/topic/manual/abilities.html
[rwread]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/read_write_HANDLING_READ_MSG.html
[rwsample]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/read_write_Sample_IO_READ.html
[rwret]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/read_write_RETURNandREPLY.html
[rwunb]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/read_write_unblocking.html
[sigunb]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/signals_HANDLING_UNBLOCKING.html
[xtype]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/read_write_XTYPE.html
[mdev]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/messages_HANDLING_devctl.html
[mdevs]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/messages_Sample_IO_DEVCTL.html
[xocb]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/extend_ExtendingOCBstructures.html
[mt]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.resmgr/topic/multithread_MultiThreadResMgrEx.html
[gsdev]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.getting_started/topic/s1_resmgr_io_devctl.html
[gsdevs]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.getting_started/topic/s1_resmgr_devctl_simple.html
[gsread]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.getting_started/topic/s1_resmgr_io_read.html
[migk]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/kernel.html
[migc]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/c_apps.html
[migt]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/toolchain.html
[migm]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/mkqnximage.html
[migs]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/security.html
[ide-tn]: https://www.qnx.com/developers/docs/8.0/com.qnx.doc.ide.userguide/topic/target_navigator.html

- Guides:
  - System Architecture: [Priority inheritance and messages][pim] · [Server boost][sb] · [Scheduling priority][spr] · [Sporadic scheduling][spor]
  - Programmer's Guide: [Scheduling policies][pgs] · [Conforming to standards][conf] · [Multiplatform source tree][mkstruct]
  - Security Guide: [Abilities Reference][abref] · [Abilities][ab]
  - Writing a Resource Manager: [Handling _IO_READ][rwread] · [Sample _IO_READ][rwsample] · [Returning and replying][rwret] · [Unblocking on close][rwunb] · [Unblocking on signals/timeouts][sigunb] · [xtype][xtype] · [Handling devctl()][mdev] · [Sample _IO_DEVCTL][mdevs] · [Extending the OCB][xocb] · [Multithreaded example][mt]
  - Getting Started: [Device control I/O handler][gsdev] · [devctl example][gsdevs] · [Read I/O handler][gsread]
  - Migrating to QNX OS 8.0: [Kernel and process manager][migk] · [C and C++ apps][migc] · [Toolchain][migt] · [mkqnximage][migm] · [Security][migs]
  - IDE User's Guide: [Target Navigator › Configuring APS][ide-tn]

[dng]: https://www.qnx.com/developers/docs/relnotes8.0/com.qnx.doc.discontinuation_notice/topic/general.html
[dnk]: https://www.qnx.com/developers/docs/relnotes8.0/com.qnx.doc.discontinuation_notice/topic/kernel.html
[dna]: https://www.qnx.com/developers/docs/relnotes8.0/com.qnx.doc.discontinuation_notice/topic/API.html
[dnt]: https://www.qnx.com/developers/docs/relnotes8.0/com.qnx.doc.discontinuation_notice/topic/toolchain.html
[rn802]: https://www.qnx.com/developers/docs/relnotes8.0/com.qnx.doc.release_notes/topic/8.0.2_prod_release_notes/8.0.2_networking.html
[qe]: https://www.qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.target_images/topic/qsti_qemu/getting_started.html
[no70]: https://www.qnx.com/developers/docs/7.0.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_open.html

- Release notes and other QNX docs:
  - 8.0 Discontinuation and Deprecation Notice (edition of 2026-11-12): [General/system][dng] · [Kernel][dnk] · [APIs][dna] · [Toolchain][dnt]
  - [QNX SDP 8.0.2 Networking release notes][rn802]
  - [QNX Everywhere QEMU target image › Getting started][qe]
  - [QNX 7.0 name_open()][no70] (used only for the `_IO_CONNECT` and gns note)

[dm-readme]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/README.md
[dm-dockerfile]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/docker-mac/Dockerfile
[dm-create]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/docker-mac/docker-create-container.sh
[dm-welcome]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/docker-mac/welcome.sh
[dm-make]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/my-project/Makefile
[dm-build]: https://gitlab.com/qnx/projects/docker-mac/-/blob/main/my-project/build.sh
[blog]: https://qnx.software/en/blog/2026/how-to-use-macos-to-develop-for-qnx

- QNX GitLab and blog:
  - [qnx/projects/docker-mac][dm-readme] at commit `e2b8d0a4871f` (2025-04-29): [Dockerfile][dm-dockerfile] · [docker-create-container.sh][dm-create] · [welcome.sh][dm-welcome] · [Makefile][dm-make] · [build.sh][dm-build]
  - [QNX blog: How to use macOS to develop for QNX][blog]. The old devblog.qnx.com URL redirects here.

[cl-readme]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/README.md
[cl-boot]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/scripts/boot.sh
[cl-build]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/scripts/build-image.sh
[cl-install]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/host/install-sdp.sh
[cl-hello]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/src/hello.c
[cl-ticks]: https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab/blob/main/src/ticks.c
[hq-dev]: https://github.com/DrAhmed7887/hack-qnx/blob/main/.devcontainer/devcontainer.json
[hq-readme]: https://github.com/DrAhmed7887/hack-qnx/blob/main/README.md
[hq-qnxreadme]: https://github.com/DrAhmed7887/hack-qnx/blob/main/src/qnx/README.md
[hq-make]: https://github.com/DrAhmed7887/hack-qnx/blob/main/Makefile
[hq-sup]: https://github.com/DrAhmed7887/hack-qnx/blob/main/src/qnx/qw_supervisor.c
[hq-resmgr]: https://github.com/DrAhmed7887/hack-qnx/blob/main/src/qnx/qw_resmgr.c
[hq-ipc]: https://github.com/DrAhmed7887/hack-qnx/blob/main/src/qnx/qw_ipc.h
[hq-alarm]: https://github.com/DrAhmed7887/hack-qnx/blob/main/src/qnx/qw_alarm_mgr.c
[eva-pit]: https://github.com/evaaliya/qnx-macos-qemu/blob/main/docs/PITFALLS.md
[eva-run]: https://github.com/evaaliya/qnx-macos-qemu/blob/main/qemu-aarch64le/run.sh
[eva-build]: https://github.com/evaaliya/qnx-macos-qemu/blob/main/scripts/build-image.sh
[eva-ver]: https://github.com/evaaliya/qnx-macos-qemu/blob/main/docs/evidence/versions.txt
[elixir]: https://github.com/gavin-rose/elixir-qnx/blob/main/README.md
[devto]: https://dev.to/adedayoke/run-qnx-80-on-windows-with-wsl2-and-capture-your-first-kernel-trace-5ekg

- Community sources (not QNX):
  - DesignMaster-Solutions/qnx8-resmgr-codelab at `d13f0fbda9b6`: [README][cl-readme] · [scripts/boot.sh][cl-boot] · [scripts/build-image.sh][cl-build] · [host/install-sdp.sh][cl-install] · [src/hello.c][cl-hello] · [src/ticks.c][cl-ticks]
  - DrAhmed7887/hack-qnx at `b6e5dac3bb8d`: [devcontainer.json][hq-dev] · [README][hq-readme] · [src/qnx/README.md][hq-qnxreadme] · [Makefile][hq-make] · [qw_supervisor.c][hq-sup] · [qw_resmgr.c][hq-resmgr] · [qw_ipc.h][hq-ipc] · [qw_alarm_mgr.c][hq-alarm]
  - evaaliya/qnx-macos-qemu at `7d77d30879be`: [PITFALLS.md][eva-pit] · [run.sh][eva-run] · [build-image.sh][eva-build] · [versions.txt][eva-ver]
  - [gavin-rose/elixir-qnx README][elixir]
  - [dev.to: Run QNX 8.0 on Windows with WSL2][devto]
