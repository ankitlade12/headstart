/* The Reset (GLOSSARY; ADR-0004): one command clears every latch and re-arms the trigger. It is a
 * pulse to detectd and one to actiond, each sent at the receiver's own priority (ADR-0007), so
 * the sender never waits on either. `hsctl reset` sends it, the supervisor sends it before a
 * replay that run_demo asks for, and statusd's reset devctl sends the same. QNX only. */
#ifndef HEADSTART_RESET_H
#define HEADSTART_RESET_H

#include <stdbool.h>

#define RESET_WAIT_S 5.0 /* how long a client's Reset waits for a restarting server */

/* Sends the reset pulse to detectd and to actiond. It first connects to both, waiting up to
 * timeout_s seconds for one that is being restarted, so that it sends both pulses or neither.
 * Returns false, with the reason on stderr, if it could not send both. */
bool reset_send(double timeout_s);

#endif
