# Restart on death only; latches live in actiond's shared memory

The supervisor restarts a process only when death notification reports it gone. There are no heartbeats.

actiond writes each latch into its own shared-memory object before it fires the action. A restarted actiond re-maps the object, so no action is lost or fired twice, and statusd only reads it.

The other processes restart cold:
- sensord resumes the replay at its wall-clock position.
- detectd re-arms after its warm-up. Its measured-shaking override works from the first sample.

Nothing restarts the supervisor.

## Considered options

- **Heartbeats** (the first spec). They would restart a deliberately starved advisor in a loop. During each restart, `posix_spawn()` blocks the supervisor at the child's priority.
- **Latches stored in statusd** (the first spec). The lowest-priority process held the critical state, and actiond blocked while writing to it.
- **Saving detectd's state for a warm restart.** It adds machinery for a short window, and in that window only the forecast is lost: the override keeps working.

## Consequences

- Check 6 covers every process except the supervisor.
- The video's crash shot kills actiond, whose recovery is complete.
