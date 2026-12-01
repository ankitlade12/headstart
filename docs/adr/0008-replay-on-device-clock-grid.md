---
status: superseded by ADR-0009
---

# Recordings are replayed on a grid rebuilt from the device clock

The converter rebuilds each sample's time from the device clock, the way `model/fetch_data.py` does: `device_t` plus the device's median offset to the cloud clock. It then resamples onto a uniform 31.25 Hz grid, and sensord replays that grid on absolute deadlines.

Replaying at the rate in the record header would run the 2018 M7.2 recordings about 4% fast, because their rows arrive 1.065 s apart instead of 1.024 s.

Only legacy OpenEEW devices are used: 31.25 Hz, x axis vertical, with device locations in the metadata.

## Considered options

- **Trust the header's sample rate.** That compresses time by 4%, about 0.5 s on the 2018 seconds gained.
- **First decide whether the 2018 rows hide missing samples or a slower clock.** A test on the data was inconclusive. The two readings differ by at most 41 ms within a row, below the timing of any decision.

## Consequences

- A gap longer than 0.5 s ends a recording at that point.
- Recordings that stop during shaking are kept out of the forecast's training labels.
