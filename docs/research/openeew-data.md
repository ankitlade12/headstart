# OpenEEW accelerometer archive: facts for the Headstart replay

Researched on 2026-11-29 against primary sources: the S3 bucket itself, OpenEEW's GitHub repositories (pinned to commits), archived copies of deleted OpenEEW repositories and docs, the Grillo sensor paper, USGS ComCat and the CC BY-SA 4.0 legal code. "Verified here" means I listed or downloaded the objects myself and checked them with a script. **UNVERIFIED** marks claims I could not confirm from a primary source. Source links are collected at the end ([Sources](#sources)).

## Key facts

- **Bucket:** `s3://grillo-openeew` (us-east-1). Anyone can list and download it without an AWS account, over plain HTTPS, with `aws s3 ls --no-sign-request`, or with boto3 `UNSIGNED`. All three were verified here.
- **Layout:** `records/country_code=<cc>/device_id=<id>/year=YYYY/month=MM/day=DD/hour=HH/<MM>.jsonl`. Each file holds a 5-minute UTC bucket keyed by `cloud_t` (`MM` = 00, 05 … 55). Metadata lives at `devices/country_code=<cc>/devices.jsonl` and exists only for `mx`, `cl` and `cr`.
- **The archive is frozen.** Records run from 2017-11-30 23:55 UTC (Mexico) to 2022-06-16 about 22:00 UTC. The registry still says it updates "approximately every 5 minutes", but nothing newer exists. **The 2022-09-19 M7.6 Michoacán earthquake is not in the archive.**
- **Record format:** one JSON object per line: `country_code`, `device_id`, `x`, `y`, `z` (always 32 samples each, in **gal = cm/s²**), `device_t` (time of the *last* sample), `cloud_t` (arrival time in the cloud) and `sr`.
- **Two device generations:**
  - Legacy Grillo sensors (Raspberry Pi 3b with an ADXL355; numeric IDs; Mexico, Chile and Costa Rica): `sr` = **31.25**, so one row covers about 1 s.
  - OpenEEW ESP32 boards (12-hex-digit IDs; Mexico, Puerto Rico and New Zealand, 2020–21): `sr` = **125**, so one row covers 0.256 s and 4 rows arrive per second.
- **No gravity on any axis.** The static offset is removed at the sensor. A residual DC of up to about 0.15 gal remains, so remove the mean or high-pass anyway.
- **Vertical axis:**
  - Legacy devices in Mexico and Chile: **x**. This is the metadata value, and my own checks agree.
  - Costa Rica device `0001`: the metadata says x, but in two earthquakes the data behave as if **z** is vertical. This is unresolved.
  - ESP32 boards: no metadata. The evidence points to **y**, which is also the axis OpenEEW's own seismology code uses (UNVERIFIED officially).
  - **z is always the noisier out-of-plane axis.**
- **Per-sample time:** `t_i = ref_t − (n−1−i)/sr`. The README recommends `cloud_t` as `ref_t`. However, `cloud_t` jitters by ±0.2 s, it is shared by about 4 rows on 125 Hz devices, and one device clock was 32 minutes off. A robust choice is `device_t` plus that device's median `(cloud_t − device_t)`.
- **Timing quirk:** Mexican legacy rows before about April 2018 are spaced **1.065 s** apart, not 1.024 s. That is about 30.05 samples/s actually delivered against a nominal 31.25. This affects the 2018 M7.2 replay. The cause is UNVERIFIED.
- **License:** the data are **CC BY-SA 4.0**; the code is Apache-2.0. You may ship recordings in an Apache-2.0 repository only if they stay under CC BY-SA 4.0, with attribution, a link to the license and a note of your modifications. Adapted data must also be shared under CC BY-SA. I found no specific attribution wording requested by Grillo.
- **M7+ earthquakes in Mexico with recordings:**

  | Event | Devices with data | Best nearby record |
  |---|---|---|
  | 2018-02-16 M7.2 Pinotepa | 16 | 006 at 56 km, 186 gal horizontal |
  | 2020-06-23 M7.4 Oaxaca | 14, of which 12 recorded shaking; several near devices cut out mid-shaking | 001 at 58 km, 176 gal |
  | 2021-09-08 M7.0 Acapulco | 11, of which 9 recorded shaking | 011 at 20 km, 463 gal horizontal, a complete 5 minutes |

- **Smaller events elsewhere:**
  - Chile, 2019-08-01 M6.8: 78 gal at 98 km.
  - Costa Rica, 2020-08-24 M6.0: about 20 gal at 75 km.
  - Puerto Rico: data exist only for M4.5–5 events, and no device locations are published.
- **OpenEEW triggers:**

  | Source | Method | Windows | Threshold | Notes |
  |---|---|---|---|---|
  | openeew-detection | classic STA/LTA on the raw squared signal, each axis separately | STA 1 s, LTA 11 s | 3 | |
  | openeew-seismology | recursive STA/LTA (ObsPy) after removing the mean | 1 s, 8 s | 3 | noise gate: std ≤ 0.08 gal; 60 s lockout after a trigger |
  | Sensor firmware | STA/LTA on \|a − mean\| | 32 / 320 samples | 4 | off by default |
  | Node-RED flow | vector PGA | — | > 3 gal | |

- **Size:**
  - 31.25 Hz devices: about 40–47 KB of JSON per device-minute, or about 2.5–2.8 MB per hour.
  - 125 Hz devices: about 190 KB per minute, or about 11.5 MB per hour.
  - gzip compresses either about 5.5×.
  - A 5-minute window for 10 devices with data is about 20 GETs and 4–5 MB, plus 2 GETs for every offline device probed on the way.

---

## 1. Bucket layout and anonymous access

**Bucket identity.** The bucket is `arn:aws:s3:::grillo-openeew` in `us-east-1`, and the registry labels it "No AWS account required" ([registry page][reg]; [registry YAML L24–29][regyaml]). The response headers report `x-amz-bucket-region: us-east-1` (verified here).

**Top level** (anonymous `ListObjectsV2`, verified here on 2026-11-29):

| Key or prefix | What it is |
|---|---|
| `index.html` (32,359 B, 2020-05-22) | "OpenEEW Explorer", a browser for the bucket. The registry's "Browse Bucket" link points here. |
| `sensor_locations.csv` (1,131 B, 2020-07-14) | Undocumented current locations for Mexican devices. It has errors; see §3. |
| `devices/` | `country_code=cl/`, `country_code=cr/` and `country_code=mx/`, each with one `devices.jsonl` |
| `records/` | `country_code=` `cl`, `cr`, `mx`, `nz` and `pr`, plus 6 stray `records/device_id=<12-hex>/…` prefixes |
| `./test_traces/000_001.jsonl` (2021-04-08) | A 4-row test artifact. Its key contains a literal `./`, so use `curl --path-as-is`. |

**Records key.** The documented form is ([data/README.md L5–23][dr]):

```
records/country_code=<country_code>/device_id=<device_id>/year=<year>/month=<month>/day=<day>/hour=<hour>/<minute>.jsonl
```

- `<country_code>` is the "ISO 3166 two-digit country code … as lowercase".
- `<device_id>` is "of variable length … unique per country".
- `<month>`, `<day>`, `<hour>` and `<minute>` are zero-padded and in UTC.
- `<minute>` "label[s] the five-minute bucket to which the data belongs … e.g. 00, 05, 55".
- Rows are assigned to files by `cloud_t`: "year-month-day hour:MM <= cloud_t < year-month-day hour:MM + 5 minutes" ([L48–52][dr-assign]).
- The archived docs add: "inclusive at the lower end and exclusive at the upper end" ([openeew.com historic-data, 2020][doc-hist]).

**Metadata key.** It is `devices/country_code=<country_code>/devices.jsonl` ([data/README.md L54–60][dr-dev]). It exists for `mx`, `cl` and `cr` only (verified here). `nz` and `pr` have none.

**Undocumented duplicates.** The prefixes `records/device_id=<12-hex>/year=…` hold the same 6 ESP32 devices without the country level (verified here). Their dates are identical to the country-partitioned copies, but the objects lack `country_code` and the bucket edges differ slightly. For example, `d11199910e51` on 2020-06-23 at 15:25 is 912,050 B here versus 935,116 B in the country-partitioned copy. Use the `country_code=` copies.

**Listing and downloading without an account.** All of the following were verified here:

