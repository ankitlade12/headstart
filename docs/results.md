# Results

Written by `model/evaluate.py`. Each earthquake's recordings are replayed with a forecast trained on the other earthquakes only. Timing is that of the host replay of the recorded samples, not of QNX; synthetic recordings are in no rate.

## Summary

| Metric | Result |
|---|---|
| Detection rate | 101 of 120 recordings with a clear P-wave pick (84%) have a confirmed trigger within 2 s of the pick; 9 have none, 9 come later and 1 earlier |
| Time to detection | median +0.41 s after the pick, 60 within 0.5 s |
| False triggers | quiet noise: 0 confirmed in 10.7 device-hours (0.00 per device-hour), 0 withdrawn; each synthetic disturbance below |
| Range coverage (80% range, earthquake held out) | all earthquakes pooled: 0.5 s window 86/116, 1 s window 89/116, 2 s window 89/116, 3 s window 91/116; per earthquake below and in docs/results.md |
| Alarm, probability threshold 0.30, trip level 0.085 g | the forecast fired it before strong shaking on 9 of 13 recordings that reach strong shaking; the override alone on 4. False alarms on 4 of 194 recordings without strong shaking |
| Elevator, probability threshold 0.50, trip level 0.085 g | the forecast fired it before strong shaking on 9 of 13 recordings that reach strong shaking; the override alone on 4. False alarms on 0 of 194 recordings without strong shaking |
| Exits, probability threshold 0.70, trip level 0.085 g | the forecast fired it before strong shaking on 6 of 13 recordings that reach strong shaking; the override alone on 7. False alarms on 0 of 194 recordings without strong shaking |
| Gas, probability threshold 0.90, trip level 0.15 g | the forecast fired it before strong shaking on 1 of 13 recordings that reach strong shaking, after it on 1; the override alone on 6; not fired on 5 that stayed under its trip level. False alarms on 0 of 194 recordings without strong shaking |

Seconds gained on each recording that reaches strong shaking, earthquake by earthquake ("override": the override fired it, so it gave no warning):

| Recording | Peak shaking | Alarm | Elevator | Exits | Gas |
|---|---|---|---|---|---|
| 2018-02-16-pinotepa-m7.2/006 (M7.2) | 0.139 g | override | override | override | not fired |
| 2020-01-05-reforma-de-pineda-m5.9/005 (M5.9) | 0.089 g | override | override | override | not fired |
| 2020-01-05-reforma-de-pineda-m5.9/007 (M5.9) | 0.152 g | +11.9 s | +9.9 s | override | override |
| 2020-01-15-san-juan-colorado-m5.0/004 (M5.0) | 0.183 g | +2.2 s | +2.2 s | +2.2 s | override |
| 2020-01-17-ixtepec-m5.2/005 (M5.2) | 0.187 g | +1.8 s | +1.8 s | +0.3 s | -0.7 s |
| 2020-06-23-oaxaca-m7.4/001 (M7.4) | 0.172 g | +6.5 s | +6.5 s | +5.0 s | override |
| 2020-06-23-oaxaca-m7.4/002 (M7.4) | 0.112 g | override | override | override | not fired |
| 2020-06-23-oaxaca-m7.4/005 (M7.4) | stops early | override | override | override | override |
| 2020-06-23-oaxaca-m7.4/007 (M7.4) | stops early | +11.5 s | +11.5 s | override | override |
| 2020-06-24-san-miguel-figueroa-m5.4/001 (M5.4) | 0.106 g | +1.9 s | +1.9 s | +0.8 s | not fired |
| 2021-07-01-san-pedro-atoyac-m5.0/004 (M5.0) | 0.132 g | +2.8 s | +2.8 s | override | not fired |
| 2021-09-08-acapulco-m7.0/011 (M7.0) | 0.454 g | +1.2 s | +0.2 s | +0.2 s | override |
| 2021-09-08-acapulco-m7.0/014 (M7.0) | stops early | +2.3 s | +2.3 s | +1.8 s | +0.8 s |

Range coverage on the earthquakes that reach strong shaking:

| Earthquake | Labelled recordings | 0.5 s window | 1 s window | 2 s window | 3 s window |
|---|---|---|---|---|---|
| 2018-02-16-pinotepa-m7.2 (M7.2) | 5 | 0/5 | 0/5 | 0/5 | 0/5 |
| 2020-01-05-reforma-de-pineda-m5.9 (M5.9) | 2 | 0/2 | 2/2 | 2/2 | 2/2 |
| 2020-01-15-san-juan-colorado-m5.0 (M5.0) | 4 | 4/4 | 4/4 | 4/4 | 4/4 |
| 2020-01-17-ixtepec-m5.2 (M5.2) | 3 | 2/3 | 3/3 | 2/3 | 2/3 |
| 2020-06-23-oaxaca-m7.4 (M7.4) | 3 | 2/3 | 2/3 | 2/3 | 2/3 |
| 2020-06-24-san-miguel-figueroa-m5.4 (M5.4) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2021-07-01-san-pedro-atoyac-m5.0 (M5.0) | 4 | 2/4 | 2/4 | 2/4 | 1/4 |
| 2021-09-08-acapulco-m7.0 (M7.0) | 2 | 0/2 | 0/2 | 0/2 | 2/2 |

False triggers on each synthetic disturbance (labelled synthetic, so in no rate):

| Synthetic disturbance | Triggers | Confirmed | Withdrawn | Actions fired |
|---|---|---|---|---|
| synthetic/door-slam-100gal | 1 | 0 | 1 | 0 |
| synthetic/door-slam-10gal | 1 | 0 | 1 | 0 |
| synthetic/door-slam-40gal | 1 | 0 | 1 | 0 |
| synthetic/footsteps-2gal | 1 | 0 | 1 | 0 |
| synthetic/truck-10gal | 1 | 1 (known limit) | 0 | 0 |
| synthetic/truck-2gal | 1 | 1 (known limit) | 0 | 0 |
| synthetic/truck-5gal | 1 | 1 (known limit) | 0 | 0 |

