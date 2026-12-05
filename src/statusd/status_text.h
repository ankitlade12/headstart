/* The text of /dev/headstart/status (spec: System architecture, statusd): one line per action,
 * saying whether its latch holds, and if so when it fired and what fired it. Plain C, so host
 * tests check the text. */
#ifndef HEADSTART_STATUS_TEXT_H
#define HEADSTART_STATUS_TEXT_H

#include <stddef.h>

#include "actiond/policy.h"

#define STATUS_TEXT_BYTES 512 /* room for the whole text, its NUL included */

/* Writes the text for these latches into text, which holds bytes, and returns its length. */
size_t status_text(char *text, size_t bytes, const latches *l);

#endif
