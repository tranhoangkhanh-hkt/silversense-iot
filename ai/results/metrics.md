# K9 results: routine anomaly detection (synthetic data)

Train: 30 normal days. Test: 30 days, 9 abnormal. Threshold: z > 3.0.

| | predicted normal | predicted anomaly |
|---|---|---|
| **truth normal** | TN = 19 | FP = 2 |
| **truth anomaly** | FN = 1 | TP = 8 |

Precision = 0.80, Recall = 0.89, F1 = 0.84, Accuracy = 0.90

## Threshold trade-off

| z threshold | Precision | Recall | F1 | FP | FN |
|---|---|---|---|---|---|
| 2.0 | 0.50 | 1.00 | 0.67 | 9 | 0 |
| 2.5 | 0.75 | 1.00 | 0.86 | 3 | 0 |
| 3.0 | 0.80 | 0.89 | 0.84 | 2 | 1 |
| 3.5 | 0.88 | 0.78 | 0.82 | 1 | 2 |
| 4.0 | 1.00 | 0.56 | 0.71 | 0 | 4 |

## Abnormal and misjudged days

| date | truth | predicted | score | z per check |
|---|---|---|---|---|
| 2026-11-01 | normal | long_bathroom | 3.1 | late_wakeup -2.2, long_bathroom 3.1, low_activity 1.3 |
| 2026-11-03 | late_wakeup | late_wakeup | 16.47 | late_wakeup 16.5, long_bathroom 0.5, low_activity 3.4 |
| 2026-11-05 | long_bathroom | long_bathroom | 8.38 | late_wakeup 0.6, long_bathroom 8.4, low_activity 2.4 |
| 2026-11-08 | late_wakeup | late_wakeup | 9.72 | late_wakeup 9.7, long_bathroom 1.8, low_activity 1.8 |
| 2026-11-11 | long_bathroom | long_bathroom | 5.52 | late_wakeup 1.2, long_bathroom 5.5, low_activity 0.9 |
| 2026-11-13 | late_wakeup | late_wakeup | 3.87 | late_wakeup 3.9, long_bathroom 2.0, low_activity 0.8 |
| 2026-11-14 | normal | long_bathroom | 3.98 | late_wakeup 1.0, long_bathroom 4.0, low_activity 1.7 |
| 2026-11-17 | long_bathroom | long_bathroom | 3.32 | late_wakeup 0.7, long_bathroom 3.3, low_activity 2.4 |
| 2026-11-20 | low_activity | low_activity | 3.85 | late_wakeup 0.5, long_bathroom 2.0, low_activity 3.9 |
| 2026-11-24 | low_activity | low_activity | 4.09 | late_wakeup -1.3, long_bathroom 1.6, low_activity 4.1 |
| 2026-11-27 | low_activity | none | 2.58 | late_wakeup -2.8, long_bathroom 1.1, low_activity 2.6 |
