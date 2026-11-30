# Trusted-path servers receive on fixed-priority channels

detectd, actiond and the supervisor create their channels with `_NTO_CHF_FIXED_PRIORITY`, and every pulse is sent at an explicit priority.

On QNX 8.0 a server thread takes the priority of the last message or pulse it received, downward as well as upward, and keeps it after replying. Without the flag, a low-priority client could pull the trusted path below statusd and the shell. Such a client could be the advisor, the reset command or a heartbeat.

## Consequences

- The QNX evidence shows fixed-priority channels, not priority inheritance.
- Inheritance stays only where a server ranks below its clients (statusd).