```sh
# List the top level, or the "folders" under a prefix (S3 ListObjectsV2; '=' can be literal or %3D)
curl -s "https://grillo-openeew.s3.amazonaws.com/?list-type=2&delimiter=/"
curl -s "https://grillo-openeew.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=records/country_code=mx/"
curl -s "https://grillo-openeew.s3.amazonaws.com/?list-type=2&prefix=records/country_code=mx/device_id=006/year=2018/month=02/day=16/hour=23/"
# Download one 5-minute file (HTTP 404 NoSuchKey if the device had no data then)
curl -O "https://grillo-openeew.s3.amazonaws.com/records/country_code=mx/device_id=006/year=2018/month=02/day=16/hour=23/35.jsonl"
# AWS CLI, exactly as shown on the registry page
aws s3 ls --no-sign-request s3://grillo-openeew/
```

```python
import boto3
from botocore import UNSIGNED
from botocore.client import Config
s3 = boto3.client("s3", region_name="us-east-1", config=Config(signature_version=UNSIGNED))
s3.list_objects_v2(Bucket="grillo-openeew", Prefix="devices/", Delimiter="/")
```

- This is the same anonymous client that the `openeew` package builds ([aws.py L252–257][py-aws-unsigned]).
- A list page returns at most 1000 entries. When `IsTruncated` is true, follow `NextContinuationToken`.
- Objects are served as `binary/octet-stream`.

**Coverage end.** The newest day partition for any device is 2022-06-16. For example, device `011`'s last files are `hour=21/50.jsonl` and `55.jsonl`, last modified 2022-06-16T21:59Z (verified by listing every year, month and day for all 48 country-partitioned devices). The registry YAML still says "UpdateFrequency: Approximately every 5 minutes" ([L12][regyaml]).

## 2. Record format

**Fields.** Definitions are from [data/README.md L27–38][dr-fields]; observations are from the files verified here.

| Field | Definition (quoted) | Observed |
|---|---|---|
| `country_code` | "same as the folder parameter" | Present in every country-partitioned file. Absent from the stray copies and from `test_traces`. |
| `device_id` | "same as the folder parameter" | Legacy IDs: `000`–`033` (not every number is used) and `999` (Mexico); `1000`–`1010` (Chile); `0001` (Costa Rica). ESP32 IDs: 12 hex digits. |
| `x`, `y`, `z` | "array of accelerometer x-axis decimal values in gals (cm/s2)" (likewise y, z) | Always 32 values, 3 decimals. The smallest steps are 0.003/0.004/0.007/0.008/0.011 gal. |
| `device_t` | "device Unix time corresponding to final values of the `x`, `y` and `z` arrays" | A float with ms precision |
| `cloud_t` | "Unix time when data was received in the cloud" | A float |
| `sr` | "sample rate, number of values per second" | Only 31.25 and 125.0 in all files examined |

The first row of `records/country_code=mx/device_id=006/year=2018/month=02/day=16/hour=23/35.jsonl` looks like this (verified here; arrays truncated; data © Grillo/OpenEEW, CC BY-SA 4.0):

```json
{"country_code": "mx", "device_id": "006", "x": [0.083, 0.113, 0.117, ...], "y": [0.045, 0.057, -0.011, ...],
 "z": [-0.015, 0.0, 0.008, ...], "device_t": 1518824100.296, "cloud_t": 1518824100.127, "sr": 31.25}
```

That file has 282 rows of 818 B each on average (230,792 B in total). Every row has all 8 fields, and the file is sorted by `cloud_t`. The README nevertheless warns: "Note that the order of data within a given file is not guaranteed" ([L44][dr-order]).

**Units and range.** Values are in gal (1 gal = 1 cm/s²; 1 g ≈ 980.665 gal).

- Legacy sensor: "the ADXL355 triaxial, low-noise, low-power MEMS accelerometer, with the selectable full-scale range of ±2, 4, or 8 g and an in-built 20-bit analog-to-digital (AD) converter" ([paper p6 L120–123][paper]).
- ESP32 firmware: it uses `RANGE_2G` ([main.cpp L94][fw-main]) and converts with `((double)rawValue / 260000.0) * 980.665` ([Adxl355.cpp L506][fw-adxl]), rounding to 3 decimals ([main.cpp L1429–1439][fw-main]).
- The observed step of about 0.0038 gal matches 980.665/260000 in both generations. That match is my inference.

**Gravity and DC offset: none on any axis (verified here).**

- In every file I examined, the pre-event mean of each axis was within ±0.15 gal. For example:
  - `006` in 2018: x 0.098, y 0.041, z −0.009.
  - `d11199910e51` in 2020: −0.024, 0.070, 0.132.
  - `3ef3d787af85` (Puerto Rico): 0.05, 0.14, −0.11.
- No axis carries the ≈980 gal of 1 g.
- **ESP32 mechanism:** at boot, `calibrateSensor(20)` averages 20 FIFO reads and writes the average into the ADXL355 offset-trim registers ([Adxl355.cpp L312–376][fw-adxl], `setTrim` [L282–302][fw-adxl]). It is called with the comment "This has been increased to make traces start closer to zero" ([main.cpp L216][fw-main]).
- **Legacy mechanism:** the Raspberry Pi firmware is not public, so how it removes the offset is **UNVERIFIED**.
- OpenEEW's seismology detector still removes the mean before STA/LTA (`tr.detrend(type="constant")`, see §6). Do the same.

**Sample rates by generation:**

| Generation | IDs | Coverage | `sr` | Samples per row | Row span (nominal) | Sources |
|---|---|---|---|---|---|---|
| Legacy Grillo (Raspberry Pi 3b + ADXL355) | numeric | Mexico 2017-11 → 2022-06, Chile 2018-03 → 2022-06, Costa Rica 2019-08 → 2021-02 | 31.25 | 32 | 1.024 s | "The sensor sampling rate can be configured to 31.25 or 125 Hz"; "The Grillo instrument uses a Raspberry Pi 3b"; "They transmit live, 32 samples-per-second data streams" ([paper p6 L125–126, p7 L127, p8 L150–151][paper]) |
| OpenEEW ESP32 board (ADXL355) | 12 hex digits | Mexico 2020-05 → 2021-03, Puerto Rico 2020-05 → 2021-05, New Zealand 2020-08 → 09 | 125.0 | 32 | 0.256 s | Firmware supports 31 or 125: `Adxl355SampleRate = 31; // Reporting Sample Rate [31,125]` ([main.cpp L91, L835–847][fw-main]). Verified here in Mexico, Puerto Rico and New Zealand files. |

The README's "The length of the arrays, typically 32 per second, is independent of the sample rate `sr`" ([L40][dr-fields]) is only right for 31.25 Hz devices. At 125 Hz there are 4 rows of 32 per second.

**Observed row spacing.** The median `device_t` step between rows was verified here:

| Period and generation | Median step | Delivered rate |
|---|---|---|
| Legacy, Mexico, **2017-12-15 to at least 2018-03-15** (9 of the 10 devices checked on 2018-02-16, and `006` on 2017-12-15 and 2018-03-15) | **1.064–1.065 s** | 30.05 samples/s, against `sr` 31.25 |
| The tenth device on 2018-02-16 (`010`) | 1.044 s | 30.65 samples/s |
| Legacy, Mexico from 2018-04-16 (2018–2021), Chile (2018-04 to 2020) and Costa Rica (2020) | 1.021–1.029 s | 31.1–31.3 samples/s |
| ESP32 boards | 0.253–0.256 s | 125–126 samples/s |

Before mid-April 2018, consecutive Mexican rows therefore leave a gap of about 41 ms, or the true rate was lower than labelled. Which of the two is **UNVERIFIED**.

**How timestamps map to samples.**

- The docs give the rule: "subtracting from the timestamp a multiple of `1/sr` based on the array index value" ([data/README.md L46][dr-ts]).
- The package implements it as `return ref_t - ((1/sr)*(num_samples - 1 - idx))` ([record.py L41][py-record]); index `n−1` is the last sample, at `device_t`.
- Which reference to use:
  - The README says "we suggest to use `cloud_t` as the more reliable measurement timestamp" ([L42][dr-ts]).
  - The 2020 docs say "New sensors typically include a GPS module and so the device_t is preferable over cloud_t" ([historic-data][doc-hist]). However, the ESP32 board actually uses NTP: "we have opted to use NTP as a default for timekeeping" ([openeew-sensor README L28][sensor]). Its firmware computes `device_t = NTP_timestamp + (timeNow - time_since_NTP) / 1000000 + 0.015` ([main.cpp L540][fw-main]).
