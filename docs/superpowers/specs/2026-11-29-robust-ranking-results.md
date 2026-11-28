# Robust ranking: bake-off results

Date: 2026-11-29. Numbers and course codes only (no question text, no study data).
Harness: `scripts/evaluate.py` on the owner's manifest (8 blind entries over 4 courses, 2 DAA entries not blind). Gain = marks a student can answer at 30/40/50/60% of the syllabus studied, minus the mean of 500 seeded random orders, in points, averaged over the four shares. 20 seeded perturbations per entry and method for stability.

## Decision

**Default: `marks` (past-paper marks).** Rule applied as written in the spec: the course is the unit; blend and rankavg are scored out-of-sample (leave-one-course-out k); every method beats random on every course, so none is dropped (rule 1). Worst course: marks +18.8, v13 +18.6, blend +14.4, rankavg +14.4 (the last two out-of-sample). marks and v13 are within 2 points, so the lower stability standard deviation decides: marks 0.42 points against v13 7.57 (rule 3). marks also beats v13's worst case (rule 4 does not apply), though only by 0.2 points: the choice rests on stability, not on a better worst case.

Not blind, never used in the choice: marks is above random on both DAA entries (+29.6, +10.1); v13 is below random on DAA fixed (-21.1) and above it on DAA auto (+26.7).

Caveat on the data: every frozen snapshot carries its notes prior as `weight_hint` (their `notes` page lists are empty apart from one GAMAT301 topic), so the compressed page-count prior could not be exercised by real notes pages in this bake-off; the perturbation scales `weight_hint` instead. DAA snapshots had no `subject.json`; the harness used the parent folder's.

## Gain per course (points), blend/rankavg at the shipped k

| method | CN | GAMAT301 | GYMAT301 | PCEOT501 |
|---|---|---|---|---|
| v13 | +29.0 | +32.9 | +19.2 | +18.6 |
| blend@2 | +30.2 | +32.9 | +28.3 | +18.2 |
| rankavg@3 | +29.0 | +32.9 | +28.4 | +17.7 |
| marks | +25.7 | +24.4 | +41.2 | +18.8 |

## Gain per entry (points)

| entry | v13 | blend@2 | rankavg@3 | marks |
|---|---|---|---|---|
| CN | +29.0 | +30.2 | +29.0 | +25.7 |
| PCEOT501 auto | +20.9 | +20.9 | +20.9 | +22.1 |
| PCEOT501 syllabus | +16.3 | +15.5 | +14.6 | +15.5 |
| GAMAT301 auto | +34.4 | +34.4 | +34.4 | +23.1 |
| GAMAT301 fixed | +31.4 | +31.4 | +31.4 | +25.6 |
| GYMAT301 auto | +19.8 | +35.2 | +37.3 | +41.4 |
| GYMAT301 fixed | +25.2 | +36.9 | +35.2 | +41.4 |
| GYMAT301 skipold | +12.7 | +12.7 | +12.7 | +40.6 |

## Worst case (points)

| method | worst entry | worst course | worst course, leave-one-course-out |
|---|---|---|---|
| v13 | +12.7 | +18.6 | n/a (no parameter) |
| blend@2 | +12.7 | +18.2 | +14.4 |
| rankavg@3 | +12.7 | +17.7 | +14.4 |
| marks | +15.5 | +18.8 | n/a (no parameter) |

## Leave-one-course-out k

k grid {1, 2, 3, 5, 8}; for each held-out course, the k with the best worst case on the other three, and the held-out gain at that k.

| method | held-out course | k | gain |
|---|---|---|---|
| blend | CN | 2 | +30.2 |
| blend | GAMAT301 | 2 | +32.9 |
| blend | GYMAT301 | 2 | +28.3 |
| blend | PCEOT501 | 1 | +14.4 |
| rankavg | CN | 5 | +27.7 |
| rankavg | GAMAT301 | 5 | +32.9 |
| rankavg | GYMAT301 | 5 | +25.8 |
| rankavg | PCEOT501 | 2 | +14.4 |

Shipped k over all eight entries (best worst case): blend 2, rankavg 3. `DEFAULT_K` is set to blend's value for anyone selecting blend.

## Stability (20 perturbations: notes weights x [0.5, 1.5], random shared name prefixes)

| method | sd of gain (points) | mean rank-position change |
|---|---|---|
| v13 | 7.57 | 8.63 |
| blend@2 | 3.96 | 3.79 |
| rankavg@3 | 3.85 | 3.41 |
| marks | 0.42 | 0.88 |

## Not blind (DAA Nov 2026, reported only)

| entry | v13 | blend@2 | rankavg@3 | marks |
|---|---|---|---|---|
| DAA auto (not blind) | +26.7 | +30.8 | +28.3 | +29.6 |
| DAA fixed (not blind) | -21.1 | +2.2 | +9.3 | +10.1 |
