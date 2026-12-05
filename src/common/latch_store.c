#include "common/latch_store.h"

#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include <sys/mman.h>
#include <sys/stat.h>

/* The actions whose latch holds, as ACTION_BIT flags. */
static unsigned latched_actions(const latch_store *s) {
    unsigned latched = 0;
    for (int a = 0; a < ACTION_COUNT; a++)
        if (s->latched.cause[a] != CAUSE_NONE) latched |= ACTION_BIT(a);
    return latched;
}

latch_store *latch_store_open(void) {
    int fd = shm_open(LATCH_STORE_NAME, O_RDWR | O_CREAT | O_EXCL, 0644);
    if (fd == -1 && errno == EEXIST) fd = shm_open(LATCH_STORE_NAME, O_RDWR, 0); /* a restart */
    if (fd == -1) {
        fprintf(stderr, "actiond: shm_open %s: %s\n", LATCH_STORE_NAME, strerror(errno));
        return NULL;
    }
    /* A store a crash left before it was sized holds no latches yet: start it afresh. */
    struct stat st;
    bool sized = fstat(fd, &st) == 0 && st.st_size >= (off_t)sizeof(latch_store);
    if (!sized && ftruncate(fd, sizeof(latch_store)) == -1) {
        fprintf(stderr, "actiond: ftruncate %s: %s\n", LATCH_STORE_NAME, strerror(errno));
        close(fd);
        return NULL;
    }
    latch_store *s = mmap(NULL, sizeof *s, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd); /* the mapping stays */
    if (s == MAP_FAILED) {
        fprintf(stderr, "actiond: mmap %s: %s\n", LATCH_STORE_NAME, strerror(errno));
        return NULL;
    }
    if (!sized)
        latch_store_reset(s);
    else /* a Reset that a death cut short cleared the latches but not yet this record */
        s->announced &= latched_actions(s);
    return s;
}

unsigned latch_store_unannounced(const latch_store *s) {
    return latched_actions(s) & ~s->announced;
}

void latch_store_reset(latch_store *s) {
    policy_clear_latches(&s->latched);
    s->announced = 0;
}