- What I observed:
  - Legacy devices: the median `cloud_t − device_t` per device was between −0.36 and +0.78 s, with about ±0.2 s of jitter. Device `015` on 2018-02-16 was **+1948 s** off, because its own clock was wrong.
  - ESP32 boards: the median was about 1.5 s (range 1.05–6.4 s), and about 75% of rows share their `cloud_t` with other rows, because uploads arrive in batches of about 4.
- **Recommendation (mine):** use `device_t + median_per_device(cloud_t − device_t)` as `ref_t`. In the 2021 test this gave uniform 32 ms spacing: device `004` had a maximum step of 0.032 s. Anchoring on raw `cloud_t` gave the same device spurious gaps of up to 0.24 s.

**Gaps.** A missing file means the device was offline.

- The paper: "Data gaps are caused primarily by power and connectivity issues" ([p8 L156–157][paper]).
- Near-field devices often stop *during* strong shaking (verified here):
  - 2020-06-23: `005` and `007` stop at about +44 s after the origin.
  - 2021-09-08: `014` stops at +6.9 s, `008` at +10.9 s and `006` at +19.6 s.

**Which axis is vertical.** This matters because the Headstart trigger runs on the vertical axis.

| Devices | `devices.jsonl` | Other claims | Checks done here | Use |
|---|---|---|---|---|
| Legacy, Mexico (30) and Chile (11) | `"vertical_axis": "x", "horizontal_axes": ["y", "z"]` in **all** 36 Mexico and 13 Chile rows | Archived docs: "The vertical_axis and horizontal_axes fields are useful for certain calculations, such as Peak Ground Accelerations" ([historic-data][doc-hist]). The official notebook computes PGA from `horizontal_axes` ([notebook cell 25][py-nb]). | See below | **x** |
| Costa Rica `0001` | `"x"` | — | See below | **Unresolved.** The data suggest z. |
| ESP32 boards (12-hex IDs) | no rows | openeew-seismology: `vert_chan = "y"  # which channel is oriented in the vertical direction` ([params.py L23][seis-params]). Wiki: "installed … on a vertical wall with the USB and ethernet cables hanging from the bottom. This way the accelerometer is positioned correctly" ([Installation.md L18][wiki]). | See below | **y** (UNVERIFIED officially) |
| Conflicting claim | — | openeew-detection README: "two components are horizontal, x and y, and one vertical, z" ([README L106][det-readme]) | Contradicted by the checks for Mexico, Chile and the ESP32 boards | Ignore |

What the checks found, by row:

- **Legacy, Mexico and Chile:**
  - In all 30 Mexican device-windows checked, z's pre-event noise was 1.35–1.53× (median 1.46×) that of x and y. The paper says the out-of-plane "H2 component RMS is ~50% higher" ([p9 L175–179][paper]), so z is horizontal.
  - The S window is where horizontal motion dominates, so the vertical axis should have the lowest energy there. x had the lowest energy in 19 of 24 Mexican and 8 of 8 Chilean device-events.
  - The first P motion was largest on x at `006` (2018), `001` (2020) and `011` (2021).
- **Costa Rica `0001`:**
  - In both tested events (2020-08-24 M6.0 and 2020-09-04 M5.6), z has the *lowest* S-window energy and the highest P/S ratio.
  - In the M6.0, the P onset shows z 2.58 gal against x 0.56 and y 0.49.
  - z is still the noisier, out-of-plane axis (1.41×). If z is vertical, the board was mounted flat; that is an inference, not documented anywhere.
- **ESP32 boards:**
  - y dominates the P window and is the smallest axis in the S window at `3ef3d787af85` (Puerto Rico, 2020-12-24 M4.8) and at `d11199910e51` (Mexico, 2020-06-23 M7.4).
  - z is again the noisier axis (about 1.3–1.5× the noise of x and y, over whole 5-minute files).

How the S-window energy test works (crude, and mine): straight-ray travel times with vp 6.5 km/s and vs 3.7 km/s, RMS over [tP−0.5, tS−1] and [tS−0.5, tS+10], pre-origin mean removed. Note that both OpenEEW detectors run STA/LTA on **all three axes** (§6), so a vertical-only trigger is a Headstart design choice.

## 3. Device metadata: locations, versions, location at a date

**Fields.** From [data/README.md L62–71][dr-dev]: `country_code`, `device_id`, `latitude` and `longitude` ("to 2 decimal places", about 1 km), `effective_from`, `effective_to`, `is_current_row`, `vertical_axis` ("'x', 'y' or 'z' to specify which axis has vertical orientation") and `horizontal_axes`. There is **no device-version or firmware field.** The generation can only be told from the ID format and `sr`.

**Location at a date.**

- "The `effective_from` and `effective_to` are such that there is no overlap, so it is sufficient to check `effective_from <= Unix time <= effective_to`". The open end is "the Unix time corresponding to `9999-12-31T23:59:59Z`" (253402300799) ([L73–78][dr-eff]).
- The package does exactly this in `AwsDataClient.get_devices_as_of_date(date_utc)` ([aws.py L547–566][py-aws-asof]).
- The values are floats such as `1483228800.0`, despite the README's "integer Unix time".

**What the files contain** (verified here):

| File | Rows / devices | Last modified |
|---|---|---|
| Mexico | 36 rows / 30 devices | 2020-07-02 |
| Chile | 13 rows / 11 devices | 2019-05-22 |
| Costa Rica | 1 row / 1 device | 2019-08-23 |

- Moves are recorded as new rows. For example:
  - `016` moved from (17.14, −100.47) to (16.01, −97.45) on 2019-12-15.
  - `005` moved on 2018-03-22.
  - Chile `1000` moved on 2018-11-28.
- Records continue until 2022-06 but the metadata files stop in 2019–2020. Whether any device moved later is **UNVERIFIED**.
- **The ESP32 devices have no location anywhere in the bucket.** This covers Mexico `094330d18e77` and `d11199910e51`, both Puerto Rico devices and both New Zealand devices. OpenEEW's other location lists (`openeew-seismology/data/devices/device_locations.json` and `openeew-detection/input/devices/devices_locations.csv`) cover only numeric Mexican IDs.
- `sensor_locations.csv` at the bucket root (27 rows with place names) disagrees with `devices.jsonl`:
  - It lists `003` at 16.35, −98.05 ("Pinotepa Nacional, Oaxaca"), where `devices.jsonl` and the records use `004`.
  - It omits `000`, `025` and `033`.
  - Use `devices.jsonl`.

<details><summary>Per-device record coverage (UTC day partitions; verified here by listing every year, month and day prefix)</summary>

