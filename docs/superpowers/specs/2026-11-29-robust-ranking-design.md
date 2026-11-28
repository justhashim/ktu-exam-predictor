# Robust topic ranking: design

Date: 2026-11-29
Status: approved by the owner, 2026-11-29

## Intent

The forecast's topic ranking must beat random choice on every kind of input, not just on one set of inputs that happened to land well. Two things showed it doesn't today:

- **DAA (PCCST502, Nov 2026):** the automatic run scored 78% of marks at 40% of the syllabus studied (random 50%). After a fix pass that made the inputs better (all papers transcribed, model paper added, topics matched to the syllabus, tags corrected), the same course scored 30% (random 53%).
- **The causes are in the ranking, not the data:**
  1. `topic_families` groups 2 to 6 topics of a module that share a "Name:" prefix and ranks them as one block. Clean topic names ("Disjoint Sets: …", "Branch and Bound: …", "Dynamic Programming: …") pulled weak pieces to the top: "Union by Rank" (asked once) ranked 8th.
  2. Topic probability is 0.25 × history + 0.75 × notes prior, whatever the number of papers. The prior grows with notes page counts, so re-measured page ranges swung the ranking more than nine clean papers did. Bin packing, asked in 8 of 8 papers, ranked 28th with one notes page.
  3. The 0.25 weight was chosen on one paper (CN).

There is also a measurement gap: the rolling backtest in `predict.py` scores only the history model's order, not the order `FORECAST.md` publishes. The KTUPredict site's quality gate reads those numbers, so they must measure the published method.

Why now: the KTUPredict site will publish forecasts for many courses that nobody can review by hand, and the owner's own exams are on 1 Dec (ML), 3 Dec (Microcontrollers) and 7 Dec (AI).

## Goals

- A default ranking whose **worst case** across all available real-paper tests beats random, chosen by measurement, with any parameter set once for all courses.
- The ranking barely moves when notes page ranges or topic names change.
- The backtest and holdout numbers in `results.json` and `FORECAST.md` measure the ranking that is published.

## Non-goals

- No change to downloading, extraction, topic drafting or tagging.
- No per-course tuning, and no setting chosen on the DAA Nov 2026 paper (already seen while debugging; reported separately, labelled as not blind).
- No new dependencies (standard library only, as `tests/test_repo_policy.py` enforces).

## Anti-goals

- A method that wins on average but loses to random on any test.
- Accuracy claims in `SKILL.md`, `README.md` or `lessons.md` that the new measurements do not support.
- Committing the owner's study data (frozen forecasts, real papers) to this public repository.

## Approaches considered

All three keep the module-balanced study order and use the fixes under "Common changes".

| | Topic score | Trade-off |
|---|---|---|
| **A. Adaptive blend** | `w·h + (1−w)·n`, with `w = P / (P + k)` (P = clean papers used) and a compressed notes prior | Smallest change to today's model; one global number `k` |
| **B. Rank average** | `w·r_h + (1−w)·r_n`, where r_h and r_n are each topic's percentile rank by history and by notes; same `w` | Only order matters, so page counts cannot swamp it; cruder when one signal is much stronger |
| **C. Past-paper marks** (the DAA study-page method) | marks the topic carried in past papers, model paper ×2; topics never asked are ordered after by notes prior, and the notes prior breaks ties | Simple and what worked for the student; with no or few papers it is just the notes order |

The owner chose to **build all three and let the measurements choose** (rule below), keeping the others selectable.

## Common changes (all methods)

