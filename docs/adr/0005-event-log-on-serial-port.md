# Event lines go to their own serial port; there is no event-stream file or SSH bridge

Each process writes its event lines through `src/common/log.c` to slog2 and to the guest's second serial port. QEMU writes that port to a file on the Mac, and the dashboard bridge tails the file. The same file is the event log for the acceptance checks and the record in `docs/evidence`.

## Considered options

- **A blocking `/dev/headstart/events` stream read over SSH** (the first spec). The stream is the hardest part of a resource manager: deferred replies, waiting readers and unblock handling. SSH into the stock QNX 8.0 image also needs extra image fixes.
- **A Controls panel in the dashboard.** It needs a command path from the browser into the guest. The terminal shown in the video does the same job.

## Consequences

- statusd keeps `/dev/headstart/status` and the reset devctl.
- The waveform panel plots the recording, which is already on the Mac, aligned to the trigger line.
- Nothing on the target depends on the dashboard.
