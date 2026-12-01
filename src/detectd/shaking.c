#include "detectd/shaking.h"

#include <math.h>

void shaking_init(shaking *s, float sample_rate_hz, float offset_window_s) {
    *s = (shaking){0};
    s->window = lround(offset_window_s * sample_rate_hz);
    s->weight = 1.0 / (double)s->window;
}

float shaking_push(shaking *s, float h1_gal, float h2_gal, bool hold_offset) {
    const double h[2] = {h1_gal, h2_gal};
    if (s->seen == 0) { /* the first sample defines the resting offsets */
        s->offset[0] = h[0];
        s->offset[1] = h[1];
        s->seen = 1;
        return 0.0f;
    }
    double measured = fmax(fabs(h[0] - s->offset[0]), fabs(h[1] - s->offset[1])) / GAL_PER_G;
    if (!hold_offset) {
        /* a plain mean while the window fills, then a running mean */
        double w = fmax(s->weight, 1.0 / (double)(s->seen + 1));
        for (int k = 0; k < 2; k++) s->offset[k] += w * (h[k] - s->offset[k]);
        if (s->seen < s->window) s->seen++;
    }
    return (float)measured;
}