| Country | Device | Location(s) in devices.jsonl (lat, lon) | First UTC day | Last UTC day | Days with data |
|---|---|---|---|---|---|
| mx | 000 | 19.33, -99.18 | 2017-11-30 | 2018-11-19 | 338 |
| mx | 001 | 15.67, -96.5 | 2017-11-30 | 2020-09-10 | 995 |
| mx | 002 | 15.87, -97.07; 15.86, -97.07 | 2018-03-21 | 2021-06-24 | 872 |
| mx | 004 | 16.35, -98.05 | 2017-12-13 | 2022-06-16 | 1518 |
| mx | 005 | 16.22, -95.19; 16.44, -95.02 | 2017-11-30 | 2022-06-16 | 1440 |
| mx | 006 | 16.68, -98.4 | 2017-11-30 | 2022-06-16 | 1620 |
| mx | 007 | 16.45, -95.01; 16.32, -95.24 | 2018-03-23 | 2020-09-16 | 665 |
| mx | 008 | 16.61, -98.98 | 2017-11-30 | 2022-06-16 | 1079 |
| mx | 009 | 16.72, -99.12 | 2017-11-30 | 2021-06-25 | 1072 |
| mx | 010 | 16.8, -99.39; 16.79, -99.39 | 2017-11-30 | 2020-12-04 | 600 |
| mx | 011 | 16.84, -99.9 | 2017-11-30 | 2022-06-16 | 1581 |
| mx | 012 | 16.36, -94.19 | 2017-11-30 | 2018-07-16 | 194 |
| mx | 013 | 16.09, -93.75 | 2017-11-30 | 2022-05-25 | 1011 |
| mx | 014 | 16.87, -99.89 | 2017-11-30 | 2022-06-16 | 1515 |
| mx | 015 | 17.01, -100.09 | 2017-11-30 | 2020-09-13 | 976 |
| mx | 016 | 17.14, -100.47; 16.01, -97.45 | 2017-11-30 | 2022-06-16 | 993 |
| mx | 017 | 17.23, -100.63 | 2017-11-30 | 2022-05-16 | 743 |
| mx | 018 | 17.26, -100.88 | 2017-11-30 | 2020-08-14 | 591 |
| mx | 019 | 17.27, -101.05 | 2017-11-30 | 2022-03-30 | 476 |
| mx | 020 | 17.54, -101.28 | 2017-11-30 | 2022-03-22 | 1459 |
| mx | 021 | 17.64, -101.48 | 2017-11-30 | 2020-07-16 | 796 |
| mx | 022 | 17.64, -101.57 | 2017-12-01 | 2018-06-29 | 178 |
| mx | 023 | 17.65, -101.55 | 2017-11-30 | 2019-01-15 | 405 |
| mx | 024 | 17.98, -101.81 | 2017-12-20 | 2022-06-16 | 1419 |
| mx | 025 | 17.96, -102.2 | 2018-08-02 | 2018-08-02 | 1 |
| mx | 026 | 18.72, -98.78 | 2019-02-22 | 2020-03-03 | 63 |
| mx | 027 | 19.05, -98.27 | 2019-10-09 | 2020-08-17 | 261 |
| mx | 029 | 18.96, -99.24 | 2019-10-26 | 2020-05-05 | 193 |
| mx | 033 | 18.93, -99.2 | 2020-06-25 | 2022-04-18 | 623 |
| mx | 999 | 16.01, -97.45 | 2018-03-23 | 2019-08-15 | 455 |
| mx | 094330d18e77 | none (no metadata row) | 2020-05-31 | 2021-02-02 | 29 |
| mx | d11199910e51 | none (no metadata row) | 2020-05-31 | 2021-03-15 | 197 |
| cl | 1000 | -33.05, -71.62; -33.4, -71.69 | 2018-03-07 | 2022-06-16 | 1035 |
| cl | 1001 | -32.79, -71.53 | 2018-03-07 | 2018-12-01 | 270 |
| cl | 1002 | -33.4, -71.69 | 2018-03-07 | 2018-07-20 | 31 |
| cl | 1003 | -33.58, -71.61 | 2018-03-07 | 2022-03-03 | 1411 |
| cl | 1004 | -33.96, -71.87 | 2018-03-07 | 2018-11-17 | 230 |
| cl | 1005 | -33.36, -71.67 | 2018-07-07 | 2019-06-05 | 305 |
| cl | 1006 | -33.96, -71.82 | 2018-07-07 | 2018-12-11 | 103 |
| cl | 1007 | -32.73, -71.41 | 2018-07-07 | 2018-12-04 | 108 |
| cl | 1008 | -32.96, -71.55 | 2018-07-07 | 2020-06-15 | 558 |
| cl | 1009 | -33.47, -70.57 | 2018-07-16 | 2018-11-27 | 91 |
| cl | 1010 | -33.39, -70.55 | 2018-07-16 | 2018-09-17 | 2 |
| cr | 0001 | 9.93, -84.05 | 2019-08-23 | 2021-02-26 | 475 |
| pr | 3ef3d787af85 | none (no metadata row) | 2020-05-31 | 2021-01-03 | 181 |
| pr | db0f06aa9270 | none (no metadata row) | 2020-07-15 | 2021-05-21 | 294 |
| nz | 986e02e213f9 | none (no metadata row) | 2020-08-29 | 2020-09-07 | 10 |
| nz | ae831f2ed630 | none (no metadata row) | 2020-08-12 | 2020-08-14 | 3 |

"Days with data" counts day folders that contain at least one hour. It does not count complete days.
</details>

## 4. License of the data

**What the owner says** (quoted exactly):

- The license section of `openeew/openeew/README.md` ([L65–69][readme-lic]): "This project is licensed under the Apache Software License, Version 2, unless otherwise stated. … OpenEEW data on AWS is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)." A badge on [L3][readme] reads "License-CC BY SA 4".
- `openeew/openeew/data/README.md` ([L80–81][dr-lic]): "## License / OpenEEW data is licensed under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)." The same sentence has been there since the file was created (commit `b2a2cab`, 2019-04-02; verified in versions `b2a2cab`, `0c74ae1` and `127c5f3`).
- The registry defers to that section. The YAML says "License: https://github.com/openeew/openeew#license" ([L22][regyaml]), and the rendered page shows the same link ([registry page][reg]).
- The repository's `LICENSE` file is the Apache 2.0 text, which covers the code. `openeew-python`, `-detection`, `-firmware` and `-sensor` are Apache-2.0 as well.

**Verdict.** **Yes**, recordings can be redistributed inside an Apache-2.0 GitHub repository, but **only as CC BY-SA 4.0 material**. They cannot be relicensed as Apache-2.0. The obligations come from the [CC BY-SA 4.0 legal code][cc]:

- **§3(a)(1)(A):** "retain the following if it is supplied by the Licensor":
  - identification of the creator(s) "in any reasonable manner requested by the Licensor",
  - "a copyright notice",
  - "a notice that refers to this Public License",
  - "a notice that refers to the disclaimer of warranties",
  - "a URI or hyperlink to the Licensed Material to the extent reasonably practicable".

  Grillo supplies only a creator name: "ManagedBy: Grillo" ([registry YAML L11][regyaml]) and "Authors: Grillo – Initial work" ([README L59–61][readme]). I found no copyright notice and no requested attribution string. Whether one exists elsewhere is **UNVERIFIED**.
- **§3(a)(1)(B):** "indicate if You modified the Licensed Material".
- **§3(a)(1)(C):** "indicate the Licensed Material is licensed under this Public License, and include the text of, or the URI or hyperlink to, this Public License".
- **§3(a)(2):** this can be satisfied "by providing a URI or hyperlink to a resource that includes the required information".
- **§3(b) ShareAlike:** if you share *Adapted Material*, "The Adapter's License You apply must be a Creative Commons license with the same License Elements, this version or later, or a BY-SA Compatible License". Also, "You may not offer or impose any additional or different terms or conditions on … Adapted Material".
- **§4:** if Sui Generis Database Rights apply, including "all or a substantial portion of the database contents" makes your database Adapted Material.

**What ShareAlike does not reach.** It attaches to adapted *data*, not to separate Apache-2.0 code that reads it. Whether trimming windows, re-timestamping or converting to CSV counts as "Adapted Material" is a legal question I cannot settle (**UNVERIFIED**; not legal advice). The safe course is to treat it as adapted and keep it under CC BY-SA 4.0.

**Suggested practice (mine):**

- Keep the data in its own directory with a `LICENSE` (or link) for CC BY-SA 4.0 and an attribution note, and say in the root README that this directory is not Apache-2.0. A possible note: "Accelerometer data: OpenEEW / Grillo, AWS Open Data bucket s3://grillo-openeew (https://registry.opendata.aws/grillo-openeew/), licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Modified: 5-minute windows extracted, re-timestamped, converted to CSV."
- Optionally cite the dataset paper ([Kuna, Melgar & Meira, EarthArXiv, CC BY 4.0][paper]).

**Precedent, not a grant.** OpenEEW's own Apache-2.0 repositories ship verbatim archive files without a separate data license file in those directories, at least in the trees I listed. For example, `openeew-seismology/data/2018_2_16/006/35.jsonl` is 230,792 B, the same size as the S3 object. Others are in `openeew-detection/input/2018_7.2/*`.

## 5. Significant earthquakes with recordings

**Coverage by country** (verified here; full table in §3):

| Country | Devices | First data (UTC) | Last data (UTC) |
|---|---|---|---|
| Mexico, legacy | 30 | 2017-11-30 23:55 | 2022-06-16 (8 devices reach it) |
| Mexico, ESP32 | 2 | 2020-05-31 | 2021-03-15 |
| Chile | 11 | 2018-03-07 | 2022-06-16 (`1000`); `1003` to 2022-03-03; the rest end in 2018–2020 |
| Costa Rica | 1 (`0001`) | 2019-08-23 | 2021-02-26 |
| Puerto Rico | 2 | 2020-05-31 | 2021-05-21 |
| New Zealand | 2 | 2020-08-12 | 2020-09-07 (13 days in total) |

The README says "OpenEEW data, dating back to 1 December 2017" ([data/README.md L2][dr]).