## Range coverage per earthquake

How often the 80% forecast range held the label, the peak measured shaking from the trigger on, per feature window, on recordings with a label (a recording that stops early has none).

| Earthquake | Labelled recordings | 0.5 s window | 1 s window | 2 s window | 3 s window |
|---|---|---|---|---|---|
| 2017-12-21-corralero-m5.1 (M5.1) | 4 | 3/4 | 2/4 | 3/4 | 4/4 |
| 2018-02-16-pinotepa-m7.2 (M7.2) | 5 | 0/5 | 0/5 | 0/5 | 0/5 |
| 2018-02-17-jose-maria-morelos-m5.8 (M5.8) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2018-02-17-san-juan-colorado-m5.2 (M5.2) | 3 | 3/3 | 3/3 | 3/3 | 3/3 |
| 2018-02-19-santiago-tetepec-m5.9 (M5.9) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2018-03-20-montecillos-m5.0 (M5.0) | 4 | 2/4 | 2/4 | 1/4 | 2/4 |
| 2018-03-20-santiago-tepextla-m5.2 (M5.2) | 4 | 3/4 | 3/4 | 3/4 | 3/4 |
| 2018-04-11-salina-cruz-m5.5 (M5.5) | 4 | 4/4 | 4/4 | 4/4 | 4/4 |
| 2018-05-16-guerrero-michoacan-border-region-m5.0 (M5.0) | 3 | 1/3 | 1/3 | 1/3 | 1/3 |
| 2018-05-21-iliatenco-m5.2 (M5.2) | 7 | 6/7 | 7/7 | 6/7 | 5/7 |
| 2018-06-26-cabeza-de-toro-m5.2 (M5.2) | 3 | 2/3 | 1/3 | 2/3 | 2/3 |
| 2018-07-19-santa-maria-camotlan-m5.8 (M5.8) | 3 | 2/3 | 2/3 | 2/3 | 1/3 |
| 2018-07-22-veracruz-m5.1 (M5.1) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2018-08-22-agua-zarca-m5.3 (M5.3) | 6 | 6/6 | 6/6 | 6/6 | 5/6 |
| 2018-10-01-emiliano-zapata-m5.3 (M5.3) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2019-01-21-san-francisco-del-mar-viejo-m5.6 (M5.6) | 3 | 2/3 | 3/3 | 3/3 | 3/3 |
| 2019-01-30-la-horqueta-poblado-doce-m5.4 (M5.4) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2019-03-03-aratichanguio-m5.1 (M5.1) | 3 | 2/3 | 2/3 | 2/3 | 3/3 |
| 2019-04-22-montecillos-m5.4 (M5.4) | 3 | 2/3 | 2/3 | 2/3 | 2/3 |
| 2019-06-16-churumuco-de-morelos-m5.1 (M5.1) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2019-08-12-cabeza-de-toro-m5.5 (M5.5) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2019-10-02-el-carrizal-m5.3 (M5.3) | 2 | 1/2 | 1/2 | 1/2 | 1/2 |
| 2019-11-06-collantes-m5.0 (M5.0) | 2 | 0/2 | 1/2 | 1/2 | 2/2 |
| 2020-01-05-reforma-de-pineda-m5.9 (M5.9) | 2 | 0/2 | 2/2 | 2/2 | 2/2 |
| 2020-01-15-san-juan-colorado-m5.0 (M5.0) | 4 | 4/4 | 4/4 | 4/4 | 4/4 |
| 2020-01-17-ixtepec-m5.2 (M5.2) | 3 | 2/3 | 3/3 | 2/3 | 2/3 |
| 2020-01-17-santiago-laollaga-m5.0 (M5.0) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2020-01-30-el-conchero-m5.2 (M5.2) | 7 | 6/7 | 6/7 | 7/7 | 7/7 |
| 2020-04-15-doctor-belisario-dominguez-la-barra-m5.0 (M5.0) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2020-06-23-el-coyul-m5.0 (M5.0) | 3 | 3/3 | 3/3 | 3/3 | 3/3 |
| 2020-06-23-oaxaca-m7.4 (M7.4) | 3 | 2/3 | 2/3 | 2/3 | 2/3 |
| 2020-06-24-san-miguel-figueroa-m5.4 (M5.4) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2021-03-20-marquelia-m5.7 (M5.7) | 5 | 5/5 | 5/5 | 5/5 | 5/5 |
| 2021-06-19-rizo-de-oro-m5.4 (M5.4) | 1 | 1/1 | 0/1 | 0/1 | 0/1 |
| 2021-07-01-san-pedro-atoyac-m5.0 (M5.0) | 4 | 2/4 | 2/4 | 2/4 | 1/4 |
| 2021-09-08-acapulco-m7.0 (M7.0) | 2 | 0/2 | 0/2 | 0/2 | 2/2 |
| 2021-12-06-el-coyul-m5.0 (M5.0) | 1 | 0/1 | 0/1 | 0/1 | 0/1 |
| 2021-12-13-el-pacayal-m5.7 (M5.7) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2022-01-16-el-coyul-m5.3 (M5.3) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2022-03-01-san-cristobal-amatlan-m5.3 (M5.3) | 2 | 2/2 | 2/2 | 2/2 | 2/2 |
| 2022-03-06-zacatal-m5.5 (M5.5) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2022-03-13-manuel-avila-camacho-ponte-duro-m5.3 (M5.3) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2022-05-25-santa-maria-zapotitlan-m5.5 (M5.5) | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
