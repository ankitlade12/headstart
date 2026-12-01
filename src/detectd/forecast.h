/* The forecast of peak shaking for one feature window (spec: Detection and forecast; ADR-0003):
 * log10 of the median is linear in the log10 of the window's features, with that window's spread.
 * The coefficients come from training, through include/generated/forecast_coeffs.h. Plain C. */
#ifndef HEADSTART_FORECAST_H
#define HEADSTART_FORECAST_H

#include <stdbool.h>

#include "detectd/features.h"
#include "generated/forecast_coeffs.h"

typedef struct {
    float window_s[FORECAST_WINDOWS];           /* each feature window's length */
    float feature_floor[FORECAST_FEATURES];     /* a feature below its floor counts as the floor */
    float coef[FORECAST_WINDOWS][1 + FORECAST_FEATURES]; /* intercept, then one per feature */
    float sigma_log10[FORECAST_WINDOWS];        /* each window's spread, from its training errors */
} forecast_model;

typedef struct {
    float median_log10_g; /* the median of log10 peak shaking, in g */
    float sigma_log10;    /* the spread of log10 peak shaking */
} forecast;

/* The trained model that detectd uses, from the generated header. */
extern const forecast_model FORECAST_MODEL;

/* Whether m can drive the forecast: window lengths positive and ascending, every spread and
 * every floor positive, every number finite. */
bool forecast_model_valid(const forecast_model *m);

/* The forecast for window w (0 <= w < FORECAST_WINDOWS) from that window's features. */
forecast forecast_compute(const forecast_model *m, int window, const window_features *f);

#endif