**M7+ in Mexico.** Origins are from [USGS ComCat][usgs]. I checked files for every metadata-valid device and downloaded windows from 60 s before to 240 s after the origin. "Nearest with data" uses the USGS epicenter. PGA is the peak after removing the pre-event mean; horizontal PGA is \|(y, z)\|.

| Event (USGS id) | Origin UTC | Devices with files / metadata-valid | Nearest with data (distance: horizontal / vertical PGA, gal) | Notes |
|---|---|---|---|---|
| M7.2 Pinotepa (`us2000d3km`) | 2018-02-16 23:39:39.28 | 16 / 25 | 006 (56 km): 186 / 91; 008 (110 km): 30 / 18; 009 (127 km): 51 / 20; 010 (157 km): 37 / 16; 001 (177 km): 13 / 7 | Every device with data has full windows; the paper counts 15 stations. The closest device, `004` (8.6 km), has none. The tutorial says: "the closest station to the epicenter was 004, but unfortunately this device was not sending data at the time" ([analyze-historic][doc-analyze]). Rows are spaced 1.065 s (§2). My PGAs match the official notebook within 3% (006: 185.8 vs 185.7) ([notebook cell 26][py-nb]). |
| M7.4 Oaxaca / La Crucecita (`us6000ah9t`) | 2020-06-23 15:29:04.35 | 14 / 27, plus ESP32 `d11199910e51` (location unknown) | 001 (58 km): 176 / 84; 007 (95 km): 179 / 70 (stops at +44 s); 002 (114 km): 112 / 45; 005 (122 km): 155 / 118 (stops at +44 s); 004 (224 km): 21 / 12 | `008` and `009` stop at +30 s, before the waves arrive, so 12 devices recorded shaking. That matches the paper: "The Grillo network recorded both earthquakes at 15 and 12 stations, respectively" ([p12 L240–241][paper]). |
| M7.0 Acapulco (`us7000f93v`) | 2021-09-08 01:47:47.44 | 11 / 28 | **011 (20 km): 463 / 121, complete 5 min**; 014 (17 km): 208 / 104 (stops at +6.9 s); 020 (175 km): 18 / 7.5; 004 (193 km): 20 / 12; 033 (228 km): 27 / 9 (stops at +94 s) | `006` and `008` stop before the waves arrive, so 9 devices recorded shaking. This is the best near-field strong-motion record among the events I checked. |
| M7.6 Michoacán (`us7000i9bw`) | 2022-09-19 18:05:08 | **0: after the archive ended** | — | Not available |

**Other regions and events** (same method):

| Event (USGS id) | Origin UTC | Devices with data (distance: peak \|a\|, gal) |
|---|---|---|
| Mexico M6.0 (magnitude from openeew-seismology `events.txt`; USGS lists it below M6; aftershock of the M7.2) | 2018-02-19 06:56:58 | 006 (82 km), 008, 001, 009, 014, 011 (full) |
| Mexico M6.7 Chiapas (`us2000jbub`) | 2019-02-01 16:14:12 | Nearest is 007 (350 km) |
| Chile M6.2 (`us2000dxfc`) | 2018-04-10 10:19:34 | 1001 (196 km): 25; 1000 (225 km): 21; 1003, 1004 |
| Chile M6.7 Coquimbo (`us2000j6hy`) | 2019-01-20 01:32:52 | 1008 (325 km): 4; 1005, 1000, 1003 (370–394 km) |
| **Chile M6.8 offshore San Antonio (`us60004yps`)** | 2019-08-01 18:28:07 | **1003 (98 km): 78 (z)**; 1008 (158 km): 4 |
| Chile M6.7 (`us70005nie`) | 2019-09-29 15:57:53 | 1003 (254 km): 15; 1008 |
| Chile M6.1 (`us6000crcq`) | 2020-11-22 00:54:56 | 1003 (175 km): 34; 1000 (184 km): 3 |
| **Costa Rica M6.0 Jacó (`us7000bcbv`)** | 2020-08-24 21:51:09 | **0001 (75 km): 20** |
| Costa Rica M5.7 (`us6000dcx1`) | 2021-01-29 12:41:38 | No data |
| Puerto Rico M5.3 (`pr2020185017`) | 2020-07-03 20:49:45 | **No data from either Puerto Rico device** |
| Puerto Rico M4.8 (`pr2020359052`) | 2020-12-24 16:56:39 | 3ef3d787af85: 32; db0f06aa9270: 2 (no locations) |
| Puerto Rico M4.5–5.0 | 2020-08-07, 2020-11-18, 2020-12-24 17:33, 2021-02-06, 2021-03-09 | Both devices or one of them (files exist) |

Puerto Rico data begin on 2020-05-31, so earlier Puerto Rico events are not covered. I did not search for New Zealand events.

**Event lists and examples that OpenEEW itself publishes:**

- **openeew-python notebook** [`notebooks/exploring_openeew_data.ipynb`][py-nb]:
  - The 2018-02-16 M7.2, using the SSN epicenter `{'latitude': 16.218, 'longitude': -98.0135, 'date_utc': '2018-02-16 23:39:39'}` (cell 6).
  - Devices as of that date (cell 13).
  - A PGA-by-device table for 16 devices, from `006` at 185.7 gal down to `023` at 2.4 gal (cell 26).
- **The openeew.com tutorial "analyze-historic"** ([Wayback 2021-04-11][doc-analyze]) covers the same event and device IDs.
- **openeew-detection `input/`** ([tree][det-tree]):
  - `2018_7.2/`: 16 stations (`000 001 006 008–018 020 023`), files `35.jsonl` and `40.jsonl`.
  - `2020_7.4/`: 13 stations (`001 002 004 005 006 008 009 010 011 014 015 020 024`), only `25.jsonl`.
- **openeew-seismology `data/`** ([SWH snapshot][seis-rev]):
  - 17 event folders (the README says "The data from 16 intermediate-to-major earthquakes is stores in data/ folder", [README L29][seis-readme]): `2017_12_15 2017_12_16 2017_12_25 2018_1_8 2018_1_29 2018_2_16 2018_8_12 2018_8_22 2018_9_25 2019_3_9 2020_1_11 2020_1_24 2020_1_29 2020_1_30 2020_3_30 2020_6_23 2020_7_2`.
  - [`events.txt`][seis-events]: 4,086 Mexican events, M3.5–7.4, from 2017-12-01. The catalog it came from is not stated; the IDs and magnitudes look like SSN's, which is **UNVERIFIED**.
  - [`at_least_3.txt`][seis-atl3]: events detected by at least 3 stations under three station configurations, for example `2018-02-16 23:39:39.0000 16.218 -98.013 7.2 8146 5` and `2020-06-23 15:29:03.0000 15.784 -96.12 7.4 56217 5 1592926143`.
- **The paper:** "The network has recorded 722 events in the M 3.5-7.4 range … and the entire 1.1 TB dataset is openly available" ([p8 L154–155][paper]).
- **The registry's two blog tutorials** ("Analyzing a magnitude 7.2 earthquake in Mexico using Python"; "Detect earthquakes in Chile in real time") are on `blog.grillo.io`, which no longer resolves (2026-11-29). Their content is **UNVERIFIED**.

## 6. The `openeew` package and OpenEEW detection code

### `openeew` Python package (data client only, no detector)

- **Package:** `pip install openeew`. The latest PyPI release is **0.5.0** (2019-08-09). It requires `pandas` and `aioboto3`, and is Apache-2.0 ([PyPI][pypi]; [setup.py][py-setup]).
- **Detection:** the README lists "Detection algorithms" and says "More features will be coming soon" ([README.rst L17–25][py-readme]). Neither the release nor GitHub `main` contains any detection code.

**API** (GitHub `main` @ `c3788d5`; the 0.5.0 release differs only in minor ways):

- `AwsDataClient(country_code, s3_client=None)`. It builds an anonymous boto3 client unless you pass one ([aws.py L237–260][py-aws-init]). `country_code` is a settable property.
- `get_filtered_records(start_date_utc, end_date_utc, device_ids=None)` returns a list of record dicts whose `cloud_t` lies within [start, end] inclusive ([aws.py L446–502][py-aws-filter]). Dates are `'%Y-%m-%d %H:%M:%S'` in UTC.
  - With no `device_ids`, it lists every device under the country.
  - It lists each day prefix, picks the 5-minute keys, and downloads them concurrently with aioboto3.
