# Headstart: Product Spec

Nov 29, 2026, revised Nov 30, 2026

> Converted to Markdown from the original PDF (`Headstart-Product-Spec.pdf`, Nov 29, 2026), then revised on Nov 30, 2026 after a design review. The decisions behind the revision are recorded in [docs/adr/](adr/), and the domain terms are defined in [GLOSSARY.md](../GLOSSARY.md). This file is the working copy of the spec: later edits land here and show in its history.

## Summary

Headstart is an earthquake early warning controller for a single building, running on QNX 8.0. It detects the first, weaker wave of an earthquake on a local sensor and uses the seconds before strong shaking to sound the alarm, recall the elevator, unlock the exits and close the gas valve.

The demo shows it: a real recorded earthquake replays through a simulated sensor in QEMU, each action fires at its own probability threshold, and a counter shows the seconds gained. A synthetic passing-truck signal, labelled synthetic, replays next and no action fires.

| Item | Value |
|---|---|
| Hackathon | QNX Global Hackathon on Devpost |
| Category | Robotics & Medical |
| Target | QNX 8.0 on QEMU x86_64; binaries also cross-compiled for aarch64le |
| Build window | Monday Nov 30 to Friday Dec 4, 2026 |
| Submission deadline | Dec 15, 2026, 2:00 pm EST |
| License | Apache 2.0 for the code; recordings in `data/` are CC BY-SA 4.0 |
| Status | Research demo, not a certified warning system |

## Problem and users

An earthquake sends a fast, weaker P wave ahead of the slower S wave that does the damage. A building that detects the P wave has a few seconds to act. That is too little time for people to recall elevators, unlock exits and shut gas valves by hand, so those actions have to be automatic.

