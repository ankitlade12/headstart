/* Host tools only: the text form of a forecast model that model/export_c.py writes, so the
 * parity tests and the evaluation can run a model other than the compiled one. detectd itself
 * uses only the compiled model (ADR-0001). */
#ifndef HEADSTART_FORECAST_MODEL_FILE_H
#define HEADSTART_FORECAST_MODEL_FILE_H

#include <stdbool.h>
#include <stdio.h>

#include "detectd/forecast.h"

/* Reads a model of this build's shape. Returns false, with a reason in *why, if the text is not
 * one, or if the model is not valid (forecast_model_valid). */
bool forecast_model_read(FILE *f, forecast_model *m, const char **why);

#endif