- `get_devices_full_history()`, `get_current_devices()` (filters on `is_current_row`) and `get_devices_as_of_date(date_utc)` ([aws.py L504–566][py-aws-asof]).
- `openeew.data.df.get_df_from_records(records, ref_t_name='cloud_t', ref_axis='x')` returns a DataFrame with one row per sample. It adds `sample_t` (rounded to ms), sorted by `['device_id', 'sample_t', 'device_t']` ([df.py L21–58][py-df]). In 0.5.0 the signature is `(records, ref_t_name='cloud_t')`.
- `openeew.data.record.get_sample_t(ref_t, idx, num_samples, sr)` ([record.py L18–41][py-record]).

**Caveats** (verified here):

- In 0.5.0, `device_ids` must be a **list**. That version does `_device_ids = device_ids or …; for d in _device_ids`, so a string would be iterated character by character. Accepting a string is listed as "Unreleased" in the [CHANGELOG][py-changelog].
- `get_filtered_records` calls `asyncio.get_event_loop()` ([aws.py L483][py-aws-filter]; L348 in 0.5.0). On Python 3.14.0 that call raises `RuntimeError: There is no current event loop` when no loop is set. I verified this with a bare call, not by running the package. Call `asyncio.set_event_loop(asyncio.new_event_loop())` first, or use an older Python.

### openeew-detection: "Earthquake detection for OpenEEW sensors"

- The upstream repository `github.com/openeew/openeew-detection` now returns 404. Software Heritage has no snapshot of it; its 2024 visits found the repository already gone.
- Its last upstream commit, `02319dab4227` ("Merge pull request #83 …", 2021-03-08), survives in the GitHub fork network ([tree][det-tree]). That commit's history has 188 commits, the same count the upstream page showed in its Wayback snapshot ([2022-12-06][det-wayback]).
- Whether this code was Grillo's production detector is **UNVERIFIED**.

[`openeew/detection.py` L14–17][det-detection]:

```python
# trigger parameters
long_window = 11
short_window = 1
trigger_level = 3
```

[`openeew/detection.py` L66–84][det-detection] works on the last 11 messages per device; the main loop trims each device's inbox to 11 at L124–129. The windows are in samples: `n` is the number of samples per message, 32 for this data, so the STA is 1 s and the LTA 11 s at 31.25 Hz.

```python
n = len(traces["x"])
x = _x[-n * long_window :]
...
x_sta_lta = sta_lta(numpy.array(x), short_window * n, long_window * n)
y_sta_lta = sta_lta(numpy.array(y), short_window * n, long_window * n)
z_sta_lta = sta_lta(numpy.array(z), short_window * n, long_window * n)
ttimes_x = trigger_time(x_sta_lta, numpy.array(t), trigger_level)
```

[`openeew/trigger.py` L27–49][det-trigger] is a classic STA/LTA on the squared signal, with no filtering and no mean removal:

```python
sta = np.cumsum(x ** 2)
...
sta[nsta:] = sta[nsta:] - sta[:-nsta]
sta /= nsta
lta[nlta:] = lta[nlta:] - lta[:-nlta]
lta /= nlta
sta[: nlta - 1] = 0
```

- On a trigger, PGA is taken as `(x ** 2 + y ** 2 + z ** 2) ** 0.5` over the window and published to `/pga-trigger` ([detection.py L86–109][det-detection]).
- `multi_station.py` is a stub that only prints incoming messages ([L56–62][det-multi]).
- `mqtt.py` labels the 8-field archive format "jsonl from rp sensors" ([L57–67][det-mqtt]). "rp" is presumably Raspberry Pi; that reading is an inference.

### openeew-seismology: STA/LTA, then magnitude from Pd and location

- The upstream repository now returns 404. It was archived by Software Heritage on 2023-07-16; `main` there is revision `0e9f0cf` (2021-08-17) ([SWH][seis-rev]).
- The README: "The detection is using one of the following methods: STA/LTA … and ML … Currently, I recommend using STA/LTA" ([L51][seis-readme]).

[`params.py` L14–26][seis-params]:

```python
det_type = "stalta"  # 'stalta' or 'ml' for machine learning
STA_len = 1  # STA length in samples
LTA_len = 8  # LTA length in samples
array_samp = 352  # must be >= STA_len+LTA_len for 'stalta', or 300 for 'ml'
STALTA_thresh = 3  # threshold for STA/LTA
max_std = 0.08  # detect only if the STD of LTA window is under this value
no_det_win = 60  # window without new detections after a detection
vert_chan = "y"  # which channel is oriented in the vertical direction
```

[`src/detection.py` L74–121][seis-det] runs on every channel (`for channel in ["x", "y", "z"]`):

```python
# tr.filter("highpass", freq=0.2)
tr.detrend(type="constant")
tr_orig = tr.copy()
std = np.std(tr_orig.data[: int(STA_len * sr)])
tr.trigger("recstalta", sta=self.params["STA_len"], lta=self.params["LTA_len"])
(ind,) = np.where(tr.data > STALTA_thresh)
... if (past_detections.shape[0] == 0) & (std <= self.params["max_std"]):
```

- **The windows are seconds, not samples.** ObsPy's `Trace.trigger` says "Arguments `sta` and `lta` (seconds) will be mapped to `nsta` and `nlta` (samples) by multiplying with sampling rate of trace" and does `int(options.pop(key) * spr)`. The repository pins `obspy==1.2.2` ([ObsPy 1.2.2 trace.py L1559, L1629][obspy]; [requirements.txt][seis-req]).
- So the STA is 1 s and the LTA 8 s. They are recursive (exponential) averages of `a²` ([ObsPy recursive_sta_lta_py][obspy-trig]). The trigger fires at STA/LTA > 3.
- The noise gate uses the std of the *first 1 s* of the buffer (≤ 0.08 gal), even though the comment says "LTA window".
- After a detection, the device is locked out for 60 s.
- **Station magnitude** ([detection.py L169–207][seis-det]):
  1. double integration (`np.cumsum` twice),
  2. a 4th-order Butterworth band-pass from 0.2 to 3 Hz,
  3. the Hilbert envelope,
  4. the peak over 1, 2 … 9 s windows,
  5. evaluated on `vert_chan`, which is `y`.
- **Association:** `ndef_min = 4` stations, `assoc_win = 2` s. **Location:** a Bayesian grid search on iasp91 travel times ([params.py L5–12, L33–57][seis-params]).
- **Replay:** `utils/simulate_traces.py` sorts the archive rows by `cloud_t` and sleeps the `cloud_t` differences between publishes ([L47–94][seis-sim]). That is real-time replay paced by `cloud_t`.

### Firmware on-device STA/LTA and the Node-RED PGA rule

- **Firmware** ([main.cpp L102–105, L168, L1452–1563][fw-main]): `int STA_len = 32;  // can change to 125`, `int LTA_len = 320; // can change to 1250` and `double thresh = 4.0;`.
  - The offset is the mean of the 352-sample queue.
  - STA and LTA are means of `abs(sample − offset)`, computed per axis.
  - When any axis reaches 4, the device sends 5 minutes of live data and 10 s of history.
  - `bool STALTAMODE = false;`, so by default the device streams continuously.
- **Node-RED README** ([L49–76][nr]): "Seismic activity of interest might exceed 3 gals". The code computes `gals = Math.sqrt( Math.pow(x,2) + Math.pow(y,2) + Math.pow(z,2) ); if( gals > 3 )`, and notes "+/- 0.3 gals is jitter".

**Takeaways for Headstart (mine):**

- OpenEEW's thresholds sit at STA/LTA 3–4.
- STA is about 1 s and LTA 8–11 s, or 32/320 samples at 31.25 Hz.
- Remove the DC offset first.
- Their detectors use all three axes; a vertical-only trigger must pick its axis per device (§2).

## 7. Practical sizing and fetching a window

**Sizes** (verified here from object listings and downloads):

| | 31.25 Hz legacy | 125 Hz ESP32 |
|---|---|---|
| One 5-minute file | ≈ 205–236 KB (≈ 280–294 rows × 730–890 B) | ≈ 0.91–1.0 MB (≈ 1,120–1,190 rows × 810–850 B) |
| Per device-minute | ≈ 40–47 KB | ≈ 185–200 KB |
| Per device-hour | ≈ 2.4–2.8 MB (e.g. `006`, 2018-02-16 hour 23: 2,771,526 B) | ≈ 11.3–11.6 MB (e.g. `d11199910e51`, 2020-06-23 hour 15: 11,621,128 B) |
| `gzip -9` | ≈ 5.5× smaller | ≈ 5.5× smaller |
| Same data as float32 ×3 axes (my arithmetic) | 22.5 KB/min | 90 KB/min |