Commercial systems already automate some of them: certified seismic gas valves, elevator seismic switches, and ShakeAlert partner products that stop elevators and close valves. They act on fixed shaking levels or on a network alert, and none publishes a rule for how sure it must be before each action. Headstart is an open, single-sensor design on QNX in which each action has its own probability threshold, set by the cost of a false alarm. It replays real recordings from [OpenEEW](https://github.com/openeew/openeew), an open earthquake early warning project. No QNX entry for this turned up in a search of public hackathon repos on Nov 29, 2026.

| User | What they get |
|---|---|
| People in the building (students, patients, residents) | The alarm sounds, the elevator stops at a floor with doors open, exits unlock |
| Building owner or facility manager | Gas closes early when strong shaking is likely, and rarely on weak shaking |
| Integrators and QNX developers | An open example of protective automation on QNX 8.0 |

## Goals and non goals

Goals, in priority order:

1. Detect the P wave on a single sensor stream; never confirm a trigger on quiet noise, door slams or footsteps, and never fire an action on any disturbance. A passing truck's rumble confirms a trigger: a known limit (see Detection and forecast).
2. Forecast peak shaking at the site with a spread, updated as each feature window completes.
3. Fire four actions (alarm, elevator recall, exit unlock, gas shutoff), each at its own probability threshold.
4. Keep working when any one process except the supervisor crashes.
5. Run on QNX 8.0 in QEMU, with build steps a judge can repeat.
6. Ship the dashboard, codelab, video and README by Friday Dec 4.

Non goals:

- Predicting an earthquake before it starts. Headstart reacts to one that has begun.
- Real sensor drivers or real actuators. The sensor is a replayed recording, and an action fires by setting its latch and writing an event line.
- A network of stations, or estimates of location and magnitude.
- Phone alerts or public warning messages.
- A reset policy for a live building. A reset command re-arms Headstart between replays ([ADR-0004](adr/0004-reset-by-command.md)).
- Any safety certification. This is a research demo.

## Hackathon fit

Headstart enters the Robotics & Medical category, defined as real time applications where timing, safety or reliability is critical. Rules are from the [hackathon page](https://qnx.devpost.com/) and the [official rules](https://qnx.devpost.com/rules).

| Rule | How Headstart meets it |
|---|---|
| Runs on or targets QNX 8.0, QEMU allowed | All target processes are built with qcc and run on QNX 8.0 in QEMU |
| New project, created Nov 2 to Dec 15, 2026 | New repo, first commit Nov 30 |
| Public repo on GitHub, GitLab or Bitbucket | Public GitHub repo named headstart |
| Open source license file visible in the repo About section | Apache 2.0 LICENSE file at the repo root |
| Repo must show real QNX use, not just name it | QNX specific code, build files, image config and recorded target output |
| Build and run instructions with QNX version, target and toolchain | README section with exact commands for x86_64, and the aarch64le cross-compile |
| Text description that points to the QNX evidence | Evidence table in the README, mirrored from this spec |
| Demo video under three minutes, public on YouTube, running on the target | Screen recording of the QEMU run and the dashboard |
| No third party trademarks or copyrighted music in the video | Own dashboard, terminal and cards, no third party logos, original music made for the video |
| All materials in English | Yes |
| Codelab URL for the tutorial bonus | Codelab in docs/codelab, published with the repo |

Judging uses four equally weighted criteria:

| Criterion | Our answer |
|---|---|
| Technological Implementation | Five processes, four of them restarted by the fifth, using message passing on fixed-priority channels, shared memory, timer pulses and a resource manager, each shown in recorded target output |
| Design | An end-to-end demo: replay, detection, forecast, actions, dashboard, recovery |
| Potential Impact | Protective automation for buildings, a real-time control task |
| Innovation & AI Creativity | A learned forecast of peak shaking drives a separate probability threshold for each action, set by the cost of a false alarm |

Prizes. A project can win one Overall prize, one Bonus prize and Community Choice.

| Prize | Amount |
|---|---|
| Grand Prize | $10,000 |
| Best of category | $4,000 |
| Category runner up | $2,000 |
| Best Codelab/Tutorial | $3,500 |
| Best Use of QNX specific Technologies | $3,500 |
| Honorable Mention | $1,000 |
| Community Choice | Blog and social feature, swag |

Key dates, Eastern Time: submissions close Dec 15, 2026 at 2:00 pm. Judging and community voting run Jan 15 to Jan 29, 2027. Winners are announced around Feb 4, 2027.

One team member acts as the Representative who submits and receives any prize.

## How it works

One event runs through seven steps, from the first sample to the reset:

1. **Sense.** sensord replays a recording at the pace it was recorded: each sample at its own time, rebuilt from the sensor's clock ([ADR-0009](adr/0009-replay-samples-at-recorded-times.md)).
2. **Detect.** detectd triggers on the P wave and tracks measured shaking on every sample.
3. **Forecast.** When each feature window (0.5, 1, 2 and 3 s after the trigger) completes, detectd forecasts peak shaking at the site, as a median with a spread that narrows as evidence builds.
4. **Decide.** actiond turns the forecast into the strong-shaking probability and compares it with each action's probability threshold. Measured shaking that reaches an action's measured trip level fires that action directly.
5. **Act.** Forecast-driven actions fire in order of cost: alarm, elevator recall, exit unlock, gas shutoff. The measured-shaking override can fire several at once. Each action latches once fired.
6. **Report.** Every action is written to the event log with its time since the trigger. When strong shaking arrives, the seconds gained by each action are fixed.
7. **Reset.** A reset command clears every latch and re-arms the trigger: it pulses detectd, which re-arms its detector from scratch, and actiond, which clears the latches and writes RESET. `run_demo` sends it before each replay, so one boot can replay any number of recordings.

Timing targets, to be measured and reported as measured:

| Step | Target |
|---|---|
| A completed feature window, or a sample above a measured trip level, to the action's event line | Under 100 ms |
| Process crash to recovery | Under 1 s |

The first forecast exists 0.5 s after the trigger, so no action fires on the forecast before then; the measured-shaking override can fire at any sample. QEMU timer jitter is small next to these targets (a community measurement under emulation gives a p99 of about 2.6 ms), but the README must still say the numbers come from an emulator.

## System architecture

Five processes run on QNX 8.0, plus an optional sixth. Samples flow through the trusted path (sensord, detectd and actiond), which decides and acts without ever waiting on statusd, the dashboard or the advisor.

```mermaid
flowchart LR
  subgraph trusted [Trusted path]
    sensord -->|samples| detectd
    detectd -->|trigger, forecast, measured shaking| actiond
  end
  actiond -->|latches, written before firing| latchstore[(latch store in shared memory)]
  latchstore -.->|read only| statusd
  statusd -->|/dev/headstart/status| terminal[terminal]
  reset[hsctl reset, the supervisor before a replay, or the reset devctl] -->|reset pulse| actiond
  reset -->|reset pulse| detectd
  trusted -->|event lines| serial[(event log on the second serial port)]
  serial --> bridge[bridge.py on the Mac] --> page[dashboard]
  supervisor -.->|spawn, restart on death| trusted
  supervisor -.->|spawn, restart on death| statusd
  modeld[modeld advisor, stretch] -.->|opinion through shared memory| detectd
```

| Process | Priority | Job | Talks to |
|---|---|---|---|
| supervisor | 60 | Spawns every process at its own priority; restarts a process when death notification reports it gone | Every process, by death notification |
| actiond | 50 | Applies the probability thresholds and measured trip levels, keeps the latches, writes the action event lines | Server for detectd; receives the reset pulse |
| detectd | 45 | P wave trigger, measured shaking, features and the forecast | Server for sensord, client of actiond; receives the reset pulse |
| sensord | 40 | Replays a recording on absolute deadlines | Client of detectd |
| statusd | 10 | Resource manager: `/dev/headstart/status` from the latch store, and the reset devctl | Reads the latch store; sends the reset pulses |
| modeld (stretch) | 30, drops to 5 when its CPU budget is spent | Neural earthquake-versus-noise detector | Publishes to shared memory that detectd reads |

Design rules:

- **The trusted path never waits on a lower-priority process.** statusd only reads the latch store, the event log goes to a serial port, and the advisor, if built, publishes into shared memory that detectd reads on its own schedule ([ADR-0001](adr/0001-forecast-on-trusted-path.md), [ADR-0005](adr/0005-event-log-on-serial-port.md)).
- **Priorities hold.** detectd, actiond and the supervisor receive on fixed-priority channels, and every pulse is sent at an explicit priority, so no client can pull the trusted path down ([ADR-0007](adr/0007-fixed-priority-channels.md)).
- **Servers reply at once.** detectd and actiond copy the message and reply before doing work, so a client is never held.
- **Restart on death.** The supervisor restarts a process when death notification reports it gone. There are no heartbeats ([ADR-0006](adr/0006-restart-on-death-latches-in-actiond.md)).
- **Latches survive a restart.** actiond writes each latch to the latch store before it fires the action, and notes in the store once the action's FIRE line is out. A restarted actiond re-maps the store and writes the FIRE line of any action latched but not noted, so no action is lost or fired twice. The other processes restart cold: sensord resumes the replay at its wall-clock position, and detectd re-arms after its warm-up while its measured-shaking override works from the first sample. Nothing restarts the supervisor.
- **The supervisor runs each replay.** `run_demo` asks it with `hsctl replay --reset <file>` and waits for the replay to end. The supervisor sends the Reset just before the replay, and refuses while another replay is under way, so a Reset meant for a new replay never ends a running one's Event. The supervisor picks the replay's start, the monotonic time its first sample is due, a quarter of a second ahead, and starts sensord with the file and the start. A sensord killed during the replay is started again with both and resumes at its wall-clock position, skipping the samples that fell due while it was down.
- **A restart never takes its clients down.** When a send fails because the server died, the client waits for the supervisor to start it again and sends to the new one.
- **A process that cannot start does not spin.** One that dies within a second of being started is started again a second later.
- **statusd never holds actiond up.** It maps the latch store read-only. actiond marks each change with a sequence number, odd while it writes, and statusd copies the latches again if the number was odd or moved, so a read never shows half a change and never takes a lock. Reading `/dev/headstart/status` gives one line per action: whether it fired, when, and what fired it; each open reads one copy, taken at its first read. Nothing waits on statusd: the supervisor learns a restarted server is back from its ready pulse, never by asking it.
- **One protocol header.** All message and pulse types live in `src/common/protocol.h`.

The priority numbers are a starting design and can change, as long as the order stays the same.

## Detection and forecast

Three layers in detectd produce the decision input, all on the trusted path. The advisor can be added after the Wednesday gate without changing any of them.

| Layer | Method |
|---|---|
| Trigger | Ratio of a short-window to a long-window average of the band-passed vertical axis (STA/LTA), confirmed only if the signal holds |
| Measured shaking | The larger horizontal acceleration on every sample, with each axis's resting offset removed. The resting offset is the axis's running mean with a 10 s time constant, an exponential mean that weighs each new sample 1/313 at 31.25 Hz (the plain mean while the first 10 s fill); it is held from a trigger until that trigger is withdrawn, and through an Event, so the shaking cannot drag it |
| Forecast | Log-linear regression of peak shaking on the features of each feature window, with coefficients in a generated header |
| Advisor (stretch, in modeld) | Small 1D convolutional network on a two second window that outputs the probability that the signal is an earthquake and not noise. If it is absent or late, no decision changes |

Trigger parameters. The band, the windows and the ratios are the research defaults in [docs/research/eew-parameters.md](research/eew-parameters.md); the confirmation rule is Headstart's own:

- Remove the mean, then apply a causal 0.5 to 10 Hz band-pass to the vertical axis.
- Short window 0.5 s, long window 10 s. Trigger when the short-window mean absolute amplitude reaches 4 times the long-window one; detrigger at 2.
- Confirm before the first forecast. For 0.5 s after the trigger, the band-passed signal must keep reaching a quarter of its own peak since the trigger, never staying below that level for more than 0.2 s. A trigger that fails is withdrawn before anything forecast-driven can fire, and the trigger re-arms once the ratio falls below 2. The rule looks at the signal, not the ratio, because the short-window average remembers the last 0.5 s: a burst shorter than about 0.3 s, such as a door slam, would otherwise keep the ratio high and pass. detectd sends no forecast until its trigger is confirmed: confirmation takes 16 samples (0.512 s at 31.25 Hz), and the first feature window ends at the same sample. detectd refuses a forecast model whose first window would end sooner.
- A reset re-arms the trigger from scratch, filters and averages included, because the next replay is a new recording whose resting level can differ. The trigger is blind for its 10 s warm-up after each reset, so every replay file starts at least 20 s before its earthquake (see Data).
- Each average starts as the plain mean of the samples so far, so neither starts low while its window fills. Started from zero, the long average would still be a third low when the trigger arms, and the effective trigger ratio would be about 2.6 instead of 4.
- Known limit: a withdrawn trigger re-arms only once the ratio falls below 2. If the first spike of a slowly growing P wave is withdrawn, the shaking that follows keeps the ratio above 2, and the trigger does not fire again for that earthquake. This happens on 1 of the 120 recordings with a clear P-wave pick: an M5.0, 113 km away, with less than 1 gal of shaking. Re-arming on a larger arrival would turn that miss into a late trigger rather than a caught one, so it would not raise the detection rate, and the rule stays.
- Known limit: a rumble in the trigger's band that keeps building, such as the synthetic passing trucks, holds through the confirmation like a P wave, so it confirms a trigger and starts an Event: the host false trigger test (`model/noise_test.py`) confirms all three trucks. Nothing fires on them only because the forecast keeps the strong-shaking probability under the alarm's 0.30 (about 0.004 with the trained model). So check 2 asks that no disturbance fires an action, and counts and reports the trucks' confirmed triggers (decided on Dec 1, 2026). An Event lasts until a Reset, so after one the forecast stays silent until the reset, while the measured-shaking override still works. No single-sensor rule measured on the host fixes it at an acceptable cost. A trigger ratio of 8 rejects the trucks but catches 38 of the 120 recordings with a clear P-wave pick instead of 101. Triggering only if the ratio was below 2 half a second earlier rejects them too, but never confirms on 2020-06-23-oaxaca-m7.4/002, a strong recording, so check 1 fails; below 3 passes check 1 and rejects no truck. Published systems confirm with a 2 s classifier or a second station ([research notes §3.6](research/eew-parameters.md)). The 10.7 device-hours of real noon-time noise gave no trigger at all.

Forecast details:

- **Target.** Peak shaking later in the same recording: the largest measured shaking from the trigger sample on. A recording that stops early is left out of the labels, because its peak shaking may be missing.
- **Features.** A feature window starts at the trigger sample and ends 16, 31, 63 or 94 samples later (0.5, 1, 2 and 3 s at 31.25 Hz). For each window: the peak measured shaking (pa, g), the peak vertical velocity (pv, cm/s) and displacement (pd, cm), the period parameter τc = 2π·√(Σd²/Σv²) (s), and the cumulative absolute vertical acceleration (cav, cm/s). pa is horizontal, the quantity the forecast predicts, where the research notes' Pa is the vertical peak. The vertical acceleration, its velocity and its displacement are each high-passed at 0.075 Hz, each integral before its high-pass, not band-passed like the trigger's; the filters run on every sample, so they have settled when a trigger fires.
- **Output.** For each feature window, a median of log10 peak shaking that is linear in the log10 of the five features, and a spread σ. A feature below its floor, about the sensor's noise, counts as the floor. The fit is ordinary least squares per window, and σ is that window's error on the training data: the standard deviation of its residuals, with the fitted coefficients' degrees of freedom taken out ([ADR-0003](adr/0003-forecast-method-and-fixed-thresholds.md)).
- **Probability.** The strong-shaking probability is 1 − Φ((log10 S − μ)/σ), where S is the strong level, μ the median and Φ the standard normal distribution.
- **Strong level.** 0.085 g (83 cm/s²) of measured shaking, fixed from the literature ([ADR-0002](adr/0002-strong-level-and-measured-trip-levels.md)).

Training rules:

- Train in Python on the Mac. `model/forecast_model.json` holds the model, and `model/export_c.py` writes it as `include/generated/forecast_coeffs.h`. Both are committed (a stub until the first training), so a fresh checkout builds without data or training. Nothing on the target needs Python.
- Training reads the features that detectd's own C code computes, at the sample where the C trigger fires: `build/host/replay_scan` runs that code over each replay file. `model/features.py` recomputes them in Python, and a parity test holds the two within 1e-4.
- Split by earthquake, never by window: evaluation leaves one earthquake out at a time, so no earthquake appears in both training and test data.
- Inference uses fixed size arrays and no dynamic memory.

Metrics reported in the README:

| Metric | Meaning |
|---|---|
| Detection rate | Share of recordings with a clear P-wave pick whose first confirmed trigger falls within 2 s of the pick |
| False triggers | Confirmed triggers per device-hour of quiet noise, and on each disturbance; target zero, except the synthetic trucks, a known limit. Withdrawn triggers and any action fired are reported too |
| Time to detection | From the P-wave pick to the trigger |
| Range coverage | How often the 80% forecast range contains the peak shaking, per earthquake, with that earthquake left out of training |
| Action outcomes | For each action, how often the forecast fired it before strong shaking arrived, after it, or with no strong shaking following, and how often only the override fired it |
| Seconds gained | Per action, on each recording that reaches strong shaking; none for an action that the override fired |

## Action policy

Each action fires when the strong-shaking probability passes its own probability threshold, and the threshold rises with the cost of a false alarm. The thresholds are fixed design choices, not tuned on the data ([ADR-0003](adr/0003-forecast-method-and-fixed-thresholds.md)). The measured-shaking override fires an action when measured shaking reaches its measured trip level ([ADR-0002](adr/0002-strong-level-and-measured-trip-levels.md)). An action fires once, at whichever comes first.

| Action | Cost of a false alarm | Probability threshold | Measured trip level |
|---|---|---|---|
| Sound the alarm | Low | 0.30 | 0.085 g (the strong level) |
| Recall the elevator | Low, but it takes the elevator out of service | 0.50 | 0.085 g |
| Unlock the exits | Medium, a security cost | 0.70 | 0.085 g |
| Close the gas valve | High, needs a manual relight | 0.90 | About 0.15 g, unverified |

Rules that hold in every case:

- An action that has fired stays fired until the next reset.
- The reset command clears every latch at once. There is no automatic re-arm ([ADR-0004](adr/0004-reset-by-command.md)).
- A forecast that arrives late or not at all changes nothing already fired. Until the first forecast, only the override can fire.
- On a sample that brings both a forecast and measured shaking, actiond applies the measured shaking first, so the override is the cause of an action that both would fire. The host replay does the same.
- Thresholds and trip levels live in one place, `src/actiond/policy_config.h`, so a building owner can trade false alarms against seconds gained. A rebuild applies a change.

## QNX features used

Every row below maps a QNX 8.0 feature to where it is used. This table goes into the README as the evidence of QNX use, with the function names filled in from the code.

| QNX feature | Where | Why it matters here |
|---|---|---|
| Synchronous message passing (MsgSend, MsgReceive, MsgReply) with name_attach and name_open | `src/common/ipc.c`; sensord to detectd to actiond | Samples and decisions move with no queues: a sender waits until the receiver replies |
| Fixed-priority channels (`_NTO_CHF_FIXED_PRIORITY`) | detectd, actiond, supervisor | No client or pulse can lower a trusted-path server's priority |
| Pulses (MsgSendPulse) | The reset command, timer wake-ups | Notifications that never block the sender |
| Fixed priority scheduling (SCHED_FIFO), set at spawn | Every process, from `src/supervisor/` | The trusted path runs ahead of statusd and the shell |
| Resource manager (resmgr_attach, iofunc, devctl) | `src/statusd/` | `/dev/headstart/status` shows the latches, and a devctl sends the reset command |
| Timers that deliver pulses, on absolute deadlines | sensord | The replay never drifts, and it resumes at the right sample after a restart |
| Shared memory (shm_open, mmap) | actiond's latch store, read by statusd | Latches survive an actiond crash, and readers never block actiond |
| Process supervision (posix_spawn, death notification) | `src/supervisor/` | A crashed process restarts within 1 s at its own priority |
| Monotonic timestamps (clock_gettime_mon_ns) | `src/common/log.c` | Each event line carries a guest timestamp for latency |
| System logger (slog2) | `src/common/log.c` | Every event line also lands in one time ordered system log |
| qcc build files and mkqnximage config | `Makefile`, `image/` | The repo builds and boots on QNX 8.0 for x86_64, and cross-compiles for aarch64le |

Stretch items, only after the Wednesday gate:

- modeld with the advisor's network under a SCHED_SPORADIC CPU budget, receiving on a fixed-priority channel (check 7).
- Boot the aarch64le image.
- Drop root abilities with procmgr_ability.
- Capture a kernel trace of one event with tracelogger and keep it in docs/evidence.

## Data

All earthquake data comes from the OpenEEW archive of raw accelerometer recordings, in a [public S3 bucket](https://registry.opendata.aws/grillo-openeew/) (`https://grillo-openeew.s3.amazonaws.com/`) that needs no AWS account. Headstart uses its legacy Mexican sensors: 31.25 Hz, x axis vertical, acceleration in gal with no gravity, and device locations in the metadata. The archive ends on 2022-06-16. Details are in [docs/research/openeew-data.md](research/openeew-data.md).

| Set | Size | Use |
|---|---|---|
| M7 earthquakes | 3 earthquakes (2018 M7.2, 2020 M7.4, 2021 M7.0), 41 recordings, 7 of them reaching strong shaking. 40 are replay files: the other starts less than 20 s before its origin | Forecast evaluation, leaving one earthquake out at a time; the demo |
| Moderate earthquakes | 45 earthquakes (M5.0 to M5.9, 2017 to 2022) with a legacy sensor online within 200 km and at least one clear P-wave pick: 183 recordings from the 10 nearest such sensors (3 earthquakes had more), 107 with a clear pick. 6 recordings from 5 of them reach strong shaking; on two of those the trigger fires before the catalogued origin, which only a device clock off by several seconds explains. `model/catalogue.py` builds them from USGS ComCat into `model/earthquakes.csv`; the 45 it left out are in `model/earthquakes_dropped.csv` with the reason | Forecast training, and evaluation with each earthquake held out in turn |
| Quiet noise | 15 weekday hours from 18:00 UTC, midday in central Mexico, from 11 of the same sensors (2018 to 2022), each with no ComCat earthquake of M2.5 or more within 500 km: 10.7 device-hours with the trigger armed. `model/quiet_noise.py` fetches them, and `model/quiet_hours.csv` lists every candidate hour tried with the reason it was kept or left out | False trigger test |
| Disturbances | Seven synthetic signals added to real quiet noise, labelled synthetic: door slams of 10, 40 and 100 gal (0.15 s of 5 Hz), passing trucks of 2, 5 and 10 gal (a 2 to 7 Hz rumble that builds for 5 s, holds for 5 s and fades for 5 s) and footsteps of 2 gal (30 s at 1.8 steps a second). The peak is vertical; the horizontal axes carry a fixed share of it | False trigger test |

Pipeline:

1. `model/fetch_data.py` downloads the recordings around each earthquake in `model/earthquakes.csv`, rebuilding sample times from the device clock.
2. `model/pick_p.py` marks an independent P-wave pick on each recording, for the time-to-detection metric only.
3. `model/convert.py` writes each recording as a replay file for sensord, keeping every sample exactly as recorded ([ADR-0009](adr/0009-replay-samples-at-recorded-times.md)).
4. `model/make_dataset.py` reads, for each replay file, the event lines of `build/host/replay_scan`: the confirmed trigger, each feature window's features and the peak measured shaking, all computed by detectd's own C code. It writes `data/cache/dataset.csv`, one row per recording and feature window with its earthquake, for the earthquake-level split. A recording that stops early keeps its features but has no label. (`model/scan_triggers.py` reads the same lines to score the trigger against the P-wave picks.)
5. `model/train_forecast.py` fits the forecast, and `model/export_c.py` writes `include/generated/forecast_coeffs.h`.
6. `model/evaluate.py` produces the metrics: it fits the forecast with each earthquake left out in turn, replays that earthquake's recordings with it through `build/host/replay_scan`, and writes `docs/results.md` and the results table in the README.
7. `model/quiet_noise.py` fetches the quiet-noise hours, `model/disturbances.py` writes them and the disturbances as replay files, and `model/noise_test.py` runs the false trigger test on the host.

Replay file format (written by `model/replay_file.py`, read by `src/common/replay_file.c`):

- **Header.** Magic `HSR1`, format version, the sensor's nominal sample rate, sample count, the time of the first sample, the earthquake's origin, axis order with the vertical axis first, units (gal), recording id, and a flag for a recording that ends early (before the fetched window ends), whose peak shaking may be missing.
- **Rows.** Four little-endian float32 values: the sample's time in seconds after the first sample, then the vertical and the two horizontal axes. Times start at 0 and strictly increase, and every value is finite.
- **Reading.** A sample with a value that is not finite is a sensor fault, not a broken file: sensord skips it, with a FAULT line at its time, so it never reaches detectd, and the replay goes on (decided on Dec 5, 2026). A row that breaks any other rule ends the replay, since nothing after it can be trusted. sensord also refuses a replay file whose nominal rate is not 31.25 Hz, the rate detectd counts samples at.
- **Times.** Every sample keeps its value and its device-clock time; nothing is resampled. A gap longer than 0.5 s splits a recording, and the replay file keeps the stretch that holds the origin (for quiet noise, the longest stretch). A replay file starts at least 20 s before its earthquake's origin (most start 60 s before), so the trigger has warmed up before any wave arrives; a recording that cannot is skipped.

Rules:

- Keep every sample as recorded, at its time rebuilt from the device clock: never resample, and do not trust the header's sample rate alone.
- The replay files for the demo, the evidence run and the tests are committed in `data/` under CC BY-SA 4.0. They carry credit to Grillo and OpenEEW, a link to the license and a note of the changes. The README says `data/` is not Apache 2.0, and raw downloads stay untracked.
- Label every synthetic recording as synthetic: it lives in `data/replay/synthetic/`, its recording id starts with `synthetic/`, and the results name it so.

## Dashboard

The dashboard is one HTML page with no framework, fed by the event log. It is what the video shows.

| Panel | Shows |
|---|---|
| Waveform | The replayed recording, plotted on the Mac, with a marker at the trigger |
| Forecast | The forecast median and its 80% range for each feature window |
| Actions | Four lights (alarm, elevator, exits, gas) with the time each fired and whether the forecast or the override fired it |
| Seconds gained | A counter per action, fixed when strong shaking arrives, and a dial whose red hand counts the first action's, from its firing to strong shaking |
| Health | One light per process, lit once the event log reports it running (the supervisor spawned or restarted it, or it wrote a line), plus its restart count |

How the data reaches the browser: the processes write event lines to the guest's second serial port, QEMU writes that port to a file on the Mac, and `dashboard/bridge.py` tails the file and serves it to the page. Replays, kills and resets run in the terminal, which the video also shows. Nothing on the target depends on the dashboard ([ADR-0005](adr/0005-event-log-on-serial-port.md)).

The bridge has three sources: `live` follows the serial log as QEMU writes it, `play` paces a captured log by its replay times, and `scan` plays the lines `build/host/replay_scan` writes for any replay file, so the page works without the target. Every stream starts with the action policy as `build/host/replay_scan --policy` prints it, so the page holds no copy of it.

The event log has one line per occurrence. The values below are illustrative, not real output:

```text
t=0.000   sensord  REPLAY    recording=2018-02-16-pinotepa-m7.2/006
t=8.420   detectd  TRIGGER
t=8.932   detectd  CONFIRMED
t=8.932   detectd  FORECAST  window=0.5 median_g=0.045 sigma=0.67
t=8.933   actiond  FIRE      action=alarm cause=forecast p=0.34
t=10.436  detectd  FORECAST  window=2 median_g=0.107 sigma=0.49
t=10.437  actiond  FIRE      action=elevator cause=forecast p=0.58
t=20.810  detectd  STRONG    measured_g=0.085
t=20.811  actiond  FIRE      action=exits cause=override measured_g=0.085
```

Each line carries the replay time `t` in seconds from the start of the recording, and the guest's monotonic time in nanoseconds (`mono_ns`, left out above) for latency.

On the target the lines are REPLAY (recording, samples, origin_t, and start_ns, the monotonic time its first sample is due; a sensord restarted during the replay writes it again at its replay time, with the same start), FAULT (sample: a sample with a value that is not finite, skipped before it reaches detectd), END (samples: the rows the replay went through, skipped ones included, fewer than REPLAY's count only if a row broke the replay file's rules), ARMED, then TRIGGER, CONFIRMED and WITHDRAWN (sample), FORECAST (window, median_g, sigma), STRONG (measured_g, sample), FIRE (action, cause, and p or measured_g), RESET (at the replay time of the last sample actiond saw since the Reset before, 0 if none), and the supervisor's SPAWN (process) for each process it starts and RESTART (process, down_ms: from the death to the process being back; a restarted server says it serves again with a ready pulse to the supervisor, once its name, or statusd's file, is attached, and sensord is back once started, its second REPLAY line resuming the replay) for each it restarts. `src/common/event_log.c` formats every line, `src/common/log.c` adds `mono_ns` and writes it ([ADR-0005](adr/0005-event-log-on-serial-port.md)), and `model/event_log.py` reads them. What each process writes is decided once, in `src/sensord/replay_log.c`, `src/detectd/detector_log.c`, `src/actiond/actions.c` and `src/supervisor/supervisor_log.c`, which write through `log.c` on the target and, for the trusted path's three, to standard output on the Mac. On the Mac, `build/host/replay_scan` runs them for any replay file and writes the same lines without `mono_ns`, plus two that training needs: FEATURES (window, sample and the five features) with each FORECAST, and PEAK after END (the largest measured shaking of the recording, and once an Event has started, `event_peak_g`, the largest from its trigger sample on). `scripts/check-replay.sh` replays recordings on the target, in one boot, and checks with `model/target_parity.py` that each replay starts with a RESET after the one before ended, and that in each replay each process wrote the host replay's lines, in its own order: lines of different processes can interleave, since the processes run at once on two CPUs. A REPLAY line with a new `start_ns` starts a replay; one with the replay's own `start_ns` is a restarted sensord resuming it. `replay_scan --policy` prints the compiled policy as one POLICY line.

Video rule: no third party logos or copyrighted music may appear, so record only this page and the terminal.

## Repository layout, build and run

One public GitHub repo named headstart holds the code, the data the demo needs, and the evidence. Files marked (exists) are in the repo now; the rest are planned.

```text
headstart/
  LICENSE                    Apache 2.0 (exists)
  README.md                  what it is, build and run, evidence table, results (exists)
  GLOSSARY.md                domain terms (exists)
  Makefile                   host tests and tools, and QNX targets for x86_64 and aarch64le (exist)
  pyproject.toml, uv.lock    Python 3.12 environment for model/ (exists)
  src/
    common/                  replay_file.c, event_log.c, protocol.h, ipc.c, log.c, reset.c, the
                             reset pulses, and latch_store.c, which actiond writes and statusd
                             reads (exist)
    sensord/                 main.c, which replays a recording on absolute deadlines, and
                             replay_log.c, its event lines (exist)
    detectd/                 detector.c, trigger.c, filter.c, shaking.c, features.c, forecast.c,
                             detector_log.c and the QNX main loop, main.c (exist)
    actiond/                 policy.c, policy_config.h, actions.c and main.c (exist)
    statusd/                 main.c, the resource manager at /dev/headstart/status and its reset
                             devctl, and status_text.c, the file's text (exist)
    supervisor/              main.c: spawn, restart on death, run each replay; supervisor_log.c,
                             its event lines (exist)
    tools/                   replay_scan.c, the host replay tool, and forecast_model_file.c, the
                             text model it can load; roundtrip.c, the QNX toolchain check; hsctl.c,
                             the reset command and the command that asks for a replay (exist)
    modeld/                  stretch: the advisor's network under a CPU budget
  include/generated/         forecast_coeffs.h (exists: the trained forecast)
  model/                     fetch_data.py, catalogue.py, common.py, earthquakes.csv,
                             earthquakes_dropped.csv, pick_p.py, convert.py, replay_file.py,
                             scan_triggers.py, event_log.py, features.py, export_c.py,
                             forecast_model.json, quiet_noise.py, quiet_hours.csv,
                             disturbances.py, noise_test.py, make_dataset.py,
                             train_forecast.py, evaluate.py, target_parity.py, latency.py,
                             recovery.py, unchanged.py, status_states.py, evidence.py (exist)
    tests/                   pytest (exists): replay files, converter, the trigger on the
                             committed recordings, Python and C parity, the exporter, the
                             false trigger test, the dataset, the fit, the evaluation's
                             measures, actiond's lines in the host replay, the evidence checks
  data/                      LICENSE (CC BY-SA 4.0) and replay/: the M7 replay files, quiet/
                             and synthetic/ (exist); raw downloads and cache/ stay untracked
  dashboard/                 index.html, headstart.mjs (its logic), bridge.py, fonts/ (Archivo,
                             SIL OFL 1.1) and tests/ (exist)
  image/                     build-image.sh, the mkqnximage snippets definitions.zz.custom and
                             post_start.custom, and run_demo, which runs on the guest (exist)
  scripts/                   setup-mac.sh, container.sh and container/Dockerfile,
                             install-sdp.sh, build.sh, boot.sh, check-replay.sh,
                             check-recovery.sh, check-status.sh, check-clean-build.sh,
                             check-codelab.sh and evidence.sh; clean-container.sh, which
                             check-clean-build.sh and check-codelab.sh source, and
                             replay-file.sh, which check-replay.sh and evidence.sh source (exist)
  tests/                     host tests (exist): check.h, noise.h, fixtures/tiny.hsr and one
                             test_*.c per C module
  docs/
    spec.md, adr/, research/ this spec, the decisions, the research notes (exist)
    results.md               the evaluation's results, written by model/evaluate.py (exists)
    codelab/                 the tutorial (exists)
    evidence/                the evidence run's event log for each recording, rerun/ for the
                             earthquakes' second run, and checks/, each check's summary (exists)
  video/                     the demo video's tools (exist): session.py films it live on QNX,
                             with capture.mjs (Playwright, package.json and package-lock.json);
                             claims.py, voice.py, score.py, stills.py, mix.py, render.py,
                             finish.sh and qa_words.py make and check it, from script.json,
                             edit.py, cards/ and fonts/ (JetBrains Mono, SIL OFL 1.1), in the
                             Python environment requirements.txt pins; the video itself stays
                             out of the repo
  .github/workflows/ci.yml   host, model and dashboard tests on every push, and the README's
                             evidence section against the logs (exists)
```

Build and run, as the README will state them:

| Step | Where | Command |
|---|---|---|
| One-time setup | Mac | `scripts/setup-mac.sh` |
| Host tests | Mac or Linux | `make test` |
| Model tests | Mac | `uv run pytest` |
| Fetch and prepare data | Mac | `uv run python -I model/fetch_data.py`, then `pick_p.py` and `convert.py` the same way |
| Train and export the forecast | Mac | `uv run python -I model/make_dataset.py`, then `train_forecast.py`, `export_c.py` and `evaluate.py` |
| Build binaries and the image | Mac; runs in the `qnx-build` container | `scripts/build.sh`: `make ARCH=x86_64`, `make ARCH=aarch64le`, then `image/build-image.sh` runs `mkqnximage` in `build/image/x86_64` |
| Boot | Mac | `scripts/boot.sh`: QEMU with the console on the terminal and the event log written to `build/qemu/events.log`; `--check` boots headless and checks the boot, and `--run <command>` boots headless and types a command at the guest's shell |
| Run the demo | Guest console | `run_demo <recording>...`: a reset, then a replay, for each recording |
| Check a replay on the target | Mac | `scripts/check-replay.sh [recording...]`: replays them on the guest in one boot, compares the event log with the host replay, and checks the decision latency, slog2 and the servers' priorities; `--fault` replays a test file with a sample that is not finite |
| Check recovery on the target | Mac | `scripts/check-recovery.sh [process...]`: replays 2018 device 006 once per process, killing it during the replay, checks that nothing was lost (check 6), and saves its summary in `docs/evidence/checks/` |
| Check a clean build | Mac | `scripts/check-clean-build.sh`: clones the repo and builds it from the README in a new container (check 8) |
| Check the codelab | Mac | `scripts/check-codelab.sh`: follows `docs/codelab` from an empty folder, typing its commands into `scripts/container.sh shell` in a new container and into QEMU's console, checks the console lines the page shows, and saves its summary in `docs/evidence/checks/` |
| Check statusd on the target | Mac | `scripts/check-status.sh`: replays 2018 device 006 with statusd idle (twice), kept busy (twice) and hung through the firings, checks with `model/unchanged.py` that the trusted path's timing stays within 5 ms of the idle runs', checks every status state read, and checks both resets with a replay after each |
| Evidence run | Mac | `scripts/evidence.sh [recording...]`: replays each recording in its own boot, saves its event log to `docs/evidence/`, then checks with `model/evidence.py` that every recording has a log and that checks 1, 2, 3 and 5 pass, and saves the summary in `docs/evidence/checks/`; `--rerun` replays the earthquakes again into `docs/evidence/rerun/`, which the checks compare with the first run, and `--check` only checks. `python3 -I model/evidence.py --readme` writes the results into the README |

Deployment decisions:

- Binaries, `run_demo` and the replay files are built into the image with mkqnximage, with one test file for the sensor-fault check: the test fixture with a sample that is not finite. Nothing is copied in after boot.
- The serial console is the primary channel, and SSH is not required. Any QEMU port forward binds to 127.0.0.1, because the development image has default passwords.
- The demo runs as root, because statusd's resource manager needs the path-space ability.

Conventions:

- C11. Host builds add `-Wpedantic` and the address and undefined-behaviour sanitizers. QNX builds use `-std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2`.
- The README names the QNX version with its patch level (SDP 8.0.x), the target (QEMU x86_64, with aarch64le cross-compiled) and the toolchain (qcc, GCC 12.2).
- Generated headers are committed. Until the first export, a stub with the same symbols keeps the build working.
- CI runs the host, model and dashboard tests. The QNX build needs the licensed SDP, so it runs on the Mac.
- No commit, pull request or project file credits an AI tool as author or contributor.

## Mac setup

QNX no longer offers its host tools (qcc and mkqnximage) or Software Center for macOS, so the Mac installs the SDP and builds inside an Ubuntu Docker container and boots the result with QEMU from Homebrew. `scripts/setup-mac.sh` walks through the one-time steps below. They follow the [resource manager codelab](https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab) (commit `d13f0fbda9b6`), which installs the SDP headless in a container, and adapt the [QNX guide for macOS](https://qnx.software/en/blog/2026/how-to-use-macos-to-develop-for-qnx), whose Software Center for macOS and docker-mac image are no longer usable (checked Dec 1, 2026).

Install, in this order:

1. **License.** Create a myQNX account and get the free noncommercial QNX 8.0 license at [qnx.com/getqnx](https://www.qnx.com/getqnx). Confirm it shows in the QNX License Manager.
2. **Docker Desktop.** Install it and confirm the Hello World example runs.
3. **QEMU.** `brew install qemu`.
4. **Build container.** Run `scripts/container.sh`. It builds an Ubuntu 24.04 image from `scripts/container/Dockerfile` and starts a container named `qnx-build` with the Mac's home folder mounted at the same `/home/<you>` path, so the tools find the SDP, the licence in `~/.qnx` and the repo. The image follows QNX's [docker-mac](https://gitlab.com/qnx/projects/docker-mac) scripts, whose Ubuntu 20.04 image SDP 8.0 no longer supports and which no longer builds (its Python 3.11 package source dropped 20.04; checked Dec 1, 2026). `scripts/container.sh run <command>` runs a command in it with the SDP environment set, in the repo or, with `run --in <folder>`, in another folder under the home folder, and `scripts/container.sh shell [folder]` opens an interactive shell there; both start the container if it is stopped.
5. **QNX Software Center for Linux.** From myQNX, download QNX Software Center for Linux Hosts (`qnx-setup-*-linux.run`) to a folder under your home. myQNX no longer offers a macOS version.
6. **The SDP.** Run `scripts/install-sdp.sh <installer>` in a terminal. In the container, it unpacks Software Center without running it, fetches the licence deployed to your myQNX account, activates it, and installs QNX SDP 8.0 with its Linux host tools into `~/qnx800` (3.6 GB; about an hour under emulation). It asks for your myQNX email and password, which go only to QNX's installer.
7. **Check.** `scripts/build.sh`, then `scripts/boot.sh --check`: QNX boots and two processes exchange a message.
8. **VS Code (optional).** Visual Studio Code with the QNX Toolkit extension.

The container sees the Mac's home folder at `/home/<you>`, so the repo must live under the home folder, and paths inside the container start with `/home/<you>`. `setup-mac.sh` records the SDP path and the container name in a local `.env` file.

Daily loop:

| Step | Where | Command |
|---|---|---|
| Build | Mac | `scripts/build.sh`, which compiles in the container and builds the image |
| Boot | Mac | `scripts/boot.sh` |
| Run | Guest console | `run_demo <recording>...` |

`scripts/boot.sh` starts from the codelab's QEMU command, which runs with no network, and adds a second serial port for the event log. The guest needs no network: the console and the event log are serial ports, so nothing is forwarded. The stock image starts its serial driver with no ports named, and under QEMU the second port then sends only one byte, so `image/definitions.zz.custom` names both ports and their interrupts.

Known issues:

- On Apple silicon the container emulates an x86 host, so builds are slower than on Linux.
- The x86_64 guest is also emulated on Apple silicon, by QEMU's software emulator (TCG). Do not quote its timing as hardware numbers.
- The guest has one CPU (`QEMU_CPUS`, 1 by default). With one CPU, QNX's priorities alone decide what runs, which is what the trusted path relies on: with statusd hammered by reads, every action fired within 3 ms. With two emulated CPUs on a busy Mac, a busy low-priority process on the second CPU added tens of milliseconds (decided on Dec 5, 2026).
- A Mac that sleeps stops the guest, and on wake the guest's clock jumps forward by the time asleep, so every sample left in a replay falls due at once (seen on Dec 5, 2026, on a Mac set to sleep after a minute idle). `scripts/boot.sh` keeps the Mac awake while the guest runs (`caffeinate -i -s`: no idle sleep, and on mains power no system sleep, so a Mac left alone does not drop back to sleep between its maintenance wakes); on battery, or with the lid closed, it can still sleep. `model/latency.py` reports a replay that fell behind, from its END line's lag.
- QEMU cannot keep booting mkqnximage's `disk-qemu.vmdk`. That file only describes the disk, the flat file `disk-qemu`, and has no `CID` line, so each boot that writes to the disk makes QEMU add a `parentCID` line to the 512-byte description, until the line naming `disk-qemu` no longer fits and QEMU refuses the disk ("no extent lines present"). It stopped the evidence run on Dec 5, 2026, after about 20 boots; with `qemu-io`, the 20th open that writes fails. `scripts/boot.sh` and the codelab boot `disk-qemu` raw instead.
- Some Macs flag Docker components as malware. The workaround is in [issue 7520 of the docker/for-mac repo](https://github.com/docker/for-mac/issues/7520).

Fallback: the codelab's headless route is now the main route. If the container route fails, the last resort is an Ubuntu x86 machine in the cloud. [One entrant](https://github.com/DrAhmed7887/hack-qnx) ran QNX 8.0 under QEMU in a GitHub Codespace, though how they installed the SDP there is not published.

## Team and five day plan

The work splits into three tracks. With two people, merge Model and Experience. Alone, build the safe version first.

The **safe version** is the smallest Headstart that must run end to end by the Wednesday gate: sensord, detectd (trigger, measured shaking and the forecast from the committed header), actiond (policy, latch store, event lines), the supervisor and the reset command, booted in QEMU x86_64. Its pass condition: replaying the 2018 M7.2 recording from device 006 writes trigger, forecast and action lines to the event log, and killing actiond during that replay loses no latch.

| Track | Owns |
|---|---|
| Target | C processes, message passing, resource manager, image and boot |
| Model | Data, forecast, export to C, evaluation |
| Experience | Dashboard, codelab, video, README |

| Day | Target | Model | Experience | Done when |
|---|---|---|---|---|
| Sun Nov 29 | License, Docker, QEMU, SDP download | Python environment, data research | Repo with LICENSE, spec review | `make test` passes |
| Mon Nov 30 | QNX boots in QEMU; two processes exchange a message | Download the M7 recordings, P-wave picks, converter | Dashboard skeleton on a sample event log | A message round trip prints on the guest console |
| Tue Dec 1 | sensord, detectd (trigger, measured shaking), actiond, with the event log on the serial port | Fit the forecast, export the header, Python and C parity test | Dashboard reads the event log from QEMU | A replay of 2018 device 006 logs the trigger and the override's actions |
| Wed Dec 2 | Forecast in detectd, supervisor, latch store, reset command, recovery test. Safe version done | Moderate earthquakes, quiet noise hours, disturbances, false trigger test | Start the codelab from working code | The safe version's pass condition |
| Thu Dec 3 | statusd, aarch64le cross-compile, then stretch items | `evaluate.py` results per earthquake; the advisor if the stretch is on | Finish the codelab, draft the video script | Checks 1 to 6, 8 and 9 pass |
| Fri Dec 4 | Freeze code by noon, evidence run over every recording | Results table for the README | Record the video, write the README, submit | Submission sent |

Rules:

1. Wednesday at 9 pm is a hard gate. If the safe version does not meet its pass condition, the stretch items are dropped for good: modeld and its network, the CPU budget and the aarch64 boot.
2. Every extra has a fallback. If the dashboard is not ready, the video shows the event log in the terminal.
3. Nothing new after Friday noon. The afternoon is for the video and the submission.
4. Everyone helps on Monday until two processes exchange a message on QNX.

The official deadline is Dec 15, so Dec 5 to Dec 14 is buffer for fixes, not for new features.

## Testing and acceptance criteria

Headstart is done when checks 1 to 6, 8 and 9 pass and their output is saved in docs/evidence. Check 7 applies only if the advisor stretch lands. Checks 1 to 3, 5 and 6 run on QNX 8.0 in QEMU; check 4 runs on the Mac, check 8 in a clean container and check 9 in GitHub Actions.

| # | Check | How it is tested | Pass condition |
|---|---|---|---|
| 1 | Every recording that reaches the strong level triggers before strong shaking arrives | Evidence run over the M7 earthquakes | All 7 such recordings trigger and confirm before their first strong sample; the detection rate (a confirmed trigger within 2 s of a clear P-wave pick) and the time to detection are reported |
| 2 | No quiet noise, door slam or footsteps starts an Event, and no disturbance fires an action | Evidence run over at least 10 device-hours of quiet noise and every disturbance | Zero confirmed triggers on quiet noise, door slams and footsteps, and zero actions on every disturbance; the trucks' confirmed triggers (a known limit) and all withdrawn triggers are counted and reported |
| 3 | Decisions are fast | `mono_ns` in the event log, read by `model/latency.py`: from the sample that fired each action being due to the action's line, with the due time taken early (the REPLAY line's `start_ns` plus the sample's replay time, less the half millisecond that time is rounded to), so each latency is an upper bound | Under 100 ms from a completed feature window, or a sample above a measured trip level, to the action's line |
| 4 | The forecast range is reported honestly | `model/evaluate.py`, leaving one earthquake out at a time | Coverage of the 80% range reported per earthquake; no pass threshold |
| 5 | The gas valve never closes on weak shaking | Event log over every replayed recording | No gas line on any recording whose peak shaking stays below the strong level |
| 6 | Killing any one process except the supervisor during a replay loses nothing | Kill each process in turn during the 2018 device 006 replay: `scripts/check-recovery.sh` replays it four times, killing actiond, detectd, sensord or statusd in each after the alarm fires and before strong shaking arrives, and `model/recovery.py` checks each event log against the host replay, and that nothing else restarted | Every action that fires in an uninterrupted replay still fires, none fires twice, and the process is back within 1 s |
| 7 | The advisor cannot slow the trusted path (stretch) | Replays with modeld running, killed, and starved by a CPU hog at its priority on one CPU | The trusted path's event lines match a replay without modeld |
| 8 | A fresh checkout builds from the README | Clean clone in a new container: `scripts/check-clean-build.sh`, which builds a new image from scratch, follows the README and saves its summary in `docs/evidence/checks/` | x86_64 binaries and image build, and aarch64le binaries cross-compile |
| 9 | Host, model and dashboard tests pass | GitHub Actions | Green on the submitted commit |

Test layers:

- **Host tests.** The trigger, the policy, the features and the forecast are plain C functions, compiled natively with sanitizers and tested against known inputs (`make test`).
- **Model tests.** Python checks that the split is by earthquake, and that the C features and forecast match Python on the same recordings within a relative tolerance of 1e-4 (`uv run pytest`, which also runs the dashboard bridge's tests).
- **Dashboard tests.** The page's logic, from event lines to what each panel shows, on a real event log (`node --test dashboard/tests/headstart.test.mjs`).
- **Target tests.** Evidence runs on QNX, with one event log per recording.
- **Fault tests.** A sample that is not finite (`scripts/check-replay.sh --fault`), process kills during a replay and, with the stretch, CPU starvation of modeld.

Honesty rules for the results: report misses and false triggers, state that timing comes from an emulator, keep synthetic recordings out of the rates, and report strong-shaking results per earthquake, since only 13 recordings from 8 earthquakes reach the strong level, 7 of them from the three M7 earthquakes.

## Deliverables and submission checklist

Everything Devpost asks for, plus what the bonus prizes need.

Repo:

- [x] Public GitHub repo with all source, assets and build files
- [x] Apache 2.0 LICENSE at the root, detected in the About section
- [x] README: what it is, build and run steps, QNX version, target, toolchain
- [x] README: QNX evidence table with file and function names
- [x] README: results table and the research demo disclaimer
- [x] `data/` LICENSE (CC BY-SA 4.0) with credit to Grillo and OpenEEW and a note of the changes, and a README line saying `data/` is not Apache 2.0
- [x] docs/evidence with the event log of every recording in the evidence run
- [x] Host and model tests passing in CI

Video:

- [x] Under three minutes (the script below runs to 2:50; the video runs 2:46)
- [x] Shows Headstart running on QNX 8.0 in QEMU
- [x] Covers the earthquake replay, the noise replay and one crash recovery
- [x] No third party logos, no copyrighted music
- [ ] Public on YouTube, link on the submission form

Devpost form:

- [ ] Category set to Robotics & Medical
- [ ] Text description of features and functionality, in English
- [ ] Explanation of how the project uses QNX, with files and functions
- [ ] Repo link
- [ ] Codelab URL for the tutorial bonus
- [ ] Team members added and the Representative named

Codelab:

- [x] Title: build a supervised message passing pipeline on QNX 8.0
- [x] Starts from an empty folder and ends with two message passing processes and a supervisor that restarts either one
- [x] Every step tested on a clean setup
- [x] Written during the submission period

Video script, under three minutes:

| Time | Shot |
|---|---|
| 0:00 to 0:20 | The problem: seconds between the P wave and strong shaking |
| 0:20 to 1:15 | Replay of a real earthquake, actions firing, seconds gained |
| 1:15 to 1:35 | Replay of quiet noise and the synthetic truck: no action fires |
| 1:35 to 2:05 | Kill actiond mid event, the supervisor restarts it, no action is lost or repeated |
| 2:05 to 2:35 | Why QNX: fixed priorities on fixed-priority channels, the latch store in shared memory, /dev/headstart |
| 2:35 to 2:50 | Results table, repo link, disclaimer |

## Risks and fallbacks

The biggest risk was the Mac toolchain. It was retired on Dec 4, when the image first built and booted on the Mac. Each risk below has a mitigation.

| Risk | Impact | Mitigation |
|---|---|---|
| QNX does not build or boot on the Mac | Whole schedule slides | Retired on Dec 4: the Ubuntu 24.04 container installs the SDP headless and builds the image, and QEMU boots it. The fallback was a cloud Ubuntu machine |
| The QNX license or the SDP download is slow | Lost setup time | Request the license and start the download on Sunday night |
| Early forecasts are wide (about a factor of 4 at 0.5 s) | The alarm fires on some weak shaking | Thresholds stay fixed, and the README reports each action's outcomes |
| Only 7 recordings from 3 earthquakes reach strong shaking | Strong-shaking results are case studies, not rates | Report per earthquake, and train on moderate earthquakes too |
| SCHED_SPORADIC misbehaves on QNX 8.0 (stretch) | No CPU budget | Run modeld at a fixed low priority |
| The aarch64le cross-compile fails | One architecture | Ship x86_64 and say so in the README |
| The dashboard is not ready | Weaker video | Show the event log in the terminal |
| A similar entry appears before the deadline | Less novelty | Lead with the per-action probability thresholds |
| Judges see earthquake warning as outside the category | Lower fit score | State the timing and reliability case in the first lines of the README |

Limits to state in the README:

- A site near the hypocentre gets no warning before the S wave: about 4 km away for the first feature window, and about 8 km more for each further second of window and latency.
- Headstart does not estimate an earthquake's location or magnitude.
- Timing was measured in an emulator.
- The QEMU image is QNX's development image with default passwords, so any port forward binds to 127.0.0.1.
- The reset command stands in for a physical reset; a live building needs a reset policy.
- The gas valve's measured trip level (0.15 g) is an unverified choice, informed by certified-valve standards.
- This is research software and must not be relied on to protect people.

## Open questions

Three things this spec cannot answer yet:

1. How many people are on the team, and who owns each track?
2. Who is the Devpost Representative?
3. Is the name Headstart final? Check that it is free on GitHub and not a trademark in this field.

Answered since the first draft:
- The Mac is Apple silicon, so both QNX guests run under QEMU's software emulator.
- The OpenEEW data are CC BY-SA 4.0 (see Data).
- The strong level is 0.085 g ([ADR-0002](adr/0002-strong-level-and-measured-trip-levels.md)).

## Sources

- [QNX Global Hackathon page](https://qnx.devpost.com/)
- [QNX Global Hackathon official rules](https://qnx.devpost.com/rules)
- [How to use macOS to develop for QNX](https://qnx.software/en/blog/2026/how-to-use-macos-to-develop-for-qnx)
- [QNX SDP 8.0 Quickstart Guide, installation](https://qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.quickstart/topic/install_host.html)
- [QNX Everywhere getting started](https://www.qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.qdd/topic/getting_started.html)
- [mkqnximage reference](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkqnximage.html)
- [docker-mac build container](https://gitlab.com/qnx/projects/docker-mac)
- [Resource manager codelab built and booted from a Mac](https://github.com/DesignMaster-Solutions/qnx8-resmgr-codelab), commit `d13f0fbda9b6`
- [hack-qnx: QNX 8.0 under QEMU in a GitHub Codespace](https://github.com/DrAhmed7887/hack-qnx)
- [OpenEEW project](https://github.com/openeew/openeew)
- [OpenEEW on the Registry of Open Data on AWS](https://registry.opendata.aws/grillo-openeew/)
- Research notes with full citations: [QNX 8.0 platform](research/qnx-8-platform.md), [OpenEEW data](research/openeew-data.md), [EEW parameters](research/eew-parameters.md)
- Design decisions: [docs/adr/](adr/)
