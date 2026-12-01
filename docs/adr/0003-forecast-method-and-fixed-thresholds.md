# The forecast is a log-linear median with a spread from its own errors, and the thresholds are fixed

For each feature window, the forecast regresses log10 peak shaking on early features. Its spread σ is the training error for that window. The strong-shaking probability is 1 − Φ((log10 S − μ)/σ), where S is the strong level, μ is the forecast median in log10 and Φ is the standard normal distribution.

The probability thresholds (0.30, 0.50, 0.70, 0.90) are fixed, not tuned. Training uses moderate (M5 to 6.9) Mexican earthquakes recorded by the same sensors, as well as the three M7 earthquakes. Evaluation leaves one earthquake out at a time. Strong-shaking results are reported per earthquake, as case studies.

## Considered options

- **Quantile regression per window plus conformal calibration** (the first spec).
  - That is twelve fits on 20 to 30 recordings.
  - Conformal calibration over three earthquakes calibrates nothing.
  - Its coverage would have been measured on its own calibration data.
- **The literature's spread of 0.33.** A prototype left one earthquake out at a time. Its error was 0.67 log10 at 0.5 s and 0.43 at 3 s, so 0.33 would be overconfident by up to a factor of two at the windows that drive the alarm.
- **Tune the thresholds on the data.** Only 7 recordings reach strong shaking, so tuning on them is circular.

## Consequences

- Features start at the sample where the C trigger fires, so training sees exactly what detectd sees. The independent P-wave pick feeds only the time-to-detection metric.
- The README reports, for each action, how often it fired with and without strong shaking, and the coverage of the forecast range as measured.

## Update, 2026-12-01

With the moderate earthquakes added to the data, 13 recordings from 8 earthquakes reach strong shaking instead of 7 from 3. That is still too few to tune thresholds on, so they stay fixed. The evaluation now holds out each of the 44 earthquakes in turn, M7 and moderate alike.
