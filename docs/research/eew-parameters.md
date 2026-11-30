# EEW parameters for Headstart

Research notes for Headstart, a single-building, single-sensor (onsite) earthquake early warning controller that replays OpenEEW accelerometer records. Compiled 2026-11-29 from papers, USGS, JMA and MLIT documents, standards bodies and source code. Every claim carries a source key in brackets. Full citations, URLs and sections are in [Sources](#sources).

**Evidence labels.** A claim without a label comes from the cited primary source.

- **SECONDARY**: taken from a description of the source (another paper, a vendor page, a patent quoting a standard, a search-index snippet), not from the source itself.
- **UNVERIFIED**: no primary source found. It is engineering judgement or rests on a single non-authoritative mention.
- **DERIVED**: arithmetic on cited inputs, with the formula given.

**Conventions.**

- `log` is log10.
- 1 g = 980.665 cm/s². The USGS ShakeMap code uses 981; the difference is 0.03 %. 1 gal = 1 cm/s².
- "PGA" is peak horizontal acceleration, the larger of the two horizontal components, as on USGS ShakeMaps [SM-TG].
- An integer intensity N spans N − 0.5 ≤ MMI < N + 0.5. USGS rounds instrumental intensity so that "values between 5.50 and 6.49 round to intensity VI" [TriNet-web], and ShakeAlert draws its "MMI 4" alert polygon at median MMI 3.5 [OFR21, Table 1].

## Recommended defaults

| Parameter | Default | Source |
|---|---|---|
| Strong-shaking level S | **PGA ≥ 0.085 g (83 cm/s²)** | Lower edge of MMI VI "Strong" in Worden et al. (2012), the conversion ShakeMap and ShakeAlert use [Worden12; SM-code; OFR21] |
| Owner range for S | 0.045 g (MMI V edge) to 0.158 g (MMI VII edge) | Worden 2012 bin edges, DERIVED (§1.1) |
| Measured PGA for the fail-safe | Larger horizontal component, mean removed, sensor at the foundation or ground floor | ShakeMap peak convention [SM-TG]; Japan's elevator rule measures at the building foundation [MLIT1536] |
| Trigger axis | The device's `vertical_axis` from `devices.jsonl`, which is `x` in all 50 metadata rows (Mexico, Chile, Costa Rica). ESP32 boards (12-hex-digit IDs, including every Puerto Rico device) have no metadata row; OpenEEW's own detector code takes `y` as vertical for them | OpenEEW data README and metadata [OEEW-data]; `vert_chan = "y"` [OEEW-seis] |
| Trigger pre-filter | Remove the mean; causal 2-pole Butterworth band-pass 0.5–10 Hz | UNVERIFIED corners. NMSOP says accelerometers need protection from high-frequency man-made noise [NMSOP §5.1] |
| Characteristic function | Mean absolute amplitude in each window | NMSOP Fig. 1; OpenEEW firmware [NMSOP; OEEW-fw] |
| STA / LTA | **0.5 s / 10 s** | ElarmS STA 0.5 s [Wurman07]; OpenEEW firmware LTA ≈ 10.2 s [OEEW-fw]; short LTA where man-made noise changes quickly [NMSOP §4.2] |
| Trigger ratio | **4** (raise toward 8 in a noisy building) | NMSOP starting value; OpenEEW firmware default 4.0 [NMSOP §4.4; OEEW-fw] |
| Detrigger ratio | 2 | NMSOP gives 2–3 [NMSOP §4.5] |
| Trigger confirmation | Signal range 0.1–0.2 s after the trigger above the noise floor (≥ 0.2 s duration); ratio stays ≥ 2 through the first 0.5 s | ElarmS-3 range check [Chung19]; persistence rule UNVERIFIED |
| Feature processing | Remove the pre-event mean; integrate to velocity and displacement; causal Butterworth high-pass 0.075 Hz, 2 poles | [Wu07; WuK08; Colombelli12] |
| Feature windows | 0.5, 1, 2 and 3 s after the trigger, recomputed as samples arrive | 3 s is standard; 2 s captures most of the gain [Wu07; WangZhao21] |
| Cross-check rule | Pd ≥ 0.35 cm or PGA ≥ 80 gal | P-Alert onsite warning rule [WuMittal21] |
| Forecast distribution | log10 PGA ~ Normal(log10 P50, σ) | Log-normal is the standard ground-motion assumption [JayaramBaker08; Minson19] |
| σ from quantiles | (log10 P90 − log10 P10) / 2.563 | ±1.2816 standard-normal quantiles, DERIVED |
| Fallback σ | 0.33 (log10) | Pd→PGV scatter 0.326 [WuK08]; ground-motion models ≈ factor of 2 = 0.30 [Minson19] |
| Implied median trip levels (σ 0.33, S 0.085 g) | Alarm 0.057 g, elevator 0.085 g, exit unlock 0.126 g, gas 0.224 g | DERIVED (§5.4) |
| S − P time | 0.125 s per km of hypocentral distance (≈ 8 km per second) | IASP91 upper crust, DERIVED [IASP91] |
| No-warning radius | ≈ 8 km × (feature window + latency, in seconds) | DERIVED (§6.2) |

## 1. What PGA counts as "strong shaking"

Boundaries for the three intensities that matter most (ranges DERIVED as in §1.1 and §1.2):

| MMI | Worden 2012, g | Worden 2012, cm/s² | Wald 1999 legend, g | Wald 1999 legend, cm/s² |
|---|---|---|---|---|
| V (moderate) | 0.045–0.085 | 44.5–83.0 | 0.039–0.092 | 38–90 |
| VI (strong) | 0.085–0.158 | 83.0–154.6 | 0.092–0.18 | 90–177 |
| VII (very strong) | 0.158–0.294 | 154.6–288.0 | 0.18–0.34 | 177–333 |

### 1.1 Worden et al. (2012), the conversion USGS uses now

Worden et al. (2012) fitted a bilinear relation between MMI and peak motion in California [Worden12]. The paper is paywalled and was not read. The coefficients below are copied from USGS's ShakeMap implementation [SM-code]. Inverting them reproduces the central values printed on current USGS ShakeMap legends exactly (for example MMI 6 → 113.3 cm/s² = 11.5 %g) [USGS-legend], which cross-checks the transcription.

`MMI = c1 + c2·log(Y)` when `log(Y) ≤ t1`, and `MMI = c3 + c4·log(Y)` above. PGA is in cm/s², PGV in cm/s.

| Motion | c1 | c2 | c3 | c4 | t1 (log Y) | t2 (MMI) | σ of MMI given Y | σ of log Y given MMI |
|---|---|---|---|---|---|---|---|---|
| PGA | 1.78 | 1.55 | −1.60 | 3.70 | 1.57 | 4.22 | 0.66 | 0.35 |
| PGV | 3.78 | 1.47 | 2.89 | 3.16 | 0.53 | 4.56 | 0.63 | 0.38 |

Two notes on the implementation [SM-code]:

- Below MMI 2 the code uses a third segment (PGA: 1.71 + 2.08 log PGA). It does not matter here.
- Optional magnitude and distance terms exist: `+ c5 + c6·log D + c7·M`, with PGA values −0.91, 1.02 and −0.17, D clipped to 10–300 km and M to 3.0–7.3. The legend values match the form without them.

PGA per intensity. Ranges are DERIVED from the inverse at N ± 0.5; legend centres are as printed on ShakeMaps [USGS-legend]:

| MMI | Shaking / damage words | PGA range, g | PGA range, cm/s² | Legend centre | PGV range, cm/s |
|---|---|---|---|---|---|
| IV | Light / none | 0.013–0.045 | 12.9–44.5 | 2.76 %g | 0.64–3.09 |
| **V** | Moderate / very light | **0.045–0.085** | **44.5–83.0** | 6.2 %g | 3.09–6.70 |
| **VI** | **Strong** / light | **0.085–0.158** | **83.0–154.6** | 11.5 %g | 6.70–13.9 |
| **VII** | Very strong / moderate | **0.158–0.294** | **154.6–288.0** | 21.5 %g | 13.9–28.8 |
| VIII | Severe / moderate-heavy | 0.294–0.547 | 288.0–536.7 | 40.1 %g | 28.8–59.6 |

USGS publishes the same edges for ShakeAlert: its MMI 3, 4 and 5 alert polygons sit at 2.9, 12.8 and 44.5 cm/s² (0.003, 0.013 and 0.045 g) [OFR21, Table 1].

### 1.2 Wald et al. (1999), the older legend

Equations, with PGA in cm/s² and PGV in cm/s [Wald99, via SM-2005 §2.5.1 and SM-code]:

- MMI = 3.66 log PGA − 1.66 (σ = 1.08 MMI), fitted for V ≤ MMI ≤ VIII.
- MMI = 2.20 log PGA + 1.00 below V. It was imposed from small southern-California events, with the felt threshold at about 1–2 cm/s².
- MMI = 3.47 log PGV + 2.35 (σ = 0.98) for V ≤ MMI ≤ IX, and MMI = 2.10 log PGV + 3.40 below V.
- ShakeMap used PGA below V, PGV from VII up, and a linear blend in between [SM-2005].

Legend printed under ShakeMaps until about 2010 (archived USGS page, snapshot of 2010-11-05) [Wald-legend]:

| MMI | I | II–III | IV | V | VI | VII | VIII | IX | X+ |
|---|---|---|---|---|---|---|---|---|---|
| Shaking | Not felt | Weak | Light | Moderate | Strong | Very strong | Severe | Violent | Extreme |
| Damage | none | none | none | Very light | Light | Moderate | Moderate/Heavy | Heavy | Very Heavy |
| PGA, %g | < 0.17 | 0.17–1.4 | 1.4–3.9 | 3.9–9.2 | 9.2–18 | 18–34 | 34–65 | 65–124 | > 124 |
| PGV, cm/s | < 0.1 | 0.1–1.1 | 1.1–3.4 | 3.4–8.1 | 8.1–16 | 16–31 | 31–60 | 60–116 | > 116 |

In cm/s² (DERIVED) the ranges are V 38–90, VI 90–177 and VII 177–333. The lower edge of VI is 90 cm/s² here and 83 cm/s² in Worden 2012, 8 % apart. USGS has since replaced the tabulated ranges with "the median motions associated with the intensity on the scale" [SM-UG].

### 1.3 Why MMI VI is the "strong" boundary

- USGS writes that "ShakeMap is not unique in describing intensity VI as corresponding to strong shaking". JMA intensity 4, which it equates to MMI VI, is also described as "strong" [SM-UG].
- Damage starts in the VI–VII range, "usually characterized by brittle-type failures (masonry walls, chimneys, unreinforced masonry, etc.)" [SM-2005 §2.5.1].
- ShakeAlert alerts at weak-to-moderate shaking to maximise warning for places that "will eventually experience strong or worse shaking". USGS evaluates warning times for users "who will experience strong (MMI 6) or worse shaking" [OFR21].

### 1.4 Recommendation and how an owner moves it

**Default S = 0.085 g (83 cm/s²) horizontal PGA: the lower edge of MMI VI "Strong" under the conversion USGS uses today.** It is within 4 % of 80 gal, the level used by P-Alert onsite warnings [WuMittal21], by standard Japanese elevator S-wave sensors [Hitachi-FAQ, SECONDARY] and by the 0.8 m/s² "stop normal travel" clause of MLIT Notice 1536 [MLIT1536].

How a building owner might move it:

- **Lower** it to 0.045 g (MMI V edge) where occupants or contents are fragile. **Raise** it to 0.158 g (MMI VII edge, moderate damage) for a robust modern building or when every action is costly.
- Prefer leaving S as the damage proxy and tuning the per-action probabilities instead. Minson et al. (2019) show the best strategy is to act well below the damage threshold when the action is cheap relative to the damage it prevents. In their example, a user gets an 80 % cost reduction by acting at a 5 % chance of exceeding 20 %g, against 28 % when acting at 50 % [Minson19].
- Measure where the conversion applies. GMICEs and ShakeMap PGA describe free-field horizontal motion, and a sensor on an upper floor reads amplified motion. Mount the sensor at the foundation or ground floor, as Japan's elevator rule does [MLIT1536], or calibrate a floor factor (its size is UNVERIFIED).
- Use the larger horizontal component. OpenEEW's detector reports the 3-component vector sum [OEEW-det], which is always at least the larger horizontal and up to √3 times it (DERIVED).
- Worden 2012 is a California calibration, while OpenEEW records come from Mexico, Chile, Puerto Rico and Costa Rica. No regional conversion was checked.

## 2. Thresholds real systems use for automated actions

### 2.1 ShakeAlert (USGS)

Current delivery thresholds, from the USGS figure "Ways to Get Alerts from the ShakeAlert System" dated 01.2026 [USGS-EEW; SA-thresholds]:

| Channel | Magnitude | Expected intensity |
|---|---|---|
| FEMA Wireless Emergency Alerts (WEA) | ≥ 5.0 | ≥ MMI 4 (light) |
| iOS and Android operating-system alerts | ≥ 4.5 | ≥ MMI 3 (weak) |
| Apps | ≥ 4.5 | ≥ MMI 3 |
| Automated alerts to people (PA systems, sirens, in-house apps) | ≥ 4.0 | ≥ MMI 3 |
| Machine-to-machine (slow or stop trains, open firehouse doors, close water valves) | ≥ 4.0 | ≥ MMI 3 |

The public broadcast channel (WEA) is M5.0 with MMI 4; M4.5 applies to apps and phone operating systems at MMI 3.

- Android uses "more urgent language" where MMI V or more is expected [USGS-EEW].
- PGA equivalents as of spring 2021 [OFR21, Table 1]:
  - WEA: M5.0, MMI 4 polygon, 12.8 cm/s² (0.013 g).
  - Android "be aware": M4.5, MMI 3, 2.9 cm/s² (0.003 g).
  - Android "take action": M4.5, MMI 5, 44.5 cm/s² (0.045 g).
  - MyShake and the City of Los Angeles app: M4.5, MMI 3.
  - QuakeAlertUSA: M4.5, MMI 3, 4 or 5, chosen by the user.

  These PGAs are "the estimated median shaking level at the polygon boundary".
- USGS Circular 1561 (2025) gives the same magnitude floors: WEA 5.0, apps and Android 4.5, automated and machine-to-machine 4.0 [Cir1561, Fig. 1].
- Partners set their own action levels. They "use a variety of alert delivery thresholds, and may not take action for a given earthquake" [SA-thresholds]. ShakeAlert's partner list includes products that "stop elevators at nearest floor" (Early Warning Labs; SkyAlert, which also turns off gas valves), throttle valves and run train control (BART, Metrolink), but it publishes no per-action thresholds [SA-LtO]. Partner thresholds for elevators, gas and trains are therefore UNVERIFIED.
- BART slows trains to 26 mph automatically when the network senses an earthquake above M4.0 nearby or M5.0 farther away [BART16]. It also uses on-track accelerometers set at 0.1 g [StraussAllen16].

### 2.2 Japan

**JMA Earthquake Early Warning** [JMA-EEW]:

- *Warning (警報)* is issued when waves are recorded at two or more stations and the predicted maximum intensity is 5-lower or more, or the long-period ground-motion class is 3 or more (added 2023-02-01). It names the regions expecting 5-lower or more and those expecting 4.
  - Two stations guard against false alarms from lightning near a seismometer.
  - 5-lower is where noticeable damage begins.
  - Intensity-4 regions are included because predictions carry about ±1 intensity of error.
- *Forecast (予報)* is used for equipment control as well as home receivers. It is issued when P or S amplitude at any station reaches 100 gal, or when M ≥ 3.5, intensity ≥ 3 or long-period class ≥ 1 is predicted. A one-station report is cancelled as noise if no second station confirms within a few seconds to about ten seconds.
- Near the focus, "the warning may not be transmitted before strong tremors hit" [JMA-limits]. JMA lists "controlling elevators to avoid danger" among EEW uses [JMA-eew1].

**Elevators (regulation).** MLIT Notice No. 1536 (26 December 2008, in force 28 September 2009), under Article 129-10 of the Building Standard Law Enforcement Order [MLIT1536]:

- The detected acceleration is set at an equivalent of **0.1–3.0 m/s²** (10–300 gal), vertical or horizontal, at the building foundation.
- A moving car must reach the nearest landing within 10 s of detection (30 s in express zones up to 42 m) and open its doors.
- If 0.8 m/s² (0.082 g) or more occurs at the foundation first, or structural deformation may impede travel, the car waits until the hazard ends and then lands within 90 s.
- The sensor sits in the machine room or the hoistway pit. Backup power and an in-car indication are required.

**Elevators (practice, SECONDARY, manufacturer):**

- A standard elevator's P-wave sensor is set at 2.5 gal and its S-wave sensor at 80 gal, "roughly JMA 5-lower or more". Values vary with building height [Hitachi-FAQ].
- With Hitachi's EEW option, the elevator enters controlled operation when the EEW reaches the equivalent of the S-wave "special-low" (特低) setting. No number is published [Hitachi-EEW].

**Household gas meters.** Microcomputer meters shut the gas off automatically at shaking equivalent to intensity 5 or more [JGA]. One utility specifies "200 gal (≈ intensity 5) or more, while gas is in use" [HiroshimaGas; one utility's specification, SECONDARY as an industry norm].

### 2.3 Seismic gas shutoff valves (United States)

- California's Division of the State Architect certifies earthquake-sensitive shutoff valves under Health and Safety Code §§ 19180–19183. Certification requires "compliance with ANSI/ASCE/SEI 25-16" [DSA-ESV].
- ASCE 25-16 is paywalled and was not read [ASCE25]. FM Approvals Class 7431 (December 2023) bases its seismic criteria on ASCE 25-16 and requires that "the devices shall respond to seismic disturbances in accordance with the requirements of ASCE 25-16" [FM7431 §1.2.3, §4.2.1]. Its shake-table test uses horizontal sine motion in four directions, with the non-actuation cases repeated vertically [FM7431 §4.2.2]. As evidence of what ASCE 25-16 itself says, treat it as SECONDARY:

  | Period | Must not actuate within 5 s at | Must actuate within 5 s at |
  |---|---|---|
  | 0.10 s | 0.40 g | — |
  | 0.13 s | — | 0.70 g |
  | 0.20 s | 0.20 g | 0.40 g |
  | 0.40 s | 0.15 g | 0.30 g |
  | 1.00 s | 0.10 g | 0.25 g |

  "Actuation shall occur at any 'g' level greater than" the non-actuation levels as well.
- The superseded ANSI Z21.70-1981, as quoted in a 1986 patent, required actuation within 5 s at 0.3 g with a 0.4 s period. It required no actuation within 5 s at 0.4 g with a 0.1 s period, 0.08 g at 0.4 s or 0.08 g at 1.0 s [Patent4587859, SECONDARY].
- US elevators: ASME A17.1 seismic switches are said to trip near 0.15 g ("seismic activity in the range of F = 0-10 Hz, and causing an acceleration > 0.15g") [PatentEP2902809, UNVERIFIED; the standard was not read].

### 2.4 What this implies for Headstart's four actions

These figures are DERIVED from the numbers in §5.4 with σ = 0.33.

- **Alarm at P = 0.30** fires at a median forecast of 0.057 g (MMI V). That follows practice: ShakeAlert and JMA both alert below "strong" to buy time.
- **Elevator recall at P = 0.50** fires at 0.085 g, matching 80-gal S-wave settings and the 0.8 m/s² clause.
- **Exit unlock at P = 0.70** fires at 0.126 g (mid MMI VI). No standard or published threshold for automated unlocking was found.
- **Gas shutoff at P = 0.90** fires at 0.224 g, close to the ASCE-25-based actuation band (0.25–0.30 g at 0.4–1.0 s periods).

The fail-safe rule conflicts with the gas band. Firing every action when measured PGA reaches S would shut the gas at 0.085 g, below the level where certified valves must stay open (0.10–0.15 g at 0.4–1.0 s periods). An owner who wants behaviour consistent with certified valves could give the gas action its own measured trip of about 0.15 g (an UNVERIFIED choice).

## 3. STA/LTA triggers on accelerometers

### 3.1 Comparison

| System | Input | Pre-filter | STA | LTA | Trigger ratio | Detrigger | Extra checks | Sample rate assumed |
|---|---|---|---|---|---|---|---|---|
| OpenEEW detector, Docker 0.3.0, 2020 [OEEW-det] | Raw acceleration, x, y and z separately | None | 1 s | 11 s (includes the STA) | 3, on mean a² | None | None | The record's `sr` (31.25 or 125 Hz) |
| OpenEEW seismology, 2021 [OEEW-seis] | Demeaned acceleration, x, y and z separately | None (a 0.2 Hz high-pass is commented out) | 1 s, recursive | 8 s, recursive | 3, on a² | None | Noise gate: std of the buffer's first 1 s ≤ 0.08 gal; 60 s lockout | The record's `sr` |
| OpenEEW firmware, 2021 [OEEW-fw] | Acceleration minus its 11 s mean, each axis | Sensor low-pass at 7.8 Hz (31.25 Hz mode) | 32 samples ≈ 1.0 s | 320 samples ≈ 10.2 s | 4.0, on mean abs(a) | — | Starts data streaming only | 31.25 Hz default; 125 Hz option |
| ElarmS [Wurman07] | Vertical velocity | Causal (corner not stated) | 0.5 s | 5 s | 20 | — | Network association | HH and HN channels (FDSN band H: 80–250 samples/s) [FDSN] |
| ElarmS-3 / EPIC [Chung19] | High-passed vertical velocity (acceleration integrated) | High-pass (corner not given) | Same picker | Same | Same | — | Amplitude bounds, 0.2 s range, H/V, teleseism filter | As above |
| NMSOP guidance [NMSOP] | Any | Band-pass away from the site's noise peaks | 0.3–0.5 s local; 1–2 s regional | 60 s to start; shorter for fast-changing noise | 4 quiet site; ≥ 8 noisy | 2–3 | Channel voting | Not tied to a rate |
| P-Alert [WuMittal21] | 3-component MEMS | High-pass in the integration | Not given | Not given | Not given | — | Warn if Pd ≥ 0.35 cm or PGA ≥ 80 gal in 3–4 s | 100 Hz |
| KOS, Korea [Ahn23] | Seismic record | Filter-picker, 0.108 s filter window | — | 10 s | Characteristic function 10.36–20.36 | — | 2 s CNN P-wave check; nearby station | Not stated |
| **Headstart default** | Vertical acceleration | Demean, 0.5–10 Hz | **0.5 s** | **10 s** | **4**, on mean abs(a) | 2 | 0.2 s range and persistence | Windows in seconds × `sr` |

### 3.2 OpenEEW's own detector and firmware

**openeew-detection.** The GitHub repository is gone (HTTP 404 on 2026-11-29). Its README survives in a Wayback snapshot of 2022-12-06 [OEEW-det-README]. The code was recovered from the Docker image `openeew/detector`: tags 0.2.0 and 0.3.0 (0.3.0 is `latest`, built 2020-07-21) carry the same parameters, and their labels point at the repository, revision a4feb153 [OEEW-det].

- `detection.py` sets `long_window = 11`, `short_window = 1` (in seconds, one MQTT message each) and `trigger_level = 3`.
- `trigger.py` runs a classic STA/LTA on squared samples, on x, y and z separately. It has no demeaning, filtering, detrigger or minimum duration.
- In effect, once per second it divides the mean square of the last 1 s by the mean square of the last 11 s, which includes that second, so the ratio cannot exceed 11 (DERIVED from the code). Any axis at 3 or above triggers.
- It then publishes PGA = max √(x² + y² + z²) over the 11 s, and a separate multi-station step declares an earthquake.
- The image reads the archive's 8-field record format directly.

**openeew-seismology.** OpenEEW's later detection code is also gone from GitHub, but Software Heritage archived it (revision 0e9f0cf, 2021-08-17) [OEEW-seis]:

- `params.py` sets `STA_len = 1`, `LTA_len = 8`, `STALTA_thresh = 3`, `max_std = 0.08`, `no_det_win = 60` and `vert_chan = "y"`. The comments call the window lengths "samples", but ObsPy's `Trace.trigger` multiplies them by the sampling rate, so they are 1 s and 8 s [ObsPy-trigger].
- `src/detection.py` removes the mean from each of x, y and z, runs ObsPy's recursive STA/LTA (exponential averages of a²) and triggers above 3.
- A trigger counts only if the standard deviation of the buffer's first 1 s is at most 0.08 gal, and the intended 60 s window blocks repeat detections from the same device.
- A 0.2 Hz high-pass line is present but commented out.

**openeew-firmware** (commit f870b5f, 2021-12-29) [OEEW-fw]:

- The ADXL355 runs at 31.25 Hz with its low-pass at 7.813 Hz by default (125 Hz with a 31.25 Hz low-pass is optional), range ±2 g.
- STA is 32 samples and LTA 320 samples ("can change to 125" and "1250"), about 1.0 s and 10.2 s at 31.25 Hz. The threshold is 4.0 and can be set remotely. It uses mean absolute deviation from the 11 s queue mean, on any axis.
- STA/LTA mode is off by default (`STALTAMODE = false`). When it is on, a trigger starts streaming (10 s of history, then 5 min live); it is not an alarm.

**openeew-nodered.** The simplest example flags vector-sum acceleration above 3 gal and calls ±0.3 gal "jitter" [OEEW-nodered].

**Data format** [OEEW-data]:

- x, y and z are in gal, `sr` is samples per second, and arrays typically hold 32 samples.
- Records checked: Mexico device 001 on 2018-02-16 has `sr` 31.25, and a Puerto Rico device on 2020-05-31 has `sr` 125.
- Device metadata names the vertical axis. It is `x` in all 50 rows (36 Mexico, 13 Chile, 1 Costa Rica), so do not assume `z`.
- ESP32 boards (12-hex-digit IDs) have no metadata row, and Puerto Rico and New Zealand have no metadata file at all. OpenEEW's seismology code uses `y` for those boards [OEEW-seis]; no metadata confirms it for any given device (UNVERIFIED).
- The Mexico record checked carries offsets of about 0.1 gal per axis, so demean before any STA/LTA (DERIVED).
- The same record's rows arrive every 1.064 s (median step of `device_t`), so it delivers about 30 samples/s against a nominal `sr` of 31.25 (DERIVED). A window sized from `sr` alone then spans about 4 % more real time than intended. `openeew-data.md` in this folder documents the quirk across devices.

### 3.3 ShakeAlert (ElarmS and EPIC)

- ElarmS runs STA/LTA (Allen 1978) on vertical velocity: STA 0.5 s, LTA 5 s, threshold 20. Any filter must be causal [Wurman07 §2.2].
- ElarmS-2 and ElarmS-3 keep the picker, run it on high-passed vertical velocity, and reject triggers afterwards [Kuyuk14; Chung19]:
  - **Amplitude bounds**: SNR > 0.5, −5.5 < log Pd < 3.5 (cm) and −0.9 < log τp < 1.0 (s). ElarmS-3 adds −5.5 < log Pv < 3.0 and −2.5 < log Pa, measured 0.1–0.2 s after the trigger.
  - **Range check**: the peak-to-peak amplitude 0.1–0.2 s after the trigger must exceed 2.2 × 10⁻³ cm/s² (2.2 × 10⁻⁶ cm/s for velocity). This ensures "the triggering signal is not a single pulse or rapid offset, and that it has a duration of at least 0.2 s".
  - **H/V check**: if the larger horizontal velocity range over 0–0.05 s after the trigger exceeds 0.95 times the vertical range, the trigger is discarded. It is meant to drop S-wave triggers.
- ShakeAlert's single-station OnSite algorithm needed at least 3 s of data, and still required two stations before alerting to cut false alerts [Chung19, citing Böse et al. 2014].
- STA/LTA "cannot trigger when there is significant noise (i.e., high LTA) at a station". After the 2019 M7.1 Ridgecrest mainshock, EPIC detected no other earthquake for 13 min [Lux24].
- SECONDARY: Meier et al. (2020) lowered EPIC's STA/LTA threshold "from 20 to 12" for a study, implying 20 is the operational value [Meier20].

### 3.4 Observatory guidance (NMSOP-2, IS 8.1)

- The STA must be longer than a few periods of the signal: 0.3–0.5 s for local events, 1–2 s for regional ones. A short STA triggers on spikes; in the manual's example a 3 s STA ignored an instrumental spike that a 0.5 s STA triggered on [NMSOP §4.1].
- An LTA of 60 s is a common starting value. A shorter one is needed "if quickly changing man-made noise is typical for the site" [NMSOP §4.2].
- A trigger ratio of 4 suits an average quiet site, about 8 or more a site with significant man-made noise, and strong-motion use is usually higher still. The detrigger ratio is 2–3, higher at noisy sites [NMSOP §4.4–4.5].
- Accelerometers "emphasize high frequencies" and "usually require a filter protection against excessive high-frequency man-made seismic noise". The trigger band should hold the event energy and avoid the site's noise peaks [NMSOP §5.1].
- In one building example, a roof recorder that kept triggering on wind sway was fixed by requiring all three channels to trigger [NMSOP §5.4].

### 3.5 Onsite and low-cost systems

- **P-Alert** (Taiwan; MEMS, 16-bit, ±2 g, 100 Hz): STA/LTA declares an event, then Pd and PGA are measured over the first 3–4 s. A warning is issued if Pd ≥ 0.35 cm or PGA ≥ 80 gal [WuMittal21, citing Wu11]. The STA/LTA windows are not given in the sources read.
- **KOS** (Korea): a filter-picker with a 0.108 s filter window, a 10 s long window, characteristic-function thresholds of 10.36–20.36 and pick validation over 0.359–1.759 s. A CNN confirms the P wave on 2 s of data, and a nearby-station check raised alarm precision from 6.4 % to 50 % [Ahn23, Table 1].
- **MyShake** (phones): a neural-network classifier on 2 s windows uses the interquartile range, the maximum zero-crossing rate and the CAV of the vector sum. It correctly recognises 93 % of everyday motions, "meaning that for an operational system, we expect ~7% of phone triggers to be false" [Kong16].
- Support-vector and singular-spectrum methods cut false alarms from non-earthquake vibrations at onsite stations [Hsu16, abstract only, SECONDARY].

### 3.6 Rejecting door slams, footsteps and traffic

The published rules are the ElarmS-3 0.2 s range check, NMSOP's longer STA and higher ratio at noisy sites, KOS's 2 s confirmation and MyShake's 2 s classifier. No source gave numeric rules for door slams, footsteps or traffic inside buildings (UNVERIFIED; tune on OpenEEW quiet-hour data).

Headstart's default:

1. Trigger on the band-passed vertical axis at a ratio of 4.
2. Confirm with the ElarmS-3 range test, scaling the floor to the sensor's pre-trigger noise rather than ElarmS's absolute value (an UNVERIFIED adaptation).
3. Confirm that the ratio stays at or above 2 through the first 0.5 s (UNVERIFIED).

Implementation notes:

- Do not reuse the 0.5–10 Hz trigger filter for features. Pd needs the 0.075 Hz high-pass.
- On squared amplitudes, as in OpenEEW's detector, the ratio for the same amplitude step is squared: 4 on mean |a| is about 16 on mean a² (DERIVED).
- Window lengths are 16 and 312 samples at 31.25 Hz, and 62 and 1250 samples at 125 Hz.

## 4. Early-P-wave features

### 4.1 Definitions and processing

- **Pd** is the largest absolute value of high-pass-filtered vertical displacement in the first τ0 s after the P pick; τ0 = 3 s is standard [Wu07; WuK08].
  - Wu and Kanamori integrate acceleration to velocity and displacement, then apply a one-way (causal) recursive Butterworth high-pass at 0.075 Hz to remove the drift [Wu07; WuK08].
  - Colombelli et al. use two poles after the double integration [Colombelli12]. Wang and Zhao correct the baseline first and also use two poles [WangZhao21].
  - Zollo et al. (2010) found that a 0.075 Hz corner preserves the scaling of the parameters with magnitude over a broad range [WangZhao21, SECONDARY].
- **Pv** and **Pa** are the peak vertical velocity and acceleration in the same window [Colombelli15; WangZhao21].
- **τc** = 2π/√r, with r = ∫u̇²dt / ∫u²dt over 0–τ0, u the filtered displacement and τ0 usually 3 s.
  - With a 3 s window τc grows with magnitude up to about M7 and then saturates; shorter windows saturate earlier [Wu07].
  - Wu et al. computed τc only when Pa > 2.5 gal [Wu07].
  - On low-dynamic-range MEMS such as P-Alert, frequency parameters such as τc may not be accurate [WuMittal21].
- **τp** (predominant period) is τp,i = 2π√(Xi/Di), with Xi = αXi−1 + xi², Di = αDi−1 + (dx/dt)i², x the velocity and α = 1 − dt. Integrate acceleration to velocity, apply a causal 2-pole 3 Hz low-pass, and take the maximum over the first 4 s [Brown11; AllenKanamori03; Wurman07].
- **CAV** = ∫|a(t)|dt over the record (EPRI 1988). It has units of velocity: g·s in EPRI and NRC usage, cm/s if a is in gal [CampbellBozorgnia12].
  - The standardized CAV_STD sums ∫|a|dt over non-overlapping 1 s intervals, counting only intervals whose peak reaches 0.025 g [CampbellBozorgnia12].
  - EPRI's damage check was CAV > 0.30 g·s (1988), revised to CAV_STD > 0.16 g·s (1991). The US NRC adopted the latter, with a response-spectrum check, for nuclear-plant OBE exceedance [CampbellBozorgnia12; NRC RG 1.166 through that paper, SECONDARY].
  - Early-warning uses drop the 0.025 g threshold. Wang and Zhao integrate over the P window [WangZhao21], and MyShake over 2 s of the vector sum [Kong16].
- **IA2, IV2 and ID2** are integrals of squared acceleration, velocity and displacement over the window. IV2 tracks early-radiated energy (Festa et al. 2008, through [WangZhao21], SECONDARY).

### 4.2 Published regressions

All logs are log10.

| Predicts | Equation | σ (log10) | Data | Window | Source |
|---|---|---|---|---|---|
| PGV, cm/s | log PGV = 0.920 log Pd + 1.642 | 0.326 | 780 records within 30 km; Japan, Taiwan, southern California | 3 s | [WuK08] |
| PGV | log PGV = 0.903 log Pd + 1.609 | 0.309 | 199 southern California records within 30 km, plus Taiwan | 3 s | [Wu07] |
| PGV | log PGV = 0.73 log Pd + 1.30 | 0.41 (standard error) | Japan, Taiwan, Italy, within 60 km | 3 s | [Colombelli12], reporting Zollo et al. 2010 |
| Magnitude | log τc = 0.296 Mw − 1.462 | 0.122 (σ of M 0.41) | 54 events, same regions as [WuK08] | 3 s | [WuK08] |
| Magnitude | log τc = 0.21 M − 1.19 | 0.25 | Zollo et al. 2010 data | 3 s | [Colombelli12] |
| PGA | log PGA = 0.814 log Pa + 0.417 | 0.195 | 2008 Wenchuan aftershocks, Ms 4.0–6.5, within 150 km, 200 Hz | 3 s | [WangZhao21, Table 2] |
| PGA | log PGA = 0.867 log CAV + 0.542 | 0.186 | Same | 3 s | Same |
| PGA | log PGA = 0.429 log IA2 + 0.653 | 0.184 | Same | 3 s | Same |
| PGA | log PGA = 0.786 log Pv + 1.774 | 0.227 | Same | 3 s | Same |
| PGA | log PGA = 0.535 log Pd + 2.056 | 0.354 | Same | 3 s | Same |
| PGA | log PGA = 0.730 log Pa + 0.561 (1 s); 0.786 log Pa + 0.463 (2 s) | 0.244 (1 s); 0.205 (2 s) | Same | 1–2 s | Same |

Caveats:

- Wang and Zhao's text, as retrieved, states neither units nor log base. Reading Pd in cm and PGA in cm/s² gives plausible values, but their Pd→PGV intercept (0.887, Table 3) is far below Wu and Kanamori's 1.642 for the same form. Treat their coefficients as specific to that dataset (units UNVERIFIED).
- One-station scatter of 0.31–0.33 in log PGV is about 1.0–1.1 MMI [Wu07; WuK08]. Averaging four or more stations within 30 km reduced it to 0.143, about 0.5 MMI [Wu07].

### 4.3 Thresholds in use

- Pd ≥ 0.5 cm means the event is most likely damaging (PGV above about 20 cm/s), and τc > 1 s means Mw > 6. At a station 14 km from the 2007 Chuetsu-Oki earthquake, Pd crossed 0.5 cm 1.36 s after the P arrival [WuK08].
- Zollo and Colombelli's alert levels 0–3 use Pd 0.2 cm (IMM VII at +1σ) and τc 0.6 s (M6 at +1σ) in a 3 s window [Colombelli12].
- P-Alert warns at Pd ≥ 0.35 cm or PGA ≥ 80 gal. In one example, Pd reached 0.35 cm 1.5 s after the P arrival at a station 19 km away [WuMittal21].
- Combining Pd, Pv and Pa over expanding windows raised successful alarms by about 35 % over single parameters, with about 14 % false and 1 % missed alarms (76 Japanese events, M4.0–9.0) [Colombelli15].
- Longer windows help. Going from 1 to 2 s improved accuracy by 11.5–18.5 %, and from 2 to 3 s by 3–8 %. Wang and Zhao conclude that a 2 s window may be enough for a first alert [WangZhao21].
- DERIVED cross-check: by [WuK08], Pd of 0.2, 0.35 and 0.5 cm gives PGV of 10, 17 and 23 cm/s, which is Worden MMI 6.1, 6.8 and 7.2.

### 4.4 Best-supported regression

**Pd → PGV: log PGV = 0.920 log Pd + 1.642, σ 0.326 [WuK08].**

- It is replicated in Taiwan, Japan, southern California and Italy, with σ 0.31–0.41 [Wu07; Colombelli12].
- 638 records from low-cost P-Alert MEMS sensors in the 2016 Meinong and 2018 Hualien earthquakes fall within the original data [WuMittal21].

For PGA directly, Pa, CAV and IA2 have the lowest published scatter (about 0.19 at 3 s), but they come from one dataset with unstated units [WangZhao21].

Suggested use: fit log PGA = a + b log(feature) for each window (Pa, Pv, Pd, CAV) on OpenEEW replays, and keep the Wu and Kanamori line as a sanity check.

## 5. Uncertainty

### 5.1 Aleatory σ of PGA in ground-motion models

From the OpenQuake implementations of three NGA-West2 models, whose coefficient tables are transcribed from the papers [OQ; BSSA14; CB14; ASK14]. Total σ = √(φ² + τ²) and σ in log10 = σ in ln / 2.303, both DERIVED.

| Model, magnitude | φ (within-event, ln) | τ (between-event, ln) | Total σ, ln | Total σ, log10 |
|---|---|---|---|---|
| BSSA14, M ≤ 4.5 | 0.695 | 0.398 | 0.80 | 0.35 |
| BSSA14, M ≥ 5.5 | 0.495 | 0.348 | 0.61 | 0.26 |
| CB14, M ≤ 4.5 | 0.734 | 0.409 | 0.84 | 0.37 |
| CB14, M ≥ 5.5 | 0.492 | 0.322 | 0.59 | 0.26 |
| ASK14, M < 4 (estimated Vs30) | 0.754 | 0.47 | 0.89 | 0.39 |
| ASK14, M > 6 (estimated Vs30) | 0.52 | 0.36 | 0.63 | 0.27 |

- BSSA14 and CB14 interpolate linearly between M4.5 and M5.5. BSSA14's φ also rises by up to 0.10 beyond 270 km and falls by up to 0.07 on soft sites [OQ].
- Early-warning studies round this to "about a factor of two", which is σ = log10 2 = 0.30 [Minson19].
- Worden 2012 gives σ of log PGA given MMI = 0.35 and σ of MMI given PGA = 0.66 [SM-code].

### 5.2 Scatter of early-feature forecasts

At one station, PGV from Pd scatters by 0.31–0.41 in log10 [Wu07; WuK08; Colombelli12]. PGA from Pa, CAV, IA2, Pv or Pd at 3 s scatters by 0.18–0.35 [WangZhao21]. A forecast from 0.5–1 s of P wave will sit at the high end.

### 5.3 Is log-normal the standard assumption?

Yes.

- "The logarithmic spectral acceleration at a site due to an earthquake is usually assumed to be well represented by the normal distribution". Abrahamson (1988) verified it for log PGA, and Jayaram and Baker found "No evidence ... to support truncation of the normal distribution" [JayaramBaker08].
- Early-warning accuracy studies model log PGA_observed ~ N(log GMPE, log 2) [Minson19].
- ShakeMap stores its conversion uncertainties as log10 σ and converts them to ln by multiplying by ln 10 [SM-code].

### 5.4 Converting quantiles to an exceedance probability

The recipe is DERIVED.

1. μ = log10 P50.
2. σ = (log10 P90 − log10 P10) / (2 × 1.2816). If the two halves differ, use σhi = (log10 P90 − μ)/1.2816 above the median and σlo = (μ − log10 P10)/1.2816 below it (a split normal; UNVERIFIED but simple).
3. P(PGA ≥ S) = 1 − Φ((log10 S − μ) / σ).
4. Do not add ground-motion σ on top if the forecast quantiles already include it. Flooring σ near 0.2 guards against overconfidence (UNVERIFIED).
5. Check calibration on replays by comparing forecast probabilities with observed exceedance rates.

Median forecast needed to fire each action with S = 0.085 g:

| σ, log10 | Alarm, P ≥ 0.30 | Elevator, P ≥ 0.50 | Exit unlock, P ≥ 0.70 | Gas, P ≥ 0.90 |
|---|---|---|---|---|
| 0.30 | 0.059 g | 0.085 g | 0.122 g | 0.205 g |
| 0.33 | 0.057 g | 0.085 g | 0.126 g | 0.224 g |
| 0.41 | 0.052 g | 0.085 g | 0.139 g | 0.284 g |

## 6. Timing

### 6.1 S − P time per kilometre

The S − P time is ts − tp = R (1/Vs − 1/Vp) (DERIVED):

| Velocity model, layer | Vp, km/s | Vs, km/s | S − P, s/km | km per second of S − P |
|---|---|---|---|---|
| IASP91, 0–20 km [IASP91] | 5.80 | 3.36 | 0.125 | 8.0 |
| ak135, 0–20 km [ak135] | 5.80 | 3.46 | 0.117 | 8.6 |
| IASP91, 20–35 km [IASP91] | 6.50 | 3.75 | 0.113 | 8.9 |

- The velocities are read from ObsPy's model files [ObsPy-models]. The result is 0.11–0.13 s per km, or R ≈ 8 km × (S − P in seconds).
- USGS's public figures (P waves "about 3.7 miles per second", S waves "about 2.5 miles per second") give about 0.08 s/km [USGS-EEW] (DERIVED).
- ElarmS estimates warning times with a moveout speed of 3.75 km/s for the onset of significant shaking [Wurman07].

### 6.2 Blind zone

- Kuyuk and Allen define the blind zone as "the region that does not receive an earthquake alert before the S-wave arrival". For a network its radius is b = √(((tP + tD)·VS)² − D²), where tP is the time for P to reach four stations, tD the system delay (4 s assumed) and D the depth [KuyukAllen13].
- Regional systems leave large blind zones, about 40–60 km for Taiwan's CWB system [WuMittal21]. JMA warns that warnings may arrive too late near the focus [JMA-limits].
- A true onsite approach "removes these telemetry delays, but with increased probability of false or missed alarms" [Allen09]. P-Alert's onsite warnings gave 2–8 s inside the CWB blind zone [WuMittal21].
- **Onsite rule (DERIVED).** A warning precedes S only if ts − tp exceeds the feature window plus latency, so R > 8 km × (window + latency).
  - A 0.5 s window needs 4 km, 1 s needs 8 km, 2 s needs 16 km and 3 s needs 24 km. Each 0.5 s of latency adds 4 km.
  - These are hypocentral distances. A shallow event at 8 km depth (ElarmS's fixed depth [Wurman07]) already gives about 1 s of S − P at the epicentre.
- Peak shaking usually arrives after the S onset, so warning before the peak is longer than warning before S. In P-Alert's example, the threshold crossing came several seconds before the peak ground motion [WuMittal21].
- Users who act at lower ground-motion thresholds get longer and more robust warnings than users who act at higher ones [Minson18].

## Open uncertainties

1. **Paywalled sources not read.**
   - ASCE 25-16 (gas valves): the band comes from FM 7431, which bases its criteria on ASCE 25-16.
   - ASME A17.1 (elevator seismic switches): the 0.15 g figure comes only from a patent.
   - Worden et al. (2012): the coefficients come from USGS code and were cross-checked against legends. Which horizontal component its regression used is not confirmed.
2. **Partner action thresholds.** USGS publishes only the machine-to-machine floor (M4.0, MMI 3). No ShakeAlert partner publishes elevator, gas or train trigger levels, and BART's M4.0 / M5.0 rule dates from 2016.
3. **OpenEEW detector provenance.** Both OpenEEW detector repositories are deleted. The parameters come from the 2020 Docker image of openeew-detection and the 2021 Software Heritage archive of openeew-seismology. The 2022 detection README describes later scripts (multi-station logic, database writer) whose parameters were not recovered, and which detector Grillo ran in production is unknown.
4. **Noise rules inside buildings.** No primary source gives band-pass corners or minimum durations against door slams, footsteps, HVAC or traffic. Tune them on OpenEEW quiet hours, measuring false triggers per day against detections of catalogued events.
5. **Regional and siting fit of the conversion.** A California calibration is being applied to Mexico, Chile, Puerto Rico and Costa Rica, and a free-field calibration to a sensor inside a building.
6. **Wang and Zhao units.** Units and log base are unstated, and the data are one aftershock set up to Ms 6.5. The coefficients cannot be transferred without refitting.
7. **31.25 Hz records.** The ADXL355 low-pass at 7.8 Hz in 31.25 Hz mode trims high-frequency content. Its effect on PGA, Pa and CAV was not quantified, and mixing 31.25 Hz and 125 Hz records needs a common band.
8. **Saturation.** τc saturates near M7 with a 3 s window and earlier with shorter ones [Wu07]. Forecasts from 0.5–1 s of P wave will underestimate great earthquakes.
9. **Quantile calibration.** The log-normal fit assumes quantiles symmetric in log space. How well the forecaster's quantiles are calibrated on replays is unknown.
10. **Japanese figures.** The 80 gal elevator S-wave setting and the 200 gal gas-meter trip are a vendor's and a utility's figures, not regulation. JMA intensity is not a PGA measure and was not mapped to PGA here.
11. **Exit unlock.** No standard or published threshold for automated exit unlocking was found.
12. **Indirect details.**
    - The NRC CAV criteria come from Campbell and Bozorgnia, because the NRC site blocked automated download.
    - EPIC's threshold of 20 comes from a search snippet of Meier et al. (2020).
    - The per-action probability thresholds (0.30, 0.50, 0.70, 0.90) are Headstart design choices, not values from any standard.

## Sources

Accessed 2026-11-29 unless a date is given.

**Intensity conversion and ShakeMap**

- [Worden12] Worden, C.B., Gerstenberger, M.C., Rhoades, D.A., Wald, D.J. (2012). Probabilistic relationships between ground-motion parameters and Modified Mercalli intensity in California. *Bulletin of the Seismological Society of America* 102(1), 204–221. doi:10.1785/0120110156. Paper not read; coefficients from [SM-code].
- [SM-code] USGS ShakeMap source, `shakelib/gmice/wgrw12.py` and `wald99.py`, GitHub mirror by a USGS developer, commit a9540e4 (2021-12-18): https://github.com/mhearne-usgs/shakemap/blob/a9540e4e23ece475f0a21df7e0c320de143ad5ff/shakelib/gmice/wgrw12.py
- [USGS-legend] USGS ShakeMap intensity maps with legend "Scale based on Worden et al. (2012)": https://earthquake.usgs.gov/product/shakemap/a2026egdpme/ak/1772499817790/download/intensity.pdf (processed 2026-03-03) and https://earthquake.usgs.gov/product/shakemap/73569391/nc/1624937831194/download/intensity.pdf (processed 2021-06-29).
- [SM-UG] USGS ShakeMap Manual 4.x, Users Guide, "Representing Macroseismic Intensity on Maps", subsections "ShakeMap Instrumental Intensity Scale Text Descriptions" and "ShakeMap Intensity Scale and Peak Ground Motions": https://ghsc.code-pages.usgs.gov/esi/shakemap/docs2020/manual4_0/ug_intensity.html
- [SM-TG] USGS ShakeMap Manual 4.x, Technical Guide, "Recorded Ground-motion Parameters": https://ghsc.code-pages.usgs.gov/esi/shakemap/docs2020/manual4_0/tg_parameters.html
- [SM-2005] Wald, D.J., Worden, B.C., Quitoriano, V., Pankow, K.L. (2005). *ShakeMap Manual: Technical Manual, Users Guide, and Software Guide.* USGS Techniques and Methods 12-A1, §2.5.1: https://pubs.usgs.gov/tm/2005/12A01/pdf/508TM12-A1.pdf
- [Wald99] Wald, D.J., Quitoriano, V., Heaton, T.H., Kanamori, H. (1999). Relationships between peak ground acceleration, peak ground velocity, and Modified Mercalli intensity in California. *Earthquake Spectra* 15(3), 557–564. doi:10.1193/1.1586058. Equations taken from [SM-2005] and [SM-code].
- [Wald-legend] USGS ShakeMap "Background" page with legend image `scale.jpg`, Wayback snapshot of 2010-11-05: http://web.archive.org/web/20101105113133/http://earthquake.usgs.gov/earthquakes/shakemap/background.php
- [TriNet-web] Web version of Wald, D.J., Quitoriano, V., Heaton, T.H., Kanamori, H., Scrivner, C.W., Worden, C.B. (1999), TriNet "ShakeMaps", *Earthquake Spectra* 15(3), 537–555 (doi:10.1193/1.1586057); section "Instrumental seismic intensity maps", Wayback snapshot of 2004-10-31: http://web.archive.org/web/20041031162625/http://pasadena.wr.usgs.gov/shake/pubs/shake/node7.html

**ShakeAlert and US practice**

- [OFR21] McGuire, J.J., Smith, D.E., Frankel, A.D., Wirth, E.A., McBride, S.K., de Groot, R.M. (2021). Expected warning times from the ShakeAlert earthquake early warning system for earthquakes in the Pacific Northwest (ver. 1.1). USGS Open-File Report 2021-1026, Table 1. doi:10.3133/ofr20211026. https://pubs.usgs.gov/of/2021/1026/ofr20211026_v1.1.pdf
- [USGS-EEW] USGS, "Earthquake Early Warning – Overview", including the figure "Ways to Get Alerts from the ShakeAlert System" (USGS 01.2026): https://www.usgs.gov/programs/earthquake-hazards/science/earthquake-early-warning-overview
- [SA-thresholds] ShakeAlert, "Alert Delivery Thresholds": https://www.shakealert.org/system-information/alert-delivery-thresholds/
- [SA-LtO] ShakeAlert, "License to Operate (LtO) Technical Partners": https://www.shakealert.org/system-information/license-to-operate-lto-technical-partners/
- [Cir1561] de Groot, R.M., McBride, S.K., Vinci, M.J., Lotto, G.C., Anderson, M.L., Sumy, D.F., Terbush, B. (2025). ShakeAlert—Communication, education, outreach, and technical engagement strategic vision. USGS Circular 1561, Fig. 1. doi:10.3133/cir1561.
- [BART16] BART news release, 1 February 2016, "BART joins White House discussion on earthquake early warning system": https://www.bart.gov/news/articles/2016/news20160201
- [StraussAllen16] Strauss, J.A., Allen, R.M. (2016). Benefits and costs of earthquake early warning. *Seismological Research Letters* 87(3), 765–772. doi:10.1785/0220150149.

**Japan**

- [JMA-EEW] JMA, 「緊急地震速報（警報）及び（予報）について」 (issuance conditions for warnings and forecasts): https://www.data.jma.go.jp/eew/data/nc/shikumi/shousai.html
- [JMA-limits] JMA, "Limitations of Earthquake Early Warnings": https://www.jma.go.jp/jma/en/Activities/eew3.html
- [JMA-eew1] JMA, "What is an Earthquake Early Warning?": https://www.jma.go.jp/jma/en/Activities/eew1.html
- [MLIT1536] MLIT Notice No. 1536 (平成20年12月26日国土交通省告示第1536号), sections 第一 and 第二: https://www.mlit.go.jp/common/001280405.pdf
- [Hitachi-FAQ] Hitachi Building Systems, elevator and escalator FAQ (disasters): https://www.hbs.co.jp/support/faq/elevator_escalator/disaster/
- [Hitachi-EEW] Hitachi Building Systems, 「初期微動感知地震時管制運転」: https://www.hbs.co.jp/products/elevator/disaster/earthquake/eq_operation.html
- [JGA] Japan Gas Association, 「もしも地震や台風などの自然災害がおきたら」: https://www.gas.or.jp/anzen/jishin/
- [HiroshimaGas] Hiroshima Gas, microcomputer meter page (table row 3): https://www.hiroshima-gas.co.jp/gas/hoan/maikon.htm

**Gas valves and elevator standards**

- [DSA-ESV] California Division of the State Architect, "Gas Shutoff Valve Certification for Residential Structures": https://www.dgs.ca.gov/DSA/Certifications/Page-Content/Gas-Shutoff-Valve-Certification-for-Residential-Structures
- [FM7431] FM Approvals (2023). *Examination Standard for Seismic Gas Shutoff Valves*, Class Number 7431 (12/2023), §1.2.3 and §4.2: https://www.fmapprovals.com/-/media/Feature/Approval-Standards/7431-pdf.pdf
- [ASCE25] ASCE (2016). ANSI/ASCE/SEI 25-16, *Earthquake-Actuated Automatic Gas Shutoff Devices*. doi:10.1061/9780784413890. Not read (paywalled).
- [Patent4587859] Coombes, G.E., Lemoine, A.J. (1986). Seismic trigger. US Patent 4,587,859, background section quoting ANSI Z21.70-1981: https://patents.google.com/patent/US4587859A/en
- [PatentEP2902809] Draka Elevator Products (2015). Seismic-detection sensor device for vertical transportation equipment. EP 2902809 A1: https://patents.google.com/patent/EP2902809A1/en

**OpenEEW**

- [OEEW-det] Docker Hub image `openeew/detector`, tags 0.2.0 and 0.3.0 (built 2020-07-21; 0.3.0 config digest sha256:6b412205784d2256e779809e83cadb048e122ee0ec319e9997b8dec1511b95c5), files `/opt/openeew/detection.py` and `/opt/openeew/trigger.py`: https://hub.docker.com/r/openeew/detector
- [OEEW-det-README] openeew-detection README, Wayback snapshot of 2022-12-06: http://web.archive.org/web/20221206013212/https://github.com/openeew/openeew-detection
- [OEEW-seis] openeew-seismology, archived by Software Heritage, revision swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a (2021-08-17); origin https://github.com/openeew/openeew-seismology (HTTP 404 on 2026-11-29). Files: `params.py` (https://archive.softwareheritage.org/swh:1:cnt:9b80f0292aa33dca81ffce2fe8ae2bd710c61c05) and `src/detection.py`, method `detect_stalta` (https://archive.softwareheritage.org/swh:1:cnt:9920bd74b6b26e860132193ddb3d0b403f533f09).
- [ObsPy-trigger] ObsPy 1.2.2, the version openeew-seismology pins in its archived `requirements.txt` (`obspy==1.2.2`, https://archive.softwareheritage.org/swh:1:cnt:24edae2214ef16379359c078b7915dbb3d9151b6): `Trace.trigger` maps `sta` and `lta` from seconds to samples by multiplying by the sampling rate (https://github.com/obspy/obspy/blob/1.2.2/obspy/core/trace.py#L1549-L1632); `recursive_sta_lta_py` averages squared samples exponentially (https://github.com/obspy/obspy/blob/1.2.2/obspy/signal/trigger.py).
- [OEEW-fw] openeew-firmware, `Main/src/main.cpp` (sample rate, STA_len, LTA_len, thresh and the STA/LTA loop) and `Main/src/config.h`, commit f870b5f (2021-12-29): https://github.com/openeew/openeew-firmware/blob/f870b5fa742066beb7af31bd751a29355eedcf60/Main/src/main.cpp
- [OEEW-nodered] openeew-nodered README, section "Seismic activity algorithm", commit 8d0d214: https://github.com/openeew/openeew-nodered/blob/8d0d21438830454f3052013dc2db7aa76d11cfd2/README.md
- [OEEW-data] OpenEEW data README, commit 127c5f3: https://github.com/openeew/openeew/blob/127c5f3605e37b88ad8f61cb7d4d0fa0c8510133/data/README.md. Public bucket https://grillo-openeew.s3.amazonaws.com/: `devices/country_code=*/devices.jsonl`, `records/country_code=mx/device_id=001/year=2018/month=02/day=16/hour=23/35.jsonl` and `records/country_code=pr/device_id=3ef3d787af85/year=2020/month=05/day=31/hour=16/15.jsonl`.

**Triggering**

- [Wurman07] Wurman, G., Allen, R.M., Lombard, P. (2007). Toward earthquake early warning in northern California. *Journal of Geophysical Research* 112, B08311, §2.2–2.3. doi:10.1029/2006JB004830.
- [Kuyuk14] Kuyuk, H.S., Allen, R.M., Brown, H., Hellweg, M., Henson, I., Neuhauser, D. (2014). Designing a network-based earthquake early warning algorithm for California: ElarmS-2. *Bulletin of the Seismological Society of America* 104(1), 162–173, section "Event Monitor". doi:10.1785/0120130146.
- [Chung19] Chung, A.I., Henson, I., Allen, R.M. (2019). Optimizing earthquake early warning performance: ElarmS-3. *Seismological Research Letters* 90(2A), 727–743, sections "Trigger Filters", "Amplitude Checks" and "ElarmS Waveform Processor". doi:10.1785/0220180192.
- [Lux24] Lux, A.I., Smith, D., Böse, M., McGuire, J.J., Saunders, J.K., et al. (2024). Status and performance of the ShakeAlert earthquake early warning system: 2019–2023. *Bulletin of the Seismological Society of America* 114(6), 3041–3062. doi:10.1785/0120230259.
- [Meier20] Meier, M.-A., et al. (2020). How often can earthquake early warning systems alert sites with high-intensity ground motion? *Journal of Geophysical Research: Solid Earth*. doi:10.1029/2019JB017718. SECONDARY: search snippet only.
- [NMSOP] Trnkoczy, A. (2012). Understanding and parameter setting of STA/LTA trigger algorithm. In: Bormann, P. (ed.), *New Manual of Seismological Observatory Practice 2*, IS 8.1, §4.1–4.5, §5.1 and §5.4. GFZ Potsdam. doi:10.2312/GFZ.NMSOP-2_IS_8.1.
- [FDSN] FDSN Source Identifiers, "Channel codes": https://docs.fdsn.org/projects/source-identifiers/en/v1.0/channel-codes.html
- [WuMittal21] Wu, Y.-M., Mittal, H. (2021). A review on the development of earthquake warning system using low-cost sensors in Taiwan. *Sensors* 21(22), 7649. doi:10.3390/s21227649.
- [Wu11] Wu, Y.-M., Lin, T.-L., Chao, W.-A., Huang, H.-H., Hsiao, N.-C., Chang, C.-H. (2011). Faster short-distance earthquake early warning using continued monitoring of filtered vertical displacement. *Bulletin of the Seismological Society of America* 101(2), 701–709. doi:10.1785/0120100153. Not read; cited through [WuMittal21].
- [Ahn23] Ahn, J.-K., Park, E., Kim, B., Hwang, E.-H., Hong, S. (2023). Stable operation process of earthquake early warning system based on machine learning: trial test and management perspective. *Frontiers in Earth Science* 11, 1157742, Table 1. doi:10.3389/feart.2023.1157742.
- [Kong16] Kong, Q., Allen, R.M., Schreier, L., Kwon, Y.-W. (2016). MyShake: A smartphone seismic network for earthquake early warning and beyond. *Science Advances* 2(2), e1501055. doi:10.1126/sciadv.1501055.
- [Hsu16] Hsu, T.-Y., Wu, R.-T., Chang, K.-C. (2016). Two novel approaches to reduce false alarm due to non-earthquake events for on-site earthquake early warning system. *Computer-Aided Civil and Infrastructure Engineering* 31(7), 535–549. doi:10.1111/mice.12191. Abstract only.

**Early-P-wave features**

- [Wu07] Wu, Y.-M., Kanamori, H., Allen, R.M., Hauksson, E. (2007). Determination of earthquake early warning parameters, τc and Pd, for southern California. *Geophysical Journal International* 170, 711–717. doi:10.1111/j.1365-246X.2007.03430.x.
- [WuK08] Wu, Y.-M., Kanamori, H. (2008). Development of an earthquake early warning system using real-time strong motion signals. *Sensors* 8(1), 1–9. doi:10.3390/s8010001.
- [Colombelli12] Colombelli, S., Amoroso, O., Zollo, A., Kanamori, H. (2012). Test of a threshold-based earthquake early-warning method using Japanese data. *Bulletin of the Seismological Society of America* 102(3), 1266–1275. doi:10.1785/0120110149. It reports the relations of Zollo, A., Amoroso, O., Lancieri, M., Wu, Y.-M., Kanamori, H. (2010), *Geophysical Journal International* 183(2), 963–974, doi:10.1111/j.1365-246X.2010.04765.x.
- [Colombelli15] Colombelli, S., Caruso, A., Zollo, A., Festa, G., Kanamori, H. (2015). A P wave-based, on-site method for earthquake early warning. *Geophysical Research Letters* 42(5), 1390–1398. doi:10.1002/2014GL063002.
- [WangZhao21] Wang, Z., Zhao, B. (2021). Applicability of accurate ground motion estimation using initial P wave for earthquake early warning. *Frontiers in Earth Science* 9, 718216, Tables 2–3. doi:10.3389/feart.2021.718216.
- [Brown11] Brown, H.M., Allen, R.M., Hellweg, M., Khainovski, O., Neuhauser, D., Souf, A. (2011). Development of the ElarmS methodology for earthquake early warning: Realtime application in California and offline exploration in Japan. *Soil Dynamics and Earthquake Engineering* 31(2), 188–200. doi:10.1016/j.soildyn.2010.03.008.
- [AllenKanamori03] Allen, R.M., Kanamori, H. (2003). The potential for earthquake early warning in southern California. *Science* 300(5620), 786–789. doi:10.1126/science.1080912.
- [CampbellBozorgnia12] Campbell, K.W., Bozorgnia, Y. (2012). Use of cumulative absolute velocity (CAV) in damage assessment. *15th World Conference on Earthquake Engineering*, paper 2965, §1: https://www.iitk.ac.in/nicee/wcee/article/WCEE2012_2965.pdf

**Uncertainty**

- [OQ] GEM OpenQuake engine, `openquake/hazardlib/gsim/boore_2014.py`, `campbell_bozorgnia_2014.py` and `abrahamson_2014.py` (master): https://github.com/gem/oq-engine/tree/master/openquake/hazardlib/gsim
- [BSSA14] Boore, D.M., Stewart, J.P., Seyhan, E., Atkinson, G.M. (2014). NGA-West2 equations for predicting PGA, PGV, and 5% damped PSA for shallow crustal earthquakes. *Earthquake Spectra* 30(3), 1057–1085. doi:10.1193/070113EQS184M.
- [CB14] Campbell, K.W., Bozorgnia, Y. (2014). NGA-West2 ground motion model for the average horizontal components of PGA, PGV, and 5% damped linear acceleration response spectra. *Earthquake Spectra* 30(3), 1087–1115. doi:10.1193/062913EQS175M.
- [ASK14] Abrahamson, N.A., Silva, W.J., Kamai, R. (2014). Summary of the ASK14 ground motion relation for active crustal regions. *Earthquake Spectra* 30(3), 1025–1055. doi:10.1193/070913EQS198M.
- [Minson19] Minson, S.E., Baltay, A.S., Cochran, E.S., Hanks, T.C., Page, M.T., McBride, S.K., Milner, K.R., Meier, M.-A. (2019). The limits of earthquake early warning accuracy and best alerting strategy. *Scientific Reports* 9, 2478. doi:10.1038/s41598-019-39384-y.
- [JayaramBaker08] Jayaram, N., Baker, J.W. (2008). Statistical tests of the joint distribution of spectral acceleration values. *Bulletin of the Seismological Society of America* 98(5), 2231–2243. doi:10.1785/0120070208.

**Timing**

- [IASP91] Kennett, B.L.N., Engdahl, E.R. (1991). Traveltimes for global earthquake location and phase identification. *Geophysical Journal International* 105(2), 429–465. doi:10.1111/j.1365-246X.1991.tb06724.x.
- [ak135] Kennett, B.L.N., Engdahl, E.R., Buland, R. (1995). Constraints on seismic velocities in the Earth from traveltimes. *Geophysical Journal International* 122(1), 108–124. doi:10.1111/j.1365-246X.1995.tb03540.x.
- [ObsPy-models] ObsPy TauP model files `iasp91.tvel` and `ak135.tvel`: https://github.com/obspy/obspy/tree/master/obspy/taup/data
- [KuyukAllen13] Kuyuk, H.S., Allen, R.M. (2013). Optimal seismic network density for earthquake early warning: A case study from California. *Seismological Research Letters* 84(6), 946–954, section "The Blind Zone". doi:10.1785/0220130043.
- [Allen09] Allen, R.M., Gasparini, P., Kamigaichi, O., Böse, M. (2009). The status of earthquake early warning around the world: An introductory overview. *Seismological Research Letters* 80(5), 682–693, section "Regional Warning". doi:10.1785/gssrl.80.5.682.
- [Minson18] Minson, S.E., Meier, M.-A., Baltay, A.S., Hanks, T.C., Cochran, E.S. (2018). The limits of earthquake early warning: Timeliness of ground motion estimates. *Science Advances* 4(3), eaaq0504. doi:10.1126/sciadv.aaq0504.
