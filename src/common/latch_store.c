#include "common/latch_store.h"

#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include <time.h>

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
    if (!sized) {
        latch_store_reset(s);
    } else {
        s->announced &= latched_actions(s); /* a Reset a death cut short cleared the latches */
        /* A change a death cut short left the sequence odd: even it, so readers go on. */
        if (atomic_load(&s->sequence) & 1u) atomic_fetch_add(&s->sequence, 1u);
    }
    return s;
}

unsigned latch_store_unannounced(const latch_store *s) {
    return latched_actions(s) & ~s->announced;
}

void latch_store_reset(latch_store *s) {
    latch_store_begin_change(s);
    policy_clear_latches(&s->latched);
    s->announced = 0;
    latch_store_end_change(s);
}

void latch_store_begin_change(latch_store *s) {
    atomic_fetch_add_explicit(&s->sequence, 1u, memory_order_relaxed);
    atomic_thread_fence(memory_order_release);
}

void latch_store_end_change(latch_store *s) {
    atomic_fetch_add_explicit(&s->sequence, 1u, memory_order_release);
}

/* The store, open for reading, once actiond has created and sized it; -1 if not. */
static int open_sized_store(void) {
    int fd = shm_open(LATCH_STORE_NAME, O_RDONLY, 0);
    struct stat st;
    if (fd != -1 && (fstat(fd, &st) == -1 || st.st_size < (off_t)sizeof(latch_store))) {
        close(fd);
        fd = -1;
        errno = ENOENT; /* created but not yet sized: as good as not there */
    }
    return fd;
}

const latch_store *latch_store_open_readonly(double timeout_s) {
    const struct timespec pause = {.tv_nsec = 50 * 1000 * 1000};
    int fd;
    for (double waited_s = 0.0;; waited_s += 0.05) {
        fd = open_sized_store();
        if (fd != -1 || errno != ENOENT || waited_s >= timeout_s) break;
        nanosleep(&pause, NULL);
    }
    if (fd == -1) {
        fprintf(stderr, "statusd: shm_open %s: %s\n", LATCH_STORE_NAME, strerror(errno));
        return NULL;
    }
    const latch_store *s = mmap(NULL, sizeof *s, PROT_READ, MAP_SHARED, fd, 0);
    close(fd);
    if (s == MAP_FAILED) {
        fprintf(stderr, "statusd: mmap %s: %s\n", LATCH_STORE_NAME, strerror(errno));
        return NULL;
    }
    return s;
}

void latch_store_read(const latch_store *s, latches *out) {
    const struct timespec pause = {.tv_nsec = 1000 * 1000};
    for (;;) {
        unsigned before = atomic_load_explicit(&s->sequence, memory_order_acquire);
        if (!(before & 1u)) {
            *out = s->latched;
            atomic_thread_fence(memory_order_acquire);
            if (atomic_load_explicit(&s->sequence, memory_order_relaxed) == before) return;
        }
        nanosleep(&pause, NULL); /* actiond is changing them: it runs far above any reader */
    }
}
