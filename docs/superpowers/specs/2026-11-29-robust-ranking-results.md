# Robust ranking: bake-off results

Date: 2026-11-29. Numbers and course codes only (no question text, no study data).
Harness: `scripts/evaluate.py` on the owner's manifest (8 blind entries over 4 courses, 2 DAA entries not blind). Gain = marks a student can answer at 30/40/50/60% of the syllabus studied, minus the mean of 500 seeded random orders, in points, averaged over the four shares. 20 seeded perturbations per entry and method for stability.

## Decision

**Default: `marks` (past-paper marks).** Rule applied as written in the spec: the course is the unit; blend and rankavg are scored out-of-sample (leave-one-course-out k); every method beats random on every course, so none is dropped (rule 1). Worst course: marks +18.8, v13 +18.6, blend +14.4, rankavg +14.4 (the last two out-of-sample). marks and v13 are within 2 points, so the lower stability standard deviation decides: marks 0.42 points against v13 7.57 (rule 3). marks also beats v13's worst case (rule 4 does not apply), though only by 0.2 points: the choice rests on stability, not on a better worst case.

**How much that stability figure proves.** marks ignores topic names and uses the notes prior only to break ties, so it is insensitive to the spec's perturbation (notes weights and names) by construction; its 0.42 is near zero because of how the method is built, not because it was tested hard. The decision rule is unchanged. Two report-only perturbations were added afterwards (see Stability below); on tag noise marks is among the least stable methods. The case for marks that stands without the stability figure: its worst case equals v1.3's (+18.8 against +18.6), it is immune to the name and page-range failures that motivated the change, and it is above random on every entry.

Not blind, never used in the choice: marks is above random on both DAA entries (+29.6, +10.1); v13 is below random on DAA fixed (-21.1) and above it on DAA auto (+26.7).

Caveat on the data: every blind snapshot carries its notes prior as `weight_hint` (their `notes` page lists are empty apart from one GAMAT301 topic; the not-blind DAA fixed snapshot has notes on 32 topics), so the page-count prior could not be exercised by real notes pages in this bake-off; the perturbation scales `weight_hint` instead. DAA snapshots had no `subject.json`; the harness used the parent folder's.

**Caveat on topic size.** In every blind snapshot the effort ("share of the syllabus") is effectively the topic count, because there are no page ranges, and marks ignores topic size. The bake-off therefore cannot show whether marks over-picks big topics once page sizes vary.

## Gain per course (points), blend/rankavg at the shipped k

The per-course columns are in-sample at the shipped k; only the leave-one-course-out worst case (below) is out-of-sample for blend and rankavg.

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

## Stability (20 seeded perturbations per entry and method)

Three perturbations, gain sd in points. Only the first decides; the other two are report-only.

**1. Notes weights x [0.5, 1.5] and random shared name prefixes (the spec's perturbation; decides).** marks ignores names and uses notes only for ties, so it is insensitive to this by construction.

| method | sd of gain (points) | mean rank-position change |
|---|---|---|
| v13 | 7.57 | 8.63 |
| blend@2 | 3.96 | 3.79 |
| rankavg@3 | 3.85 | 3.41 |
| marks | 0.42 | 0.88 |

**2. Drop one past paper** (each trial removes one random non-model past paper before ranking; report only):

| method | sd of gain (points) |
|---|---|
| v13 | 1.30 |
| blend@2 | 1.40 |
| rankavg@3 | 1.10 |
| marks | 1.36 |

**3. Tag noise** (each trial moves 15% of question tags to another topic of the same module; report only):

| method | sd of gain (points) |
|---|---|
| v13 | 2.35 |
| blend@2 | 3.51 |
| rankavg@3 | 3.10 |
| marks | 3.49 |

On tag noise marks is the least stable together with blend (3.49 against 3.51); v13 is the steadiest (2.35). marks is the method most driven by the tags, so it should be. The choice of marks is unchanged by these two tables: the bake-off was re-run with them and returned the same choice and the same gains.

## Not blind (DAA Nov 2026, reported only)

| entry | v13 | blend@2 | rankavg@3 | marks |
|---|---|---|---|---|
| DAA auto (not blind) | +26.7 | +30.8 | +28.3 | +29.6 |
| DAA fixed (not blind) | -21.1 | +2.2 | +9.3 | +10.1 |
