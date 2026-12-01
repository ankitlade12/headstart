/* Deterministic white noise in [-1, 1) for host tests. Each test seeds its own, so tests do not
 * depend on the order they run in. */
#ifndef HEADSTART_TEST_NOISE_H
#define HEADSTART_TEST_NOISE_H

#include <stdint.h>

static uint32_t noise_state = 1u;

static inline void seed_noise(uint32_t seed) { noise_state = seed ? seed : 1u; }

static inline float noise(void) {
    noise_state ^= noise_state << 13;
    noise_state ^= noise_state >> 17;
    noise_state ^= noise_state << 5;
    return (float)(noise_state >> 8) / 8388608.0f - 1.0f;
}

#endif
