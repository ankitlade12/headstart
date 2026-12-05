/* Message passing on Headstart's channels (spec: System architecture, QNX features used;
 * ADR-0007): a server attaches a name to a fixed-priority channel, a client finds it by that name,
 * and the server's receive call answers everything that is not Headstart's own. QNX only. */
#ifndef HEADSTART_IPC_H
#define HEADSTART_IPC_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <sys/iofunc.h> /* before <sys/dispatch.h> (docs/research/qnx-8-platform.md, fact 18) */
#include <sys/dispatch.h>
#include <sys/neutrino.h>

#include "common/protocol.h"

/* Attaches name, under /dev/name/local/, to a new channel with a fixed priority, so the server
 * keeps its own priority whoever sends to it (ADR-0007). Returns NULL, with the reason on stderr,
 * if it cannot. */
name_attach_t *ipc_serve(const char *name);

/* Connects to the server attached at name, waiting up to timeout_s seconds for it to attach (or
 * attach again, after it died). Returns the connection, or -1 with the reason on stderr. */
int ipc_connect(const char *name, double timeout_s);

/* A client's connection to a server, by the server's name. */
typedef struct {
    const char *name;
    int coid;
} ipc_client;

/* Connects c to the server attached at name, waiting up to timeout_s seconds for it. Returns
 * false, with the reason on stderr, if it cannot. */
bool ipc_client_open(ipc_client *c, const char *name, double timeout_s);

/* Sends msg, of bytes, and waits for the reply, which has no data. If the server has died, it
 * waits up to timeout_s seconds in all for the supervisor to start it again and sends msg to the
 * new one, as often as the server dies in that time (ADR-0006: a restart never takes its clients
 * down). Sending again is safe because servers reply before they work (ipc_accept): a server that
 * died before replying never worked on the message. Returns false, with the reason on stderr, if
 * the message could not be delivered. */
bool ipc_send(ipc_client *c, const void *msg, size_t bytes, double timeout_s);

/* Waits on chid for the next pulse or whole message of Headstart's own (src/common/protocol.h)
 * and returns its rcvid, 0 for a pulse, with it in rx. A message is not replied to. Everything
 * else is answered here: a disconnect pulse detaches its connection, _IO_CONNECT is accepted, a
 * message of no Headstart type is refused with ENOSYS and a short one with EBADMSG. Returns -1,
 * with errno set, if receiving fails. */
rcvid_t ipc_next(int chid, hs_received *rx);

/* For the trusted path's servers: waits on chid for the next message of this type, copies it
 * into msg, which holds bytes, and replies to its sender at once, so the sender is never held
 * while the server works (spec: Servers reply at once). Pulses are dropped, and a message of
 * another type is refused with ENOSYS. Returns 0, or -1 with errno set if receiving fails or
 * bytes is not this type's size. */
int ipc_accept(int chid, uint16_t type, void *msg, size_t bytes);

#endif
