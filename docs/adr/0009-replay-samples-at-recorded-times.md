# Every sample is replayed as recorded, at its own device-clock time

This supersedes ADR-0008.

A replay file keeps every sample exactly as the sensor recorded it, with the sample's time rebuilt from the device clock (`device_t` plus the device's median offset to the cloud clock, as `model/fetch_data.py` does). sensord plays each sample at its own time, on absolute deadlines. Nothing is resampled.

## Considered options

- **Resample onto a uniform 31.25 Hz grid by linear interpolation** (ADR-0008).
  - It kept the timing right but cut peaks.
  - These recordings carry energy up to the sensor's 7.8 Hz low-pass, about four samples per cycle, and interpolating between samples flattened every peak that fell between grid points.
  - On the committed M7 recordings it cut every strong recording's peak, by 5% to 40% (2021 device 011: 445 to 269 gal).
  - Three recordings fell below the gas valve's measured trip level, and one reached the strong level 0.58 s later.
- **Trust the rate in the record header.** It runs the 2018 recordings about 4% fast, because their 32-sample rows arrive 1.065 s apart instead of 1.024 s.

## Consequences

- **Times within a recording are uneven at the row boundaries.** In 2018 the row boundaries hold 73 ms gaps; whether samples are missing there or the clock runs slow is unresolved. detectd's filters and windows count samples at the nominal rate, so in 2018 a window lasts up to 4% longer in time, which is below the resolution of any decision.
- **A gap longer than 0.5 s splits a recording.** The replay file keeps the stretch that holds the earthquake's origin.
- **A replay file starts at least 20 s before the origin,** so the trigger has warmed up before any wave arrives. A recording that cannot meet this is skipped.
- **The file is larger:** each row carries its time (16 bytes per sample instead of 12).