**Fetching a 3–5 minute window around an origin for the 10 nearest devices:**

1. Get `devices/country_code=<cc>/devices.jsonl`, keep the rows with `effective_from ≤ t ≤ effective_to`, and sort them by great-circle distance to the epicenter.
2. For each device in that order, GET the 5-minute keys whose bucket overlaps `[t−pre, t+post+2 s]`. A 300 s window is normally 2 files.
   - A 404 means the device was offline, so move on to the next nearest.
   - Expect many misses. Only 11 of 28 metadata-valid devices had files at 2021-09-08 01:45, and 16 of 25 at the 2018 event.
3. Parse the JSONL and sort by (`cloud_t`, `device_t`). Expand each row into per-sample times with `ref_t − (n−1−i)/sr`, using `ref_t = device_t + median(cloud_t − device_t)`. Then clip to the window.
4. Optionally cross-check against `openeew-python`: `AwsDataClient('mx').get_filtered_records(start, end, ['006', ...])` followed by `get_df_from_records`. Note the Python 3.14 caveat in §6.

Tested here on the 2018, 2020 and 2021 events. It took 25–41 GETs (2 for each device probed, including offline ones) and about 24 s run sequentially. The script below is standard-library only:

<details><summary><code>fetch_window.py</code> (tested)</summary>

```python
"""Fetch a time window around an origin for the N nearest OpenEEW devices (stdlib only, no AWS account).
Usage: python3 fetch_window.py COUNTRY ORIGIN_UTC LAT LON OUTDIR [N=10] [PRE_S=60] [POST_S=240]
  e.g. python3 fetch_window.py mx 2021-09-08T01:47:47Z 16.9465 -99.753 out 10 60 240
Writes OUTDIR/<device_id>.csv with columns t_unix,x,y,z (gal)."""
import datetime as dt, json, math, os, sys, urllib.error, urllib.request

BUCKET = "https://grillo-openeew.s3.amazonaws.com/"

def get(key):  # anonymous HTTPS GET; None if the object does not exist
    req = urllib.request.Request(BUCKET + key, headers={"User-Agent": "headstart-fetch"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return None
        raise

def km(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def bucket_keys(country, dev, t0, t1):  # one key per 5-minute file overlapping [t0, t1] (files keyed by cloud_t)
    b = dt.datetime.fromtimestamp(t0, dt.timezone.utc).replace(second=0, microsecond=0)
    b -= dt.timedelta(minutes=b.minute % 5)
    while b.timestamp() <= t1:
        yield (f"records/country_code={country}/device_id={dev}/year={b:%Y}/month={b:%m}/"
               f"day={b:%d}/hour={b:%H}/{b:%M}.jsonl")
        b += dt.timedelta(minutes=5)

def main():
    country, origin_s, lat, lon, outdir = sys.argv[1:6]
    n = int(sys.argv[6]) if len(sys.argv) > 6 else 10
    pre = float(sys.argv[7]) if len(sys.argv) > 7 else 60
    post = float(sys.argv[8]) if len(sys.argv) > 8 else 240
    t = dt.datetime.fromisoformat(origin_s.replace("Z", "+00:00")).timestamp()
    t0, t1 = t - pre, t + post
    meta = [json.loads(l) for l in get(f"devices/country_code={country}/devices.jsonl").splitlines() if l.strip()]
    rows_at_t = [d for d in meta if d["effective_from"] <= t <= d["effective_to"]]  # location valid at origin
    rows_at_t.sort(key=lambda d: km(float(lat), float(lon), d["latitude"], d["longitude"]))
    os.makedirs(outdir, exist_ok=True)
    found = 0
    for d in rows_at_t:
        recs = []
        for key in bucket_keys(country, d["device_id"], t0, t1 + 2):  # +2 s: a row's cloud_t trails its samples
            body = get(key)
            if body:
                recs += [json.loads(l) for l in body.splitlines() if l.strip()]
        if not recs:
            continue  # device offline at that time: try the next nearest
        recs.sort(key=lambda r: (r["cloud_t"], r.get("device_t", 0)))  # order within a file is not guaranteed
        if all("device_t" in r for r in recs):  # device clock shifted onto the cloud clock
            lags = sorted(r["cloud_t"] - r["device_t"] for r in recs)
            off = lags[len(lags) // 2]
            ref = lambda r: r["device_t"] + off
        else:
            ref = lambda r: r["cloud_t"]
        samples = []
        for r in recs:  # per-sample time: ref_t - (n-1-i)/sr (openeew-python record.get_sample_t)
            m = len(r["x"])
            for i in range(m):
                ts = ref(r) - (m - 1 - i) / r["sr"]
                if t0 <= ts <= t1:
                    samples.append((ts, r["x"][i], r["y"][i], r["z"][i]))
        samples.sort()
        with open(os.path.join(outdir, d["device_id"] + ".csv"), "w") as f:
            f.write("t_unix,x,y,z\n")
            f.writelines(f"{s[0]:.3f},{s[1]},{s[2]},{s[3]}\n" for s in samples)
        dist = km(float(lat), float(lon), d["latitude"], d["longitude"])
        print(f"{d['device_id']} {dist:6.1f} km vertical={d['vertical_axis']} sr={recs[0]['sr']} samples={len(samples)}")
        found += 1
        if found == n:
            break

if __name__ == "__main__":
    main()
```

For the M7.0 on 2021-09-08 it found 014, 011, 008, 006, 020, 004, 033, 024, 016 and 005. Device `011` returned 9,288 samples spaced 32.0 ms apart from −60 s to +240 s.
</details>

The script relies on `devices.jsonl`, so it cannot place the ESP32 devices in Mexico, Puerto Rico or New Zealand. For those, pass the IDs yourself; they have no location.

---

## Open uncertainties

1. **The vertical axis of the ESP32 (12-hex) devices** is not in any metadata. The evidence points to y: the seismology code's `vert_chan = "y"`, a wall-mount instruction, and P/S behaviour at 2 devices. This is UNVERIFIED by the owner.
2. **Costa Rica `0001`:** the metadata say `x`, but two earthquakes behave as if z is vertical. Perhaps the sensor was mounted flat and the metadata hold a default. This is UNVERIFIED.
3. **Legacy Mexican timing before about 2018-04:** rows are 1.065 s apart, against 1.024 s implied by `sr` = 31.25 × 32 samples. It is unknown whether samples are missing or the true rate was about 30.05 Hz. Pick one interpretation for the 2018 M7.2 replay and document it.
4. **How the legacy firmware removes gravity and offset.** The Raspberry Pi software is not public. That the offset is gone was verified in the data; the mechanism was not.
5. **Locations of the ESP32 devices:** none are published. **Metadata staleness:** the metadata files were last modified 2019–2020 while data run to 2022-06, so moves after that are unknown.
6. **`sensor_locations.csv`** contradicts `devices.jsonl` (`003` versus `004`, and missing devices). It is unclear which list the owner considers authoritative; `devices.jsonl` matches the record keys.
7. **Licensing details:** whether trimmed or converted windows are "Adapted Material", and whether sui generis database rights apply. I found no requested attribution string or copyright notice. This is not legal advice.
8. **Whether the archive will ever resume.** The registry still says it updates every 5 minutes, but nothing exists after 2022-06-16.
9. **The source catalog of `openeew-seismology/data/events.txt`** is not stated (it looks like SSN).
10. **The content of the registry's Grillo blog tutorials:** the domain no longer resolves.
11. **Bucket size today:** not re-measured. The paper gives 1.1 TB as of about 2020.
12. **The stray `records/device_id=<12-hex>/` prefixes:** undocumented, with slightly different bucket boundaries.

## Sources

All were accessed on 2026-11-29. GitHub links are pinned to the commits that were read.

