# Headstart

[![CI](https://github.com/ankitlade12/headstart/actions/workflows/ci.yml/badge.svg)](https://github.com/ankitlade12/headstart/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue)](LICENSE)
[![QNX SDP 8.0](https://img.shields.io/badge/QNX_SDP-8.0-1a73e8)](https://www.qnx.com/developers/docs/8.0/)
[![Release v0.1.0](https://img.shields.io/badge/Release-v0.1.0-2ea44f)](https://github.com/ankitlade12/headstart/releases/tag/v0.1.0)
[![Recordings: CC BY-SA 4.0](https://img.shields.io/badge/Recordings-CC_BY--SA_4.0-lightgrey)](data/LICENSE)

An earthquake early warning controller for one building, on QNX 8.0. It catches an earthquake's first, weaker wave on the building's own sensor, forecasts how hard the shaking will get, and spends the seconds before strong shaking arrives: it sounds the alarm, recalls the elevator, unlocks the exits and closes the gas valve, each at its own probability threshold.

**Codelab:** [Build a supervised message passing pipeline on QNX 8.0](docs/codelab/README.md) · **Evidence:** [an event log for every recording, from QNX](docs/evidence) · **Spec:** [docs/spec.md](docs/spec.md)

> **Research demo.** Headstart is not a certified warning system and must not be relied on to protect people.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/architecture-dark.png">
  <img src="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/architecture-light.png" alt="Architecture diagram. Inside the QNX 8.0 guest, in QEMU x86_64 with one CPU, the console's run_demo asks the supervisor (priority 60) for a replay with hsctl, and the supervisor spawns and restarts sensord (40), detectd (45), actiond (50) and statusd (10, the status file). sensord sends each sample to detectd, and detectd its forecast to actiond, as messages. actiond writes each latch to the latch store in shared memory, which statusd reads. sensord, detectd, actiond and the supervisor write event lines to the serial port /dev/ser2, which QEMU writes to events.log, a file on the Mac; bridge.py tails it and serves the lines to the dashboard, a page in a browser, over SSE. In a build container, Ubuntu 24.04 in Docker, qcc compiles the programs for x86_64 and aarch64le, and mkqnximage makes the boot image that starts the supervisor." width="100%">
</picture>

<table>
<tr>
<td width="50%" valign="top">
<img src="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/earthquake.png" alt="The dashboard during the replay of the M7.4 Oaxaca earthquake of 2020 on QNX. The waveform shows the trigger at 66.85 s and strong shaking at 73.85 s; the forecast panel shows each feature window's median and 80% range against the strong level; the seconds-gained dial has stopped at 6.5 s; the actions panel shows the alarm and the elevator fired by the forecast at probability 0.561 and the exits at 0.765, and the gas valve by the override." width="100%">
<p><b>An earthquake.</b> The M7.4 Oaxaca earthquake of 2020, replayed on QNX: the forecast fires the alarm and the elevator 6.5 s before strong shaking, and the exits 5 s before.</p>
</td>
<td width="50%" valign="top">
<img src="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/recovery.png" alt="The dashboard after actiond was killed during the replay of the M7.2 Pinotepa earthquake of 2018. The health strip counts one restart for actiond; the alarm stays fired once, by the forecast, and the elevator and the exits fired by the override when strong shaking came." width="100%">
<p><b>A crash.</b> actiond is killed mid-event, and the supervisor has it back within milliseconds. Its latches live in shared memory, so no action is lost or fired twice. (The image's forecast was trained on this earthquake too; held out, it leaves this recording to the override: see <a href="#the-forecast">The forecast</a>.)</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/truck.png" alt="The dashboard 75 s into the replay of a synthetic passing truck, labelled synthetic. The trigger was confirmed, but every forecast window's median stays between 0.005 and 0.008 g, far below the strong level, and all four actions are still armed." width="100%">
<p><b>A truck.</b> A synthetic passing truck confirms a trigger, a known limit, but its forecast stays far below strong shaking, so nothing fires.</p>
</td>
<td width="50%" valign="top">
<img src="https://github.com/ankitlade12/headstart/releases/download/v0.1.0/console.png" alt="The QNX console, black on white. pidin lists the supervisor at priority 60, actiond at 50, detectd at 45, sensord at 40 and statusd at 10, each with f for FIFO, and cat /dev/headstart/status lists each action's latch: the alarm fired by the forecast, the elevator and the exits by the override, the gas valve not fired." width="100%">
<p><b>The QNX console.</b> Each process at its fixed priority, and the latches as the status file shows them.</p>
</td>
</tr>
</table>

Headstart runs as five processes on QNX 8.0, each at a fixed priority. Three of them, the trusted path, turn the sensor's samples into actions and never wait on anything less urgent: not the dashboard, not the status file. Every trigger, forecast, action and restart is written to an event log, which the dashboard plays and the checks read. The recordings are real: earthquakes and quiet hours from OpenEEW's sensors in Mexico, replayed at their own pace through a simulated sensor.

Headstart is an entry in the QNX Global Hackathon 2026. Its domain terms are in [GLOSSARY.md](GLOSSARY.md), and its design decisions in [docs/adr](docs/adr).

## Try it

1. **Watch a replay, without QNX.** On a Mac or Linux with a C compiler and Python 3, run `make tools`, then `python3 -I dashboard/bridge.py scan data/replay/2020-06-23-oaxaca-m7.4/001.hsr`, and open http://127.0.0.1:8000/. The dashboard plays the lines Headstart's own C code writes for that recording.
2. **Run it on QNX 8.0.** Set up once (below), then `scripts/build.sh` and `scripts/boot.sh`. At the guest's shell, `run_demo 2020-06-23-oaxaca-m7.4/001` replays the recording through the trusted path in real time; `run_demo` alone lists the 62 in the image. In a second terminal, `python3 -I dashboard/bridge.py live build/qemu/events.log` shows it on the dashboard.
3. **Kill a process mid-event.** Run `run_demo 2018-02-16-pinotepa-m7.2/006 &`, wait until the alarm fires (replay time 71.7 s), then `slay -f -s KILL actiond`. The supervisor restarts it, and the dashboard's health strip counts the restart. `cat /dev/headstart/status` shows the latches, and `hsctl reset` clears them.
4. **What to look at:** the seconds-gained dial; each action's cause, the forecast's probability against the action's threshold or the measured shaking against its trip level; the forecast's 80% range in each feature window; and the health strip's restarts.

## How it works

- **The trigger.** detectd band-passes the vertical axis from 0.5 to 10 Hz and triggers when the mean amplitude over the last 0.5 s reaches 4 times the mean over the last 10 s. The trigger stands only if the shaking keeps going for half a second, its confirmation: a door slam or footsteps die away, and the trigger is withdrawn.
- **The forecast.** When each feature window closes, 0.5, 1, 2 and 3 s after the trigger, detectd forecasts the peak shaking at the site from five features of the P wave: peak acceleration, velocity and displacement, the period τc, and cumulative absolute velocity. The forecast is a median with a spread, and from them comes the strong-shaking probability: the chance that the peak reaches the strong level, 0.085 g, the lower edge of intensity VI.
- **The action policy.** Each action fires at its own probability threshold, set by the cost of a false alarm: the alarm at 0.30, the elevator at 0.50, the exits at 0.70 and the gas valve at 0.90. Measured shaking at an action's trip level, 0.085 g or 0.15 g for the gas valve, fires it whatever the forecast says: the measured-shaking override.
- **Latches in shared memory.** actiond writes each latch to a store in shared memory before it acts, so a restarted actiond neither loses an action nor fires one twice. statusd reads the store, without a lock, for `/dev/headstart/status`.
- **Restart on death.** The supervisor starts each process at its priority and learns of each death from the kernel, through a reaper thread in `waitid`, with no heartbeats. A restarted server says it is ready with a pulse.
- **The event log on a serial port.** Each event is one line on `/dev/ser2`, with its replay time and the monotonic clock. QEMU writes the port to a file on the Mac, which the dashboard follows, so nothing on the trusted path waits for the dashboard.
- **A reset by command.** The latches hold until `hsctl reset` clears them and re-arms the trigger; `run_demo` sends a reset before each replay.

```mermaid
flowchart TD
  sample["A sample from the sensor, 31.25 a second<br/>(sensord, priority 40)"] --> trigger{"Trigger: is the last 0.5 s<br/>4 times the last 10 s?"}
  trigger -->|yes| confirm{"Confirmation: does the shaking<br/>keep going for 0.5 s?"}
  confirm -->|no| withdrawn["Withdrawn trigger:<br/>a door slam, footsteps"]
  confirm -->|yes| forecast["Forecast of peak shaking at 0.5, 1, 2 and 3 s:<br/>a median and a spread (detectd, 45)"]
  forecast --> probability{"Strong-shaking probability at or above<br/>the action's threshold?<br/>alarm 0.30 · elevator 0.50 · exits 0.70 · gas 0.90"}
  sample --> measured{"Measured shaking at or above<br/>the action's trip level?<br/>0.085 g · gas valve 0.15 g"}
  probability -->|yes| fire["Latch, then fire the action<br/>(actiond, 50)"]
  measured -->|yes: the override| fire
  fire --> latch[("Latch store, in shared memory:<br/>holds until a reset")]
  latch --> status["/dev/headstart/status<br/>(statusd, 10)"]
```

### How Headstart uses QNX

| QNX feature | Where | What it does here |
|---|---|---|
| Synchronous message passing: `MsgSend`, `MsgReceive`, `MsgReply`, with `name_attach` and `name_open` | `src/common/ipc.c`: `ipc_serve`, `ipc_connect`, `ipc_send`, `ipc_next`, `ipc_accept` | Each sample goes from sensord to detectd to actiond with no queue between them. A server replies before it works, so its client is never held; a client whose server died finds the restarted one by its name and sends again |
| Fixed-priority channels: `ChannelCreate(_NTO_CHF_FIXED_PRIORITY …)` and `dispatch_create_channel` | `src/common/ipc.c`: `ipc_serve` | No client can pull a trusted-path server below its own priority: after a replay, detectd and actiond still run at 45 and 50 |
| Pulses, each at an explicit priority: `MsgSendPulse` | `src/common/reset.c`: `reset_send`; `src/supervisor/main.c`: `reap`; `src/common/ipc.c`: `ipc_report_ready` | The reset, the death notices and the ready reports never block their sender |
| Timers that deliver pulses, on absolute deadlines: `timer_create`, `timer_settime` with `TIMER_ABSTIME` | `src/sensord/main.c`: `deadline_timer_open`, `wait_until` | Each sample goes out at its recorded time, so a replay never drifts: in the evidence run, every replay ended within 14 ms of its due time |
| `SCHED_FIFO` priorities set at spawn: `posix_spawn` with `POSIX_SPAWN_SETSCHEDULER` | `src/supervisor/main.c`: `start` | supervisor 60, actiond 50, detectd 45, sensord 40, statusd 10 |
| Death notification: `waitid` in a reaper thread | `src/supervisor/main.c`: `reap`, `on_death`, `restart` | A killed process is serving again within about 7 ms, with no heartbeats |
| Shared memory: `shm_open`, `mmap` | `src/common/latch_store.c`: `latch_store_open`, `latch_store_read` | The latches survive an actiond restart, so no action is lost or fired twice; statusd reads them without a lock |
| A resource manager: `resmgr_attach`, `iofunc_read_verify`, a custom devctl | `src/statusd/main.c`: `io_read`, `io_devctl` | `cat /dev/headstart/status` shows each action's latch, and the devctl sends the reset |
| Monotonic timestamps: `clock_gettime_mon_ns` | `src/common/log.c`: `log_line` | Every event line carries `mono_ns`, the clock the decision time is measured on |
| The system logger: `slog2_register`, `slog2c` | `src/common/log.c`: `log_open`, `log_line` | Every event line also lands in slog2 |
| A serial port for the event log | `src/common/log.c`: `write_line`, to `/dev/ser2`; `image/definitions.zz.custom` | QEMU writes the guest's second serial port to a file on the Mac, which the dashboard follows |
| The build and the image: `qcc`, `mkqnximage` | `Makefile`, `image/build-image.sh` | x86_64 for QEMU; aarch64le cross-compiled |

## Evaluation

### On QNX 8.0

The table's numbers come from the evidence run: each recording replayed in real time on QNX 8.0, in its own boot of the image, with its event log kept in [docs/evidence](docs/evidence). It ran on Dec 5 and 6, 2026, in QEMU 11.1.4 x86_64 with one CPU on an Apple M4 Mac (Mac16,12, 16 GB, macOS 26.5.2). QEMU emulates the x86_64 processor there, so the timings are not hardware numbers.

<!-- headstart:evidence:start -->
<!-- Written by `python3 -I model/evidence.py --readme` from the logs in docs/evidence; `--check-readme` fails when it differs. Do not edit by hand. -->

_62 recordings, each replayed in real time in its own boot of QNX 8.0._

| Check | Result on QNX 8.0 |
|---|---|
| The same lines as the host replay | 62 of 62 recordings: every trusted-path line matches the host replay tool's |
| Check 1: confirmed before strong shaking | 7 of 7 recordings that reach the strong level confirmed a trigger before strong shaking: Pinotepa 2018, 1 of 1, 11.7 s before it; Oaxaca 2020, 4 of 4, 6.5 to 18.8 s before it; Acapulco 2021, 2 of 2, 1.8 to 2.3 s before it |
| Check 2: quiet noise and disturbances | No trigger confirmed in 15 recordings of quiet noise (10.7 armed device-hours) or 4 door slams and footsteps, 4 triggers withdrawn, and no action fired on any of them or on the trucks; the trucks confirmed 3 of their 3 triggers, a known limit |
| Check 3: decision time | 26 actions fired a median 6.0 ms after their sample was due, the slowest 12.6 ms, and every replay ended within 13.6 ms of its due time |
| Check 5: no gas valve on weak shaking | The gas valve closed on 5 recordings, none of the 55 whose peak stays below the strong level |
| Repeatable | 40 of 40 earthquake recordings, replayed twice, log the same lines apart from their timestamps |
<!-- headstart:evidence:end -->

Check 1 also asks for the detection rate and the time to detection. They need each recording's P-wave pick, made from the downloaded recordings, which the repo does not hold, so they are measured on the host replay, in the table under [The forecast](#the-forecast). On QNX, the M7 recordings among them log the same trigger lines, as the first row shows.

Checks run by their own scripts, each on the same QEMU guest:

- **Restart (check 6).** `scripts/check-recovery.sh` killed actiond, detectd, sensord and statusd, one per replay of 2018 device 006, after the alarm and before strong shaking. Each was back within 3.4 to 7.2 ms, nothing else restarted, and every action fired exactly once (Dec 6, 2026; [its summary](docs/evidence/checks/check-6-recovery.txt)).
- **statusd cannot slow the trusted path.** `scripts/check-status.sh` replayed the same recording with statusd idle, kept busy by a reader, and stopped through the firings: the slowest action stayed within 5 ms of the idle runs' (Dec 5, 2026).
- **A fresh clone builds (check 8).** `scripts/check-clean-build.sh` built every program for x86_64 and aarch64le with no warnings, and the image booted ([its summary](docs/evidence/checks/check-8-clean-build.txt)).
- **The codelab works as written.** `scripts/check-codelab.sh` followed it from an empty folder and checked every line it shows ([its summary](docs/evidence/checks/codelab.txt)).

### The forecast

Measured on the Mac by replaying the recorded samples through detectd's and actiond's own C code (`build/host/replay_scan`), each earthquake's recordings with a forecast trained on the other earthquakes only. On QNX, every recording logs the same lines as this host replay, as the first row above shows. The forecast compiled into the image is trained on every earthquake, the three M7s included, so on their recordings it does better than these held-out results: on 2018 device 006 it fires the alarm 9.1 s before strong shaking, as the crash picture shows, where held out it leaves all three actions to the override. Details: [docs/results.md](docs/results.md).

<!-- results: written by model/evaluate.py -->
| Metric | Result |
|---|---|
| Detection rate | 101 of 120 recordings with a clear P-wave pick (84%) have a confirmed trigger within 2 s of the pick; 9 have none, 9 come later and 1 earlier |
| Time to detection | median +0.41 s after the pick, 60 within 0.5 s |
| False triggers | quiet noise: 0 confirmed in 10.7 device-hours (0.00 per device-hour), 0 withdrawn; each synthetic disturbance below |
| Range coverage (80% range, earthquake held out) | all earthquakes pooled: 0.5 s window 86/116, 1 s window 89/116, 2 s window 89/116, 3 s window 91/116; per earthquake below and in docs/results.md |
| Alarm, probability threshold 0.30, trip level 0.085 g | the forecast fired it before strong shaking on 9 of 13 recordings that reach strong shaking; the override alone on 4. False alarms on 4 of 194 recordings without strong shaking |
| Elevator, probability threshold 0.50, trip level 0.085 g | the forecast fired it before strong shaking on 9 of 13 recordings that reach strong shaking; the override alone on 4. False alarms on 0 of 194 recordings without strong shaking |
| Exits, probability threshold 0.70, trip level 0.085 g | the forecast fired it before strong shaking on 6 of 13 recordings that reach strong shaking; the override alone on 7. False alarms on 0 of 194 recordings without strong shaking |
| Gas, probability threshold 0.90, trip level 0.15 g | the forecast fired it before strong shaking on 1 of 13 recordings that reach strong shaking, after it on 1; the override alone on 6; not fired on 5 that stayed under its trip level. False alarms on 0 of 194 recordings without strong shaking |

Seconds gained on each recording that reaches strong shaking, earthquake by earthquake ("override": the override fired it, so it gave no warning):

| Recording | Peak shaking | Alarm | Elevator | Exits | Gas |
|---|---|---|---|---|---|
| 2018-02-16-pinotepa-m7.2/006 (M7.2) | 0.139 g | override | override | override | not fired |
| 2020-01-05-reforma-de-pineda-m5.9/005 (M5.9) | 0.089 g | override | override | override | not fired |
| 2020-01-05-reforma-de-pineda-m5.9/007 (M5.9) | 0.152 g | +11.9 s | +9.9 s | override | override |
| 2020-01-15-san-juan-colorado-m5.0/004 (M5.0) | 0.183 g | +2.2 s | +2.2 s | +2.2 s | override |
| 2020-01-17-ixtepec-m5.2/005 (M5.2) | 0.187 g | +1.8 s | +1.8 s | +0.3 s | -0.7 s |
| 2020-06-23-oaxaca-m7.4/001 (M7.4) | 0.172 g | +6.5 s | +6.5 s | +5.0 s | override |
| 2020-06-23-oaxaca-m7.4/002 (M7.4) | 0.112 g | override | override | override | not fired |
| 2020-06-23-oaxaca-m7.4/005 (M7.4) | stops early | override | override | override | override |
| 2020-06-23-oaxaca-m7.4/007 (M7.4) | stops early | +11.5 s | +11.5 s | override | override |
| 2020-06-24-san-miguel-figueroa-m5.4/001 (M5.4) | 0.106 g | +1.9 s | +1.9 s | +0.8 s | not fired |
| 2021-07-01-san-pedro-atoyac-m5.0/004 (M5.0) | 0.132 g | +2.8 s | +2.8 s | override | not fired |
| 2021-09-08-acapulco-m7.0/011 (M7.0) | 0.454 g | +1.2 s | +0.2 s | +0.2 s | override |
| 2021-09-08-acapulco-m7.0/014 (M7.0) | stops early | +2.3 s | +2.3 s | +1.8 s | +0.8 s |

Range coverage on the earthquakes that reach strong shaking:

| Earthquake | Labelled recordings | 0.5 s window | 1 s window | 2 s window | 3 s window |
|---|---|---|---|---|---|
| 2018-02-16-pinotepa-m7.2 (M7.2) | 5 | 0/5 | 0/5 | 0/5 | 0/5 |
| 2020-01-05-reforma-de-pineda-m5.9 (M5.9) | 2 | 0/2 | 2/2 | 2/2 | 2/2 |
| 2020-01-15-san-juan-colorado-m5.0 (M5.0) | 4 | 4/4 | 4/4 | 4/4 | 4/4 |
| 2020-01-17-ixtepec-m5.2 (M5.2) | 3 | 2/3 | 3/3 | 2/3 | 2/3 |
| 2020-06-23-oaxaca-m7.4 (M7.4) | 3 | 2/3 | 2/3 | 2/3 | 2/3 |
| 2020-06-24-san-miguel-figueroa-m5.4 (M5.4) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2021-07-01-san-pedro-atoyac-m5.0 (M5.0) | 4 | 2/4 | 2/4 | 2/4 | 1/4 |
| 2021-09-08-acapulco-m7.0 (M7.0) | 2 | 0/2 | 0/2 | 0/2 | 2/2 |

False triggers on each synthetic disturbance (labelled synthetic, so in no rate):

| Synthetic disturbance | Triggers | Confirmed | Withdrawn | Actions fired |
|---|---|---|---|---|
| synthetic/door-slam-100gal | 1 | 0 | 1 | 0 |
| synthetic/door-slam-10gal | 1 | 0 | 1 | 0 |
| synthetic/door-slam-40gal | 1 | 0 | 1 | 0 |
| synthetic/footsteps-2gal | 1 | 0 | 1 | 0 |
| synthetic/truck-10gal | 1 | 1 (known limit) | 0 | 0 |
| synthetic/truck-2gal | 1 | 1 (known limit) | 0 | 0 |
| synthetic/truck-5gal | 1 | 1 (known limit) | 0 | 0 |
<!-- end of results -->

## Measured findings

Each finding says what was measured, on what, when and how often.

- **QEMU stops reading mkqnximage's disk description after about 20 boots.** `disk-qemu.vmdk` describes the flat disk file in 512 bytes and has no `CID` line, so in each boot that writes to the disk, QEMU 11.1.4 adds a `parentCID` line, until the line naming the disk no longer fits and QEMU refuses it: "Invalid file: no extent lines present". It stopped the evidence run after 18 recordings (Dec 5, 2026). With `qemu-io`, the 20th open that writes fails the same way, while the raw disk file opened 30 times. Headstart boots the raw file.
- **One emulated CPU, not two.** With two vCPUs on a busy Mac, an action fired up to 79.7 ms after its sample was due; with one, within 2.4 to 2.7 ms, in the same check with statusd kept busy (Dec 5, 2026). With one CPU, QNX's priorities alone decide what runs.
- **A sleeping Mac stops the replay.** QEMU's virtual clock follows the Mac's monotonic clock, which counts sleep on macOS: after 15 to 17 minutes of idle sleep, every remaining sample fell due at once (2 runs, Dec 5, 2026). `scripts/boot.sh` keeps the Mac awake with `caffeinate -i -s`, and `model/latency.py` reports a replay that fell behind from its END line's lag.
- **Absolute deadlines keep a replay on pace.** sensord's timer fires on absolute deadlines, so samples never drift: on the Mac that stayed awake, a 300 s replay of 2018 device 006 ended 6 to 10 ms after its due time (`scripts/check-replay.sh`, Dec 5, 2026). Check 3 above checks the same for every replay, from its END line.
- **A message to a restarted server fails with EBADF.** In the codelab, the ticker's next `MsgSend` after its counter was killed failed with `EBADF` ("Bad file descriptor"), not `ESRCH`, on both runs of `scripts/check-codelab.sh` that check the error by name (Dec 5, 2026).
- **A fixed-priority channel keeps its server's priority.** After each replay, `pidin` showed detectd at 45 and actiond at 50, the priorities they started at, though sensord at 40 sends to them (every run of `scripts/check-replay.sh`, Dec 5, 2026).

## Limits

- **No warning near the epicentre.** A site near the hypocentre gets no warning before the S wave: about 4 km away for the first feature window, and about 8 km more for each further second of window and latency.
- **No location or magnitude.** Headstart decides from one sensor's shaking; it does not estimate an earthquake's location or magnitude.
- **A passing truck confirms a trigger.** No action fires on one, but the trigger alone cannot tell a truck from an earthquake's first wave (check 2).
- **Emulated timing.** Every timing here was measured in QEMU on a Mac, not on hardware.
- **Default passwords.** The QEMU image is QNX's development image with default passwords, so any port forward binds to 127.0.0.1.
- **The reset.** `hsctl reset` stands in for a physical reset; a live building needs a reset policy.
- **The gas valve's trip level.** 0.15 g is an unverified choice, informed by certified-valve standards.
- **Research software.** Headstart must not be relied on to protect people.

## The data

The recordings come from [OpenEEW](https://github.com/openeew/openeew), Grillo's network of accelerometers in Mexico, at 31.25 samples a second, under CC BY-SA 4.0. The image carries 62 replay files: 40 recordings of three M7 earthquakes (Pinotepa M7.2 in 2018, Oaxaca M7.4 in 2020 and Acapulco M7.0 in 2021), 15 recordings of quiet noise from the same sensors, 10.7 hours in all, and 7 synthetic disturbances, door slams, footsteps and passing trucks, always labelled synthetic. The forecast is trained on the moderate Mexican earthquakes the same sensors recorded, from M5.0 to M6.9, as well as the three M7s. How each replay file was made is in [data/LICENSE](data/LICENSE) and [docs/research/openeew-data.md](docs/research/openeew-data.md).

## Prior work

Headstart puts known ideas together and claims to have invented none of them. Network systems such as the USGS's ShakeAlert locate an earthquake from many stations and alert by magnitude and expected intensity; the partners that act on an alert set their own action levels, and ShakeAlert publishes no rule for how sure an alert must be before each action. Onsite systems decide from one station's first seconds of P wave: Wu and Kanamori's displacement and period features (2008), and P-Alert in Taiwan, which warns at fixed displacement or acceleration levels. OpenEEW's own detector used a ratio of short to long averages, as Headstart's trigger does. Headstart's part is the policy: a forecast of peak shaking with its uncertainty, a threshold per action set by what a false alarm costs, the measured-shaking override as the backstop, and latches that survive a crash, on QNX. Sources: [docs/research/eew-parameters.md](docs/research/eew-parameters.md).

## Setup

### Set up a Mac for QNX 8.0

QNX no longer offers its host tools or Software Center for macOS, so the SDP is installed and the code is built in an Ubuntu Docker container, and the image boots in QEMU from Homebrew. A setup script walks you through the one-time steps, including the ones that need you (the myQNX licence and the Software Center download):

```sh
scripts/setup-mac.sh
```

Then, each time:

```sh
scripts/build.sh          # compile for QNX 8.0 in the container and build the QEMU x86_64 image
scripts/boot.sh           # boot it: the console is this terminal (Ctrl-A X quits); the event log goes to build/qemu/events.log
scripts/boot.sh --check   # or boot headless and check it: QNX boots and two processes exchange a message
```

Built with QNX SDP 8.0.0 (the 8.0.0 baseline with the package updates of Dec 4, 2026; the guest kernel reports 8.0.0) and qcc with GCC 12.2.0. The target is QEMU x86_64; `make ARCH=aarch64le` cross-compiles the same programs for aarch64le. On Apple silicon both the container and the x86_64 guest run under emulation, so timings are not hardware numbers.

### Rebuild the data and the forecast

The replay files in `data/replay` and the trained forecast in `include/generated/forecast_coeffs.h` are committed, so the build needs neither step. To make them again from OpenEEW's public recordings, which needs no account:

```sh
uv run python -I model/fetch_data.py       # the recordings around each earthquake in model/earthquakes.csv, into data/raw
uv run python -I model/pick_p.py           # each recording's P-wave pick, for the detection rate
uv run python -I model/convert.py          # the replay files
uv run python -I model/quiet_noise.py      # hours of quiet noise, checked against USGS's catalogue
uv run python -I model/disturbances.py     # their replay files, and the synthetic disturbances
uv run python -I model/make_dataset.py     # the features and labels the forecast learns from
uv run python -I model/train_forecast.py   # the forecast
uv run python -I model/export_c.py         # the forecast as the C header detectd compiles
uv run python -I model/evaluate.py         # the results under The forecast, and docs/results.md
```

### Tests and checks

```sh
make test                                          # the C modules' host tests
uv run pytest                                      # the model, the data and Python and C parity
node --test dashboard/tests/headstart.test.mjs     # the dashboard's logic
```

| Script | What it checks, on the QNX guest unless it says otherwise |
|---|---|
| `scripts/check-replay.sh [recording...]` | Replays each recording and compares the event log with the host replay; checks the decision time, slog2 and the servers' priorities. `--fault` replays a file with a sample that is not finite |
| `scripts/check-recovery.sh [process...]` | Kills each process during a replay, and checks that it came back within a second and that no action was lost or fired twice |
| `scripts/check-status.sh` | Reads the status file while a replay runs, keeps statusd busy and stops it, and checks that the trusted path's timing is unchanged and every status read whole |
| `scripts/evidence.sh` | Replays every recording, each in its own boot, keeps the logs in `docs/evidence`, and checks them with `model/evidence.py` |
| `scripts/check-clean-build.sh` | On the Mac: clones the repo and builds it from these steps in a new container |
| `scripts/check-codelab.sh` | On the Mac: follows the codelab from an empty folder, in a new container and QEMU |

### The demo video

The video was filmed live on QNX 8.0 by `video/session.py`, which boots the image, types the commands at the guest's console and films the dashboard in headless Chromium. `video/stills.py` photographs the held views, played from that run's event log, and the cards in `video/cards/`; `video/voice.py` reads `video/script.json` aloud with Kokoro-82M (Apache 2.0) and checks each take with Whisper; `video/score.py` writes the music; and `video/mix.py`, `video/render.py` and `video/finish.sh` put it together. `video/qa_words.py` checks every spoken line in the finished video. The video itself is not in the repo.

The tools need Node 22, with `npm ci` in `video/` for Playwright, and their own Python 3.12 environment:

```sh
uv venv .venv-video --python 3.12 && uv pip install --python .venv-video -r video/requirements.txt
```

## Layout

- `src/`: the QNX programs (`sensord`, `detectd`, `actiond`, `supervisor`, `statusd`, and the `hsctl` command) and `common/`, the QNX code they share; the decision logic is plain C that the host tests compile too.
- `tests/`: the host tests, one per C module.
- `model/`: the data pipeline, the forecast's training and export, the evaluation, and the checks that read event logs.
- `dashboard/`: the page, its logic, and `bridge.py`, which serves it the event lines.
- `image/`: the mkqnximage snippets and `run_demo`.
- `scripts/`: the Mac setup, the build, the boot, and the checks.
- `video/`: the scripts that make the demo video.
- `data/`: the replay files, under CC BY-SA 4.0.
- `docs/`: the spec, the decisions (`adr/`), the research notes, the codelab, the results and the evidence.

## License

The code is Apache 2.0, see [LICENSE](LICENSE). The recordings in `data/` keep OpenEEW's CC BY-SA 4.0, with their attribution and a note of the changes, in [data/LICENSE](data/LICENSE); they are not covered by Apache 2.0. The fonts are under the SIL Open Font License 1.1: Archivo ([dashboard/fonts/OFL.txt](dashboard/fonts/OFL.txt)) and JetBrains Mono ([video/fonts/JetBrainsMono-OFL.txt](video/fonts/JetBrainsMono-OFL.txt)).

The architecture diagram was drawn with [stack-diagram](https://github.com/caru-ini/stack-diagram), with logos from [svgl](https://svgl.app) and icons from [Lucide](https://lucide.dev). The Apple, Docker and Python logos are trademarks of their owners, and showing them implies no endorsement. QNX is a trademark of BlackBerry Limited.
