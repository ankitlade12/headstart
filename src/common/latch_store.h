/* The latch store (spec: System architecture, "Latches survive a restart"; ADR-0006): actiond's
 * latches live in a shared-memory object, so a restarted actiond re-maps them and fires no action
 * twice, and statusd can read them without ever blocking actiond. QNX only. */
#ifndef HEADSTART_LATCH_STORE_H
#define HEADSTART_LATCH_STORE_H

#include "actiond/policy.h"

#define LATCH_STORE_NAME "/headstart_latches" /* /dev/shmem/headstart_latches */

typedef struct {
    latches latched;    /* written before each action's FIRE line */
    unsigned announced; /* ACTION_BIT flags: the actions whose FIRE line was written */
} latch_store;

/* Maps the latch store for actiond: on the first start since boot it is created with every latch
 * clear, and after a restart it is re-mapped as it was. Returns NULL, with the reason on stderr,
 * if it cannot. */
latch_store *latch_store_open(void);

/* The actions latched but not yet announced: their FIRE line may not have got out, if actiond
 * died between writing the latch and the line. */
unsigned latch_store_unannounced(const latch_store *s);

/* The latch half of a Reset (GLOSSARY): clears every latch, then the record of what was
 * announced, so a death between the two leaves nothing to announce. */
void latch_store_reset(latch_store *s);

#endif
