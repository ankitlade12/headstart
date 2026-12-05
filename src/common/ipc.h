/* Message passing on the trusted path (spec: System architecture, QNX features used; ADR-0007): a
 * server attaches a name to a fixed-priority channel, a client finds it by that name, and the
 * server takes each message and replies at once, before it works on the message. QNX only. */
#ifndef HEADSTART_IPC_H
#define HEADSTART_IPC_H

#include <stddef.h>
#include <stdint.h>

#include <sys/iofunc.h> /* before <sys/dispatch.h> (docs/research/qnx-8-platform.md, fact 18) */
#include <sys/dispatch.h>
#include <sys/neutrino.h>

/* Attaches name, under /dev/name/local/, to a new channel with a fixed priority, so the server
 * keeps its own priority whoever sends to it (ADR-0007). Returns NULL, with the reason on stderr,
 * if it cannot. */
name_attach_t *ipc_serve(const char *name);

/* Connects to the server attached at name, waiting up to timeout_s seconds for it to attach.
 * Returns the connection, or -1 with the reason on stderr. */
int ipc_connect(const char *name, double timeout_s);

/* Waits on chid for the next whole message of this type (src/common/protocol.h), copies it into
 * msg, which holds bytes, and replies to its sender at once, so the sender is never held while
 * the server works (spec: Servers reply at once). Everything else that arrives is answered here:
 * a disconnect pulse detaches its connection, other pulses are dropped, _IO_CONNECT is accepted,
 * a message of another type is refused with ENOSYS and a short one with EBADMSG. Returns 0, or -1
 * with errno set if receiving fails or bytes is not this type's size. */
int ipc_receive(int chid, uint16_t type, void *msg, size_t bytes);

#endif
