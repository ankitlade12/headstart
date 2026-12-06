# Headstart

An earthquake early warning controller for a single building, running on QNX 8.0.

Headstart detects the first, weaker wave of an earthquake (the P wave) on a local sensor and uses the seconds before strong shaking arrives to sound the alarm, recall the elevator, unlock the exits and close the gas valve. Each action fires at its own probability threshold.

> **Research demo.** Headstart is not a certified warning system and must not be relied on to protect people.

## Status

In progress for the QNX Global Hackathon (build week Nov 30 to Dec 4, 2026). The product spec is [docs/spec.md](docs/spec.md), its design decisions are in [docs/adr/](docs/adr/), and the domain terms are in [GLOSSARY.md](GLOSSARY.md).

## Results

Measured on the Mac by replaying the recorded samples through detectd's and actiond's own C code (`build/host/replay_scan`), each earthquake's recordings with a forecast trained on the other earthquakes only. Timing on QNX comes from the evidence run. Details: [docs/results.md](docs/results.md).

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

## Dashboard

The dashboard is one page fed by the event log ([docs/spec.md](docs/spec.md), Dashboard). Without the target, it plays the lines Headstart's own C code writes for a recording:

```sh
make tools
python3 -I dashboard/bridge.py scan data/replay/2020-06-23-oaxaca-m7.4/001.hsr
# then open http://127.0.0.1:8000/
```

To watch a replay on the QNX target, `python3 -I dashboard/bridge.py live build/qemu/events.log` follows the event log as QEMU writes it, waiting for the file and starting again from its top when a reboot truncates it. The page uses the Archivo typeface under the SIL Open Font License 1.1 ([dashboard/fonts/OFL.txt](dashboard/fonts/OFL.txt)).

## Set up a Mac for QNX 8.0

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

At the guest's shell, `run_demo 2018-02-16-pinotepa-m7.2/006` replays that recording through sensord, detectd and actiond in real time, and `run_demo` alone lists the recordings in the image. Give it several recordings to replay them in turn: each starts with the reset command, which the supervisor sends just before it. `scripts/check-replay.sh [recording...]` does the same headless and checks the target's event lines against the host replay of the same file; `--fault` checks that a sample that is not finite is skipped. `scripts/check-recovery.sh` kills actiond, detectd, sensord and statusd, one per replay, and checks that the supervisor brought each back within a second and that no action was lost or fired twice. At the guest's shell, `cat /dev/headstart/status` shows each action's latch, and `hsctl reset` (or `hsctl reset --via-status`, through statusd's devctl) clears them; `scripts/check-status.sh` checks both, and that the trusted path's timing is unchanged while statusd is kept busy or hung. `scripts/check-clean-build.sh` clones the repo and builds it from these steps in a new container.

Built with QNX SDP 8.0.0 (the 8.0.0 baseline with the package updates of Dec 4, 2026; the guest kernel reports 8.0.0) and qcc with GCC 12.2.0. The target is QEMU x86_64; `make ARCH=aarch64le` cross-compiles the same programs for aarch64le. On Apple silicon both the container and the x86_64 guest run under emulation, so timings are not hardware numbers.

## Codelab

[Build a supervised message passing pipeline on QNX 8.0](docs/codelab/README.md) starts from an empty folder and ends with a server, a client and a supervisor that restarts either one: the ideas Headstart's trusted path is built on, cut down to fit a tutorial. `scripts/check-codelab.sh` follows it from an empty folder: it types the page's commands into a shell in a new build container, then into QEMU's console, and checks that the console shows what the page says.

## License and data

The code is Apache 2.0, see [LICENSE](LICENSE).

Earthquake recordings come from the [OpenEEW](https://github.com/openeew/openeew) project (Grillo), licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Any recordings committed to `data/` keep that license, with their attribution and a note of the changes, and are not covered by Apache 2.0.
