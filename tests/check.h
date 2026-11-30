/* Minimal host test harness: CHECK records a failure and keeps going, RUN prints one line per test. */
#ifndef HEADSTART_CHECK_H
#define HEADSTART_CHECK_H

#include <stdio.h>

static int check_failures;

#define CHECK(cond)                                                              \
    do {                                                                         \
        if (!(cond)) {                                                           \
            fprintf(stderr, "  %s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond); \
            check_failures++;                                                    \
        }                                                                        \
    } while (0)

#define RUN(test)                                                                \
    do {                                                                         \
        int failures_before = check_failures;                                    \
        test();                                                                  \
        printf("%s %s\n", check_failures == failures_before ? "ok  " : "FAIL", #test); \
    } while (0)

static inline int check_report(void) {
    if (check_failures) fprintf(stderr, "%d check(s) failed\n", check_failures);
    return check_failures ? 1 : 0;
}

#endif
