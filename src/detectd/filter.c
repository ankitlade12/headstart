#include "detectd/filter.h"

#include <math.h>

static const double PI = 3.141592653589793;
static const double SQRT2 = 1.4142135623730951;

biquad butterworth(double corner_hz, double rate_hz, bool highpass) {
    double k = tan(PI * corner_hz / rate_hz);
    double norm = 1.0 / (1.0 + SQRT2 * k + k * k);
    biquad f = {0};
    if (highpass) {
        f.b0 = norm;
        f.b1 = -2.0 * norm;
    } else {
        f.b0 = k * k * norm;
        f.b1 = 2.0 * f.b0;
    }
    f.b2 = f.b0;
    f.a1 = 2.0 * (k * k - 1.0) * norm;
    f.a2 = (1.0 - SQRT2 * k + k * k) * norm;
    return f;
}

void biquad_settle_highpass(biquad *f, double first_input) {
    f->x1 = f->x2 = first_input;
    f->y1 = f->y2 = 0.0;
}

double biquad_step(biquad *f, double x) {
    double y = f->b0 * x + f->b1 * f->x1 + f->b2 * f->x2 - f->a1 * f->y1 - f->a2 * f->y2;
    f->x2 = f->x1;
    f->x1 = x;
    f->y2 = f->y1;
    f->y1 = y;
    return y;
}