1. **Families only from explicit structure.** `topic_families` keeps: a hand-set `family` field; a split topic's `parent` / `split`. The name-prefix rule (and `FAMILY_PREFIX_MAX`, `GENERIC_PREFIX`) is removed. Update `tests/test_families_covers.py` accordingly; the DAA recurrences case is handled by the topic drafter setting `family` (or by `split` parents), not by names.
2. **Compressed notes prior.** Replace `min(2.5, (pages/median) ** 0.5)` with `log1p(pages / median)` capped at the same 2.5, keeping the model-paper boost and the not-in-notes value. Used by A and as the tie-break order in C. (B uses only the prior's order, so it is unaffected.)
3. **Backtest and holdout measure the configured method.** For each held-out paper k, rank with the configured method using papers < k (notes prior unchanged) and score that order, so `results.json` `backtest` and `holdout` describe what `FORECAST.md` shows. Keep the existing history-only and notes-only holdout curves for comparison, clearly labelled.
4. **Method selection.** `subject.json` `"rank_method": "blend" | "rankavg" | "marks" | "v13"`, default (when the key is absent) set by the bake-off. `alpha_history` is read **only** when `rank_method` is `"v13"`; every existing `subject.json` carries `alpha_history` (written by `fetch.py`), so honouring it otherwise would keep every course on the old method. `fetch.py` stops writing `alpha_history` (a one-line config change, not a download change). *(Design call.)*
5. **No topic-drafter change.** Removing the prefix rule is not replaced by new drafter logic: split children already form a family through `parent`, and a hand-set `family` still works. Whether losing prefix grouping hurts (the DAA "Recurrences: …" case) is measured by the bake-off like everything else; the frozen snapshots are re-ranked without prefix families for A, B and C, and with them for `v13`. *(Design call.)*

### Ranking details shared by all methods *(design calls)*

- **Module-balanced interleave:** `order_balanced` sorts each round across modules by a score. A uses its probability; B and C use their own score normalised to [0, 1] within the course (score ÷ the course's maximum). `results.json` topics keep `p` (A: probability; B, C: the normalised score) plus a new `rank_method` field at the top level, so readers know what `p` means.
- **Few papers:** A and B need the logistic history model (≥ 3 papers); below that, `w = 0` and the order is the notes order. C uses marks whenever at least one used paper has questions; with none, the notes order.
- **Backtest and holdout:** start at k = 3 for every method, as today. Papers are in `papers.json` file order, which `predict.py` already treats as chronological. For a held-out paper k, model-paper flags come only from model papers among papers < k, so a held-out model paper never boosts its own topics.

## Method details

- **History signal h** (A and B): the existing logistic model `history_probs` (needs ≥ 3 papers; with fewer, h is absent and `w = 0`).
- **P** for `w`: papers with questions used by `predict` (after duplicate and garbled filtering), counting the model paper as one.
- **C's marks:** sum over used papers of each question's marks split equally among its tagged topics; the model paper's questions count ×2; no recency weighting. Ties and zero-mark topics are ordered by the notes prior.
- The model-paper boost and `syllabus_weight` adjustments apply to h as today (A, B) and are already in C via ×2.

## Evaluation harness

New `scripts/evaluate.py MANIFEST [--methods v13,blend,rankavg,marks] [--json out.json]`, standard library only, no network, never writes inside the study folders (works on in-memory copies).

- **Manifest** (JSON, kept outside the repo, e.g. `$KTU_STUDY_DIR/eval_manifest.json`; the repo ships `references/eval_manifest.example.json` with the shape only): a list of `{"name", "course", "snapshot": <frozen predictor folder>, "paper": <real paper JSON>, "tags": "topics" | "strict"}`. The owner's eight entries (paths relative to the study dir):
  - CN: `S5/CNW/predictor/blind_v120_nov2026` + `…/blind_v120_nov2026/real_paper_v120_tags.json`
  - PCEOT501: `S5/PCEOT501/predictor/blind_auto` + `S5/PCEOT501/predictor/real_paper_nov2026.json`; `S5/PCEOT501/predictor_syllabus/blind_syl` + `…/predictor_syllabus/real_paper_nov2026_syllabus_tags.json`
  - GAMAT301: `S3/GAMAT301/predictor/blind_auto` and `S3/GAMAT301/predictor_fixed/blind_fixed`, both + `S3/GAMAT301/predictor/real_paper_nov2026_lenient.json`
  - GYMAT301: `S3/GYMAT301/predictor/blind_auto`, `…/predictor_fixed/blind_fixed`, `…/predictor_skipold/blind_skipold`, all + `S3/GYMAT301/predictor/real_paper_nov2026.json`
  - Every snapshot has `subject.json`, `topics.json`, `papers.json`; every paper's tags are keys of its snapshot (checked: zero missing; `NEW_*` tags count as uncoverable).
  - **Not blind, reported only:** DAA `S5/DAA/predictor/blind_auto` + `S5/DAA/predictor/actual_nov2026/nov2026_actual_tagged.json`, and `S5/DAA/predictor/blind_fixed` + `…/actual_nov2026/nov2026_actual_tagged_fixed.json`, with `"blind": false`. They never enter the decision. If the chosen method is below random on both DAA entries, the release notes and the hand-over to the owner say so plainly before release. *(Design call.)*
- **Re-ranking:** every method, including `v13`, ranks from the snapshot's `subject.json`, `topics.json` and `papers.json` with the new code; the frozen `results.json` is not used. The real paper is not in the snapshot's `papers.json`, so it is held out by construction. *(Design call.)*
- **`v13`** is the current method (fixed 0.25 blend, square-root prior, prefix families) so every result has a baseline.
- **Score:** marks a student can answer (Part A all, Part B best option per module, as `score.py`) at 30%, 40%, 50% and 60% of the syllabus (by notes-page effort, as today), against the mean of 500 seeded random orders. **Gain** = forecast − random, in points, averaged over the four shares.
- **Worst case:** the minimum gain over the eight entries.
- **Global parameter `k`** (A and B): grid {1, 2, 3, 5, 8}. Choose by leave-one-course-out: for each of the 4 courses, pick the k with the best worst case on the other 3 courses and record the held-out course's gain with that k; report those held-out gains. The shipped k is the one with the best worst case over all eight.
- **Stability:** for each entry and method, 20 seeded perturbations: every topic's notes page count scaled by a random factor in [0.5, 1.5], and topic names given random shared "X:" prefixes in groups of 2 to 4. Report the standard deviation of the gain and the mean absolute change in rank position.
- **Output:** a table (entry × method: gain at each share, mean gain), the worst case per method, the leave-one-course-out gains, the stability numbers, and DAA scored separately and labelled "not blind" if a DAA entry is included with `"blind": false`.

## Decision rule

The unit is the **course** (CN, PCEOT501, GAMAT301, GYMAT301): a course's gain is the mean gain of its entries, because several entries are versions of the same paper. Per-entry results are reported too. *(Design call.)*

1. Drop any method whose gain is ≤ 0 on any course, if at least one method has none.
2. Pick the highest worst case over the four courses. For A and B, use the leave-one-course-out gains (each course scored with the k chosen on the other three). For C and `v13`, which have no parameter, use their plain gains, which are already out-of-sample.
3. If two are within 2 points, pick the lower stability standard deviation; if still tied, the simpler (C, then A, then B).
4. If no method beats `v13`'s worst case, ship only common changes 1 and 3 and say so.

## Release

- Version 1.4.0: `CHANGELOG.md`; `SKILL.md` and `README.md` accuracy text replaced with the new measured numbers (per course, worst case, and how measured); `references/lessons.md` gets a section on this check, including the DAA fix-pass regression and why prefixes and fixed weights were removed.
- Unit tests for each method on small synthetic inputs, the family rule, the prior, and that backtest/holdout use the configured method.
- After release, regenerate the owner's ML forecast (`ML/predictor`, exam 1 Dec) with the new default and freeze both the v1.3 and the new ranking before the exam (`blind_v13/`, `blind_v14/`) so the ML paper becomes a fifth blind test. Same for Microcontrollers and AI when set up.

## Left to the builder

- Code structure inside `predict.py` (e.g. a `rank_topics(method, …)` function) and how `evaluate.py` reuses it without duplicating `predict.py` logic.
- Exact table formatting of the harness output.