- [bucket]: anonymous S3 API at `https://grillo-openeew.s3.amazonaws.com/` (ListObjectsV2, GET, HEAD), checked with curl, AWS CLI 2 `--no-sign-request` and boto3 `UNSIGNED`.
- [reg] [AWS Registry of Open Data: OpenEEW](https://registry.opendata.aws/grillo-openeew/), and [regyaml] [datasets/grillo-openeew.yaml @ b1a5b70](https://github.com/awslabs/open-data-registry/blob/b1a5b7082c4d078325c7f6a1884280d4daa36d32/datasets/grillo-openeew.yaml).
- [readme] [openeew/openeew README.md @ a23ba77](https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/README.md); [dr] [data/README.md @ a23ba77](https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md).
- [doc-hist] [openeew.com/docs/historic-data (Wayback 2020-09-18)](https://web.archive.org/web/20200918125748/https://openeew.com/docs/historic-data); [doc-analyze] [openeew.com/docs/analyze-historic (Wayback 2021-04-11)](https://web.archive.org/web/20210411214305/https://openeew.com/docs/analyze-historic/).
- [py] [openeew/openeew-python @ c3788d5](https://github.com/openeew/openeew-python/tree/c3788d5c21d9654c01b349da683e08bd4c869e37); [pypi] [PyPI openeew 0.5.0](https://pypi.org/project/openeew/0.5.0/) (sdist inspected).
- [det-tree] [openeew-detection at upstream commit 02319da (fork network)](https://github.com/Aquijada52/openeew-detection/tree/02319dab422764b0e805b92010218d30d0d0c158); [det-wayback] [upstream page, Wayback 2022-12-06](https://web.archive.org/web/20221206013212/https://github.com/openeew/openeew-detection).
- [seis-rev] [openeew-seismology on Software Heritage, rev 0e9f0cf (visit 2023-07-16)](https://archive.softwareheritage.org/swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19).
- [fw] [openeew/openeew-firmware @ 71f8fae](https://github.com/openeew/openeew-firmware/tree/71f8faeb66747cdeb38db5590140e657c424246e); [sensor] [openeew-sensor README @ b1fae4e](https://github.com/openeew/openeew-sensor/blob/b1fae4e89ca090c37aefb8ce166741464834da3f/README.md); [wiki] [OpenEEW wiki: Installation (wiki commit f6dbee4)](https://github.com/openeew/openeew/wiki/Installation); [nr] [openeew-nodered README @ 8d0d214](https://github.com/openeew/openeew-nodered/blob/8d0d21438830454f3052013dc2db7aa76d11cfd2/README.md).
- [paper] V. M. Kuna, D. Melgar, A. Meira, "Evaluation of the Grillo sensor, a low-cost accelerometer for IoT-based Real-time seismology", EarthArXiv preprint, posted 2021-01-02, CC BY 4.0, [doi:10.31223/X5XS47](https://doi.org/10.31223/X5XS47) ([landing page](https://eartharxiv.org/repository/view/1945/)). Page and line numbers refer to the preprint PDF.
- [usgs] [USGS ComCat FDSN event service](https://earthquake.usgs.gov/fdsnws/event/1/); event pages are at `https://earthquake.usgs.gov/earthquakes/eventpage/<id>`.
- [obspy] [ObsPy 1.2.2 `obspy/core/trace.py`](https://github.com/obspy/obspy/blob/1.2.2/obspy/core/trace.py#L1629); [obspy-trig] [ObsPy 1.4.1 `obspy/signal/trigger.py`](https://github.com/obspy/obspy/blob/1.4.1/obspy/signal/trigger.py).
- [cc] [CC BY-SA 4.0 legal code](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en).

[reg]: https://registry.opendata.aws/grillo-openeew/
[regyaml]: https://github.com/awslabs/open-data-registry/blob/b1a5b7082c4d078325c7f6a1884280d4daa36d32/datasets/grillo-openeew.yaml
[readme]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/README.md
[readme-lic]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/README.md#L65-L69
[dr]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L1-L23
[dr-assign]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L48-L52
[dr-dev]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L54-L71
[dr-eff]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L73-L78
[dr-fields]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L27-L40
[dr-order]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L44
[dr-ts]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L42-L46
[dr-lic]: https://github.com/openeew/openeew/blob/a23ba7746f8b9b8c9bdbb85bb03c7a1256993496/data/README.md#L80-L81
[doc-hist]: https://web.archive.org/web/20200918125748/https://openeew.com/docs/historic-data
[doc-analyze]: https://web.archive.org/web/20210411214305/https://openeew.com/docs/analyze-historic/
[pypi]: https://pypi.org/project/openeew/0.5.0/
[py-setup]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/setup.py
[py-readme]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/README.rst#L17-L25
[py-changelog]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/CHANGELOG.rst#L7-L13
[py-aws-unsigned]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/aws.py#L252-L257
[py-aws-init]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/aws.py#L216-L260
[py-aws-filter]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/aws.py#L446-L502
[py-aws-asof]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/aws.py#L504-L566
[py-record]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/record.py#L18-L41
[py-df]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/src/openeew/data/df.py#L21-L58
[py-nb]: https://github.com/openeew/openeew-python/blob/c3788d5c21d9654c01b349da683e08bd4c869e37/notebooks/exploring_openeew_data.ipynb
[det-tree]: https://github.com/Aquijada52/openeew-detection/tree/02319dab422764b0e805b92010218d30d0d0c158
[det-wayback]: https://web.archive.org/web/20221206013212/https://github.com/openeew/openeew-detection
[det-readme]: https://github.com/Aquijada52/openeew-detection/blob/02319dab422764b0e805b92010218d30d0d0c158/README.md#L106
[det-detection]: https://github.com/Aquijada52/openeew-detection/blob/02319dab422764b0e805b92010218d30d0d0c158/openeew/detection.py#L14-L109
[det-trigger]: https://github.com/Aquijada52/openeew-detection/blob/02319dab422764b0e805b92010218d30d0d0c158/openeew/trigger.py#L15-L72
[det-multi]: https://github.com/Aquijada52/openeew-detection/blob/02319dab422764b0e805b92010218d30d0d0c158/openeew/multi_station.py#L56-L62
[det-mqtt]: https://github.com/Aquijada52/openeew-detection/blob/02319dab422764b0e805b92010218d30d0d0c158/openeew/mqtt.py#L57-L67
[seis-rev]: https://archive.softwareheritage.org/swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19
[seis-readme]: https://archive.softwareheritage.org/swh:1:cnt:99d6f071c10031a68d6a7349bc6593b36bc33fd2;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/README.md
[seis-params]: https://archive.softwareheritage.org/swh:1:cnt:9b80f0292aa33dca81ffce2fe8ae2bd710c61c05;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/params.py;lines=14-26
[seis-det]: https://archive.softwareheritage.org/swh:1:cnt:9920bd74b6b26e860132193ddb3d0b403f533f09;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/src/detection.py;lines=59-207
[seis-sim]: https://archive.softwareheritage.org/swh:1:cnt:3d9c106bee5a2fdfcdb112bd6748da68d2b2bd33;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/utils/simulate_traces.py;lines=47-94
[seis-req]: https://archive.softwareheritage.org/swh:1:cnt:24edae2214ef16379359c078b7915dbb3d9151b6;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/requirements.txt
[seis-events]: https://archive.softwareheritage.org/swh:1:cnt:03e8eb82bb104c09f8e621047a6984ff7db03460;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/data/events.txt
[seis-atl3]: https://archive.softwareheritage.org/swh:1:cnt:aa726963830f5ab4196e712bb89277ccfb0eb4ee;origin=https://github.com/openeew/openeew-seismology;visit=swh:1:snp:693370de1abf1f873fda65e111d81f7bd0250a19;anchor=swh:1:rev:0e9f0cfb73b00fb8e9de5a16573fe499a4ace19a;path=/data/at_least_3.txt
[fw-main]: https://github.com/openeew/openeew-firmware/blob/71f8faeb66747cdeb38db5590140e657c424246e/Main/src/main.cpp
[fw-adxl]: https://github.com/openeew/openeew-firmware/blob/71f8faeb66747cdeb38db5590140e657c424246e/Main/lib/Adxl355/Adxl355.cpp#L282-L376
[sensor]: https://github.com/openeew/openeew-sensor/blob/b1fae4e89ca090c37aefb8ce166741464834da3f/README.md#L28
[wiki]: https://github.com/openeew/openeew/wiki/Installation
[nr]: https://github.com/openeew/openeew-nodered/blob/8d0d21438830454f3052013dc2db7aa76d11cfd2/README.md#L49-L76
[paper]: https://doi.org/10.31223/X5XS47
[usgs]: https://earthquake.usgs.gov/fdsnws/event/1/
[obspy]: https://github.com/obspy/obspy/blob/1.2.2/obspy/core/trace.py#L1629
[obspy-trig]: https://github.com/obspy/obspy/blob/1.4.1/obspy/signal/trigger.py
[cc]: https://creativecommons.org/licenses/by-sa/4.0/legalcode.en
