# Headstart

Headstart is an earthquake early warning controller for one building: it detects an earthquake's first wave on a local sensor and fires protective actions before strong shaking arrives.

## Earthquakes and recordings

**Earthquake**:
A catalogued seismic event, identified by its origin time and epicentre.
_Avoid_: event, quake (when the catalogued event is meant)

**Recording**:
The three-axis acceleration that one sensor captured around one **Earthquake**, or during a stretch of **Quiet noise**.
_Avoid_: trace, record, waveform file

**Replay**:
Playing one **Recording** through Headstart as if it were a live sensor, at the pace it was recorded.
_Avoid_: simulation, playback

**Replay file**:
The file that holds one **Recording** as sensord plays it: every sample as recorded, each at its own time.
_Avoid_: replay (for the file), recording file

**Quiet noise**:
A **Recording** with no catalogued **Earthquake** in it, used to count false **Triggers**.
_Avoid_: background, idle data

**Disturbance**:
A synthetic non-earthquake signal, such as a passing truck or a door slam, always labelled synthetic.
_Avoid_: bump, noise event

**Held-out earthquake**:
An **Earthquake** whose **Recordings** are kept out of training while they are used to judge the **Forecast**.
_Avoid_: test event

## Shaking

**Measured shaking**:
The larger of the two horizontal accelerations at a sample, after each axis's resting offset is removed.
_Avoid_: PGA (for a single sample), acceleration

**Resting offset**:
What an axis reads when nothing shakes it; **Measured shaking** is the reading less this offset.
_Avoid_: bias, baseline, DC

**Peak shaking**:
The largest **Measured shaking** in a **Recording**: the quantity the **Forecast** predicts.
_Avoid_: PGA, the truth, true peak

**Strong level**:
The **Measured shaking** at which shaking counts as strong: the lower edge of intensity VI.
_Avoid_: threshold, strong shaking level

**Strong shaking**:
**Measured shaking** at or above the **Strong level**.
_Avoid_: damaging shaking, S wave (the S wave can arrive without it)

## Detection and forecast

**Trigger**:
The moment Headstart decides that a P wave has arrived; once it passes **Confirmation**, it starts an **Event** at that moment.
_Avoid_: detection, onset, pick

**Confirmation**:
The half second after a **Trigger** during which the shaking must keep going for the **Trigger** to stand.
_Avoid_: verification, validation

**Withdrawn trigger**:
A **Trigger** whose shaking died away during **Confirmation**, such as a door slam's: it starts no **Event**, and the trigger re-arms itself once the signal settles.
_Avoid_: false alarm (no **Action** is involved)

**P-wave pick**:
An estimate of the P-wave arrival made independently of the **Trigger**, used only to measure how quickly the **Trigger** fires.
_Avoid_: trigger, onset

**Feature window**:
A fixed span of samples starting at the **Trigger** (0.5, 1, 2 or 3 seconds long) from which one **Forecast** is made.
_Avoid_: horizon, time horizon

**Forecast**:
The predicted **Peak shaking** at the site, a median with a spread, made when a **Feature window** completes.
_Avoid_: prediction, estimate, opinion

**Strong-shaking probability**:
The probability, from the latest **Forecast**, that **Peak shaking** reaches the **Strong level**.
_Avoid_: confidence, confidence level, p (in prose)

**Advisor**:
An optional process that can add an earthquake-versus-noise opinion; the **Trusted path** never waits for it.
_Avoid_: the AI, the model

## Actions

**Action**:
One of the four protective responses: sound the alarm, recall the elevator, unlock the exits, close the gas valve.
_Avoid_: output, command, actuator

**Probability threshold**:
The **Strong-shaking probability** at which an **Action** fires; it rises with the cost of a false alarm.
_Avoid_: confidence threshold, trigger level

**Measured trip level**:
The **Measured shaking** at which an **Action** fires without waiting for a **Forecast**.
_Avoid_: fail-safe level

**Measured-shaking override**:
The rule that fires an **Action** once **Measured shaking** reaches its **Measured trip level**.
_Avoid_: fail-safe, fail-safe path

**Latch**:
The record that an **Action** has fired; it holds until the next **Reset**.
_Avoid_: flag, state

**Event**:
The span from a confirmed **Trigger** to the next **Reset**, during which **Latches** hold.
_Avoid_: episode, incident, earthquake

**Reset**:
The command that clears every **Latch** and re-arms the **Trigger**, ending the **Event**.
_Avoid_: re-arm, quiet reset, manual relight

**Seconds gained**:
The time from an **Action** firing to **Strong shaking** arriving at the site.
_Avoid_: lead time, warning time

## System

**Trusted path**:
The processes that turn samples into **Actions**; they never wait on the dashboard, the status file or the **Advisor**.
_Avoid_: trigger path, critical path

**Event log**:
The time-ordered lines recording each **Replay**, **Trigger**, **Forecast**, **Action**, restart and **Reset**: the evidence that the acceptance checks read.
_Avoid_: console timeline, event stream
