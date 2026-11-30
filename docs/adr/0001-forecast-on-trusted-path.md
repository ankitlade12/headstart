# The forecast runs on the trusted path; the advisor is optional

The forecast is the only input that grades the actions, so detectd computes it on the trusted path. It uses fixed coefficients from a generated header: bounded-time arithmetic on fixed arrays, no riskier than the trigger. modeld becomes an optional advisor: the neural earthquake-versus-noise detector under a SCHED_SPORADIC CPU budget. It is built only after the Wednesday gate, and if it is absent or late, no decision changes.

## Considered options

- **Forecast in modeld under a CPU budget** (the first spec). Without modeld nothing graded the actions. The only decision left was the measured-shaking override, which gains no seconds. Every planned fallback (the Wednesday safe version, a one-person team) shipped without the forecast.
- **A probability fixed at trigger time instead of a forecast.** On the three M7 earthquakes, 7 of 31 triggered recordings reach strong shaking. That probability, about 0.23, is below the alarm's 0.30 threshold, so nothing would fire.

## Consequences

- The generated header is now trusted-path code, so the Python-to-C parity test must pass before it ships.
- Unless the stretch lands, the pitch loses "the AI is fenced by the scheduler". The per-action probability thresholds carry the Innovation answer.
