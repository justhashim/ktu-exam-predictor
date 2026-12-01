# Lessons from checking a forecast against a real paper (CN, PCCST501, Nov 2026)

If the local study folder has one, the full record is in `<study dir>/CNW/FINDINGS.md`.

**What was done:** 8 old-course (CST303) papers → topics built from those papers → a history model. Its backtest on old papers claimed 94% of marks for the top 35 topics.

**What happened:** the first PCCST501 paper gave **83%** for the top 35 topics. The causes:
- **14 of 60 marks fell on topics missing from the list:** PPP, 4B/5B and 8B/10B, PCM, scrambling. They were new-scheme notes content that never appeared in old papers.
- **The setter followed the ktunotes notes and the textbook.** All 26 sub-questions were in the notes, several as the textbook's own worked examples (Stop-and-Wait 1 Mbps / 20 ms / 15 packets; MAC 47:20:1B:2E:08:EE; FDM with guard bands).
- **About half the sub-questions were reworded old-course questions.** Exact wording rarely repeats.
- **The student who used it had one night,** got through about 7 topics in rank order. The paper was hard; results are not out yet.

**What was changed (now the method in `scripts/predict.py`):**
- **Topics come from notes sections**, with page counts.
- **Notes prior:** more pages plus the model-paper flag give a higher prior.
- **The forecast is a blend:** 0.25 × history + 0.75 × notes.
- **The study order is module-balanced.**
- **New-course papers count 3×** when ranking likely questions.
- **Re-scoring the same paper:** notes-heavy blends reach 90% at the top 35 topics; history only reaches 78%; random reaches 66%. The weights were chosen on that one paper, so the real gain is smaller.

**What this means when you predict:**
1. **Notes first, papers second**, for every course that changed scheme.
2. **Teach whole topics with every past wording**, plus the worked examples in the notes, not single "likely questions".
3. **Balance the modules.** Each 2024-scheme module carries 15 of the 60 marks (two Part A questions plus one Part B choice).
4. **State accuracy as measured** ("about 80–90% of marks if you cover the top 30–35 topics; this was tested on one paper"). Never "90% guaranteed".
5. **Time is the main limit.** Help the student start early, and put the topics with the most marks first.

**Later checks (automatic pipeline), scored on hand-checked tags by share of the syllabus:**
- **Ranking by topic count flattered coarse topic lists.** With 17 topics, "top 25" meant everything. Measure by share of the syllabus (notes pages) instead.
- **Scoring a paper with its own automatic tags inflates results.** A mis-tag into a popular topic counts as covered. Score with hand-checked tags.
- **Topics from notes headings alone did no better than random.** The ktunotes topic list, plus notes content it misses, plus splitting coarse topics by groups of past questions, beat random by about 15–24 points (hand-built: about 25).

# Second check: PCEOT501 Microcontrollers and Embedded Systems (Nov 2026), scored blind

**The setup:** the worst case.
- **PCEOT501 belongs to Electrical and Computer Engineering ("EO"),** a branch new in the 2024 scheme, and Nov 2026 was its first exam. A new branch has no past papers anywhere, and ktunotes may not cover it for a while.
- **ktunotes had nothing for PCEOT501:** no catalogue entry, notes, topic list, model paper or past papers. The skill could not resolve the code; `--name` fixes that.
- **Expect this for every new branch.** Predecessors must come from other branches, by course name; sibling notes come from established branches (here ECE and CSE).
- **The only predecessor was RAT206,** a 2019-scheme S4 course from another branch. It had 7 distinct papers, all OCR'd scans hand-transcribed (2 were re-uploads of other sessions).
- **Topics came from clusters of RAT206 questions,** with old modules mapped 5 → 4 by guess.
- **The forecast was frozen** (`PCEOT501/predictor/blind_auto/`) before the paper was opened. The paper was then hand-tagged and scored with `score.py`.

**Results (share of the syllabus studied → share of marks):**

| Tags | 40% | 60% | Ceiling (whole list) |
|---|---|---|---|
| Lenient | 58% (random 40%) | 77% (random 57%) | 82% |
| Strict | 45% (random 26%) | 57% (random 38%) | 57% |

The ranking beat random by about 18 points. The ceiling was the problem: what the list lacked, studying could not reach.

**What the old papers could not show:**
- **A whole ARM module (Module 4: 20 of the 96 marks on the paper):** programmer's model, operating modes, conditional execution, ARM programs (GCD, counting 1s). RAT206 had no ARM.
- **About 25 marks of 8051 programs and numericals, in the CO3/CO4 style:**
  - flags after ADD, Timer Mode 1 delay, baud rate with SMOD, IE instructions
  - port toggling with delays, Timer 1 delay programs, serial receive, Timer 0 ISR square wave
  - assembler directives
  - The 2019 RAT206 papers were mostly descriptive.
- **The modules were reshuffled:**
  - M1: embedded basics + 8051 architecture
  - M2: 8051 programming
  - M3: timers, serial, interrupts, interfacing
  - M4: ARM
  - The proportional 5 → 4 guess was wrong, and RAT206's Arduino, embedded-design and RTOS modules were barely asked (2 Part A questions).

**What would have worked:**
- **Notes of similar courses in other branches,** which `fetch.siblings()` finds by name.
- **PBECT404 Microcontrollers (ECE) notes,** based on Mazidi, contain every 8051 numerical and program pattern in the paper.
- **PBCST504 (CSE) notes cover ARM concepts:** programmer's model, privileged/unprivileged modes, RISC. They have no ARM assembly programs.
- **Together** they raise the strict ceiling from 57% to about 87%. This rule was found after seeing the paper, so treat the gain as optimistic.
- **Their automatic topics were junk** (notes-page headings like "Sjmp Done"). Build such topics by hand from `OUTLINE.txt`.

**What this means when you predict:**
1. **For EL, check the syllabus and CET SAC first.** Ask the student for materials that may exist if their absence blocks the forecast. When there are no same-course university papers, cover the official syllabus and use college internals as practice evidence rather than PYQ statistics. Use validated predecessor or sibling material only for overlapping topics.
2. **The module headings alone (from the syllabus or the paper's CO list) would have exposed the ARM module.** Ask for them.
3. **For 2024-scheme microcontroller-type courses, expect calculations and programs** with an 11.0592 MHz crystal. Teach worked timer, baud and delay numericals and the standard programs, not only descriptions.
4. **Score a real paper only against a snapshot frozen before opening it** (`score.py`). The `predict` holdout is optimistic once topics are edited after the exam: here it showed 80–95%.

**Later the same day: the official syllabus.** syllabus.ktunotes.live had PCEOT501's syllabus PDF, even though ktunotes had no notes for the course.
- **Every question on the real paper was in it,** ARM module included. The module headings match the paper's modules.
- **Results:** one topic per syllabus item, plus the same 7 RAT206 papers, scored on strict hand tags. Studying 40% / 60% of the syllabus covered **67% / 90%** of marks (random 49% / 68%), with a ceiling of 100%. The papers-only forecast got 45% / 57%, with a ceiling of 57%.
- **Where the gain comes from:** mostly the topic list itself. Random choice from the syllabus beats the papers-only forecast. The ranking is nearly flat with no notes (equal priors), so cover every item.
- **Caveat:** the parser was written after seeing the paper, so this is not a blind result.
- **How to apply:** `prepare` fetches the syllabus for every course (`syllabus/`, `MODULES.md`). With no notes, its items become the topics. Check `MODULES.md`, because a module number in the table can land a few lines off (here the 8051 Timer heading went to module 2; the paper also asked timer questions in module 2).

**Later check with CET SAC:** Its two verified PCEOT501 internals add ARM registers and modes, 8051 serial receive and a Timer Mode 1 toggle exercise. Hand-mapping those methods to the university paper raises the original RAT206-only strict ceiling from 34/60 to about 42/60, against 60/60 for the syllabus rebuild. This is retrospective coverage, not a new blind score. The internals are useful for worked practice; they still miss application variants such as the ARM GCD and bit-count programs.

**PCEOT503 Power Systems (EL):** EEE's EET301 Power Systems I is useful for generation, transmission and switchgear; EET304 Power Systems II is useful for faults, load flow and stability. Use only syllabus-matched questions and reassign modules by content rather than old question number. Together eight papers from each old course closely matched 16 of 22 question units across two PCEOT503 CET internals, with 5 partial matches. This is topic overlap, not university exam accuracy. The EEE PCEET501 model is another practice source for overlap in generation, transmission and protection. Keep the current syllabus as the coverage checklist, particularly its newer energy topics and the qualitative-only Gauss–Seidel scope.

# Use every source together (PBCST504 setup, 25 Nov 2026)

Setting up PBCST504 Microcontrollers showed what a single source misses:
- **The syllabus said the exam is 40 marks** (8 × 2 + 4 × 6, a project-based course), not the assumed 60. The marks check and the assembled paper were wrong until this was read.
- **The older course was a different subject.** CST307 (8085/8086/8051, 8254/8255) was picked by name, but PBCST504 is ARM Cortex-M / STM32, and its old questions became the "likely questions". Word overlap alone doesn't catch this, because microcontroller courses share "interrupt", "timer" and "serial". Chip names do: RAT206 (8051/Arduino) against the ARM syllabus had 93% of its chip-naming questions about chips the syllabus never names, against 40% for its real successor PCEOT501.
- **The official model paper showed the style:** STM32 HAL code, baud-rate timing, CAN frame IDs and FreeRTOS `xTaskCreate` parameters. That is more programming than the notes suggest.
- **The ktunotes topic list misses syllabus items.** For DAA, the syllabus check found Disjoint Sets / Union-Find, Randomized Algorithms (Monte Carlo, Las Vegas) and Bin Packing missing from the list.

**How to apply:** `prepare` now fetches the syllabus and model paper for every course, applies the syllabus exam pattern, adds uncovered syllabus items as topics, warns when an older course doesn't fit (`--skip-old`), and lists the materials used at the top of `FORECAST.md`. Calibration: the right predecessors scored 69–95% syllabus match; wrong ones scored 10–17%, or showed 87–93% chip mismatch. That's 7 pairs plus drafted (OCR) papers, so it's a guide, not a guarantee.


# DAA PCCST502, first real paper (Nov 2026), scored blind

Snapshot `DAA/predictor/blind_nov2026/`, paper `nov2026_actual.json`.
- **Topic list: 100% ceiling.** Every one of the 24 questions fit an existing topic, with no `NEW_*` tags. 22 of 25 topics were asked, so the paper covered nearly the whole syllabus.
- **Topic ranking: the ranking the student used beat random; the `FORECAST.md` blend did not.** Two rankings were scored on the same paper:
  - **The study page's ranking, which the student studied from** (29 topics by past-paper marks, model paper counted double). Its top 15 covered 49 of 60 marks (choices counted as the exam allows). The same 15 topics picked at random covered 38 on average (20,000 draws), and the first 15 in syllabus order covered 30. Adding the predicted paper brought it to 56 of 60.
  - **The `FORECAST.md` blend** (notes-heavy prior, a = 0.25): worse than random. Studying 40% / 60% of the syllabus covered 37% / 48% of marks, against 53% / 71% for random choice. The prior pushed big-page theory topics up: complexity of code (ranked 3) and algorithm basics (ranked 10) were not asked, while recurrences (recursion tree, substitution/iteration, Master), ranked 18, 22 and 25, carried all of Module 1 Part B (18 marks).
- **Question level was strong.** About 21 of 24 questions had a recognisable past version in the repeat list. Near-verbatim: Las Vegas vs Monte Carlo, vertex cover NP-completeness, recursion tree T(n/a)+T(bn)+cn, linked-list UNION, matrix chain with dimensions 5x4, 4x6, 6x2. The study page's predicted paper plus its backups covered almost every question. The only gap was Best Fit. A6, the backtracking control abstraction, was in the Backtracking topic card's answer but not in the predicted paper, which asked 4-queens in that slot. When a topic's past questions alternate between a definition and an example (control abstraction vs 4-queens), put both in the predicted paper or its backups.
- **How to apply:**
  - **Before grading a forecast, ask which list the student studied from, and score that one.** Here the study page's list and `FORECAST.md` gave opposite verdicts on the same paper.
  - **When the past-paper-marks ranking and the notes-weighted blend disagree, don't trust the blend's order on its own.** On this paper the notes prior ranked long theory sections above the topics the setter asks every time. That's one paper, so check it on the next course rather than treating it as a rule.
  - **For a 2024-scheme course whose papers touch nearly every topic,** tell the student to cover every topic and drill the repeat list. Don't let them skip low-ranked topics. Recurrence topics in a "Module 1 = analysis" course are Part B staples whatever the notes prior says.

**Where the study page's 11 missing marks went (checked 28 Nov 2026).** Scored with the exam's choices (all of Part A, the better question of each module in Part B):
- **Top 15 of 29 topics: 49 of 60.** Every lost mark came from topics ranked 16 to 27:
  - **Module 1 Part B, 4 marks.** Each question paired a recurrence method near the top (recursion tree #11, Master #17) with one near the bottom (substitution #25, iteration #27). Answering either question needed both.
  - **Module 3 Part B, 4 marks.** Each question paired a top-10 topic (fractional knapsack #8, matrix chain #9) with a shortest-path algorithm just below the cut (Floyd–Warshall #16, Dijkstra #19).
  - **A4, 3 marks:** topological sort, #18.
- **Plus the predicted paper: 56.** It held topological sort and Floyd–Warshall. Module 1 still lost 4: the main paper had the Master theorem and the recursion tree, but not substitution or iteration.
- **Plus the predicted paper's backups: 60 of 60.** The Module 1 backup was "(a) substitution method, (b) iteration", which is nearly the pairing the setter used.

**Why:**
1. **One heavily asked topic was split into four small ones.** Recurrences were in every past paper: all 8 CST306 papers (10 to 25 of 100 marks) and the model paper. Split into recursion tree, Master, substitution and iteration, each looked minor. Together they average about 5.8 marks a paper, more than the page's #1 topic (randomized algorithms, about 4.6). The skill's own `split_topics` can do the same, which is why `FORECAST.md` ranked them 18, 22 and 25.
2. **Part B questions come in pairs.** A 9-mark question has two parts, usually from two topics in the module. Answering one question per module only helps if you know both parts of one question, so a top topic is worth its marks only when its usual partner is studied too.
3. **The cut-off fell where four topics sat close together** (ranks 16 to 19), and they cost 7 of the 11 marks.

**How to apply:**
- **Rank parts of one topic as a family**, by their combined marks, and teach them together.
- **For each module, check that the study list covers both parts of at least one Part B question**, using the pairs past papers set.
- **Tell the student the backups count.** On this paper they held the last 4 marks.

# Robust ranking check (29 Nov 2026)

**What happened:** DAA's first automatic forecast scored 78% of marks at 40% of the syllabus (random 50%). After a fix pass that improved every input (all papers transcribed, model paper added, topics matched to the syllabus, tags corrected) the same course scored 30% (random 53%). Better data, worse forecast: the ranking was the cause.

**Why (the v1.3 ranking):**
1. **Prefix families.** Topics of a module sharing a "Name:" prefix were ranked as one block, so cleaner topic names ("Disjoint Sets: ...", "Branch and Bound: ...") pulled weak pieces up. "Union by Rank", asked once, ranked 8th.
2. **A notes-heavy fixed blend.** Probability was 0.25 x history + 0.75 x notes prior whatever the number of papers, and the prior grows with notes page counts, so re-measured page ranges moved the ranking more than nine clean papers did. Bin packing, asked in 8 of 8 papers, ranked 28th with one notes page.
3. **The 0.25 was chosen on one paper** (CN).
4. **The backtest measured the wrong thing.** It scored the history model's order, not the order `FORECAST.md` published.

**What changed:** families only from a `family` field or a split topic's parent; four selectable methods (`v13`, `blend`, `rankavg`, `marks`); a notes prior of log1p(pages/median) capped at 2.5 (it widens the spread below the median); backtest and holdout score the published ranking and a held-out model paper no longer boosts itself; `evaluate.py` chooses the default on frozen real-paper tests.

**Result:** `marks` (marks carried in past papers, model paper twice, never-asked topics by notes size) was chosen. Over four courses its worst course gained 18.8 points over random (v1.3: 18.6; blend and rankavg 14.4 out-of-sample), and its gain moved 0.4 points under perturbed notes weights and topic names (v1.3: 7.6). That figure is near zero by construction (`marks` ignores names and uses notes only for ties), so it is weak evidence. Two perturbations added afterwards, gain sd in points (v1.3 / blend / rankavg / marks): drop one past paper 1.30 / 1.40 / 1.10 / 1.36; 15% of tags moved within their module 2.35 / 3.51 / 3.10 / 3.49. On tag noise `marks` is the least stable, with blend. The worst-case margin is small (+18.8 against +18.6); what supports the default is that equal worst case, immunity to the name and page failures that motivated the change, and being above random on every entry. The DAA paper was not used to choose: on it `marks` gained +29.6 and +10.1 points over random, v1.3 +26.7 and -21.1.

**How to apply:**
- **Don't set a weight on one paper.** A parameter earns its place only by holding up leave-one-course-out across courses.
- **Measure the ranking you publish,** not a component of it.
- **Test inputs that change,** not only the inputs that landed well: perturb page counts and topic names and check the order stays put.
- **Topic size is untested:** in every blind snapshot the effort ("share of the syllabus") is effectively the topic count (no page ranges) and `marks` ignores topic size, so this check cannot show whether `marks` over-picks big topics once page sizes vary.
- **The frozen snapshots carry their notes prior as weight hints,** not page counts, so the page-count prior was not exercised by real notes in this check. Re-check when snapshots with real page ranges exist.

# Application depth and mock sets (November 2026 papers, v1.7.0)

- **PCCST503 Machine Learning:** the published top 12 covered 45/60; both old sets covered 29/60. The real paper asked for decisions from scenarios and complete procedures: diagnose underfitting from training and test errors, compare every ID3 attribute, run two K-means iterations, and compute PCA from the covariance matrix. Several useful older variants were already in the inputs. The PDFs used shallower prompts and promoted some 2–4 mark fragments to 9 marks.
- **Retrospective v1.7 replay on saved inputs:** using hand-judged matches for the same work at comparable depth, ML's one complete mock covered 25/60; with its drills the coverage was 36/60. Compulsory coverage was still 3/24. Do not present a single mock as a substitute for the topic list or short-question review.
- **Other actual-paper checks:** the mock covered 54/60 on GYMAT301, 49/60 on GAMAT301, and 35/60 on DAA using the repaired inputs. PCEOT501 scored 6/60 from the original predecessor-based inputs and 3/60 from the syllabus-tagged variant; the available exercises still missed the exam's assembly programs and ARM tasks. The archived CN inputs had no source papers that passed extraction validation, so no usable set was scored. Some repaired topic lists used post-exam information; these are development replays and do not establish future accuracy.
- **Use the current syllabus and 2024 examples for depth,** and use 2019 variants where they teach the same steps. The type of application varies by subject: an ML diagnosis, a worked recurrence, an ARM program, a circuit or network diagram, and a mathematical proof demand different practice even when the topic tags overlap. Review source marks, full Part B choices, and Part A independently of topic rankings.

**PCEOT503 Power Systems follow-up:** The first-sitting mock prepared 23/60 on the November 2026 paper, or 28/60 with its worked review. The automatic replay fed two CET internals and syllabus-matched exercises from EEE through the practice-only input; the actual remained outside the generator. Two complete new mocks covered 20/60 together, 28/60 with the selected review prompts, and 39/60 with reviewed answer checks. The old package covered zero full Part B options; the new package covered two (Modules 2 and 3). Answer checks mattered: the disc-capacitance recurrence transferred to the three-disc derivation, the Gauss–Seidel check listed the three bus specifications, and the equal-area calculation explained the stability boundary. This was a retrospective comparison with a larger study package, not evidence of better mock-only prediction.

**PCCST501 Computer Networks follow-up (`v1.7.0`):** On CN's archived inputs, all four `CST303` past papers had `extract_status: "review: ..."` due to OCR drops, so `practice.build` excluded all 73 old-scheme questions and produced zero worked drills until the two college internal scans (`Series 1` and `Series 2`) were transcribed into `practice-sources/questions.json`. The supplemental index also listed a selectable-text copy of the exact same university model paper (`MODEL_PCCST501`, scanned elsewhere), so `fetch.same_model_paper` and `ktu.py practice-init` now flag and skip duplicate model papers automatically. On the November 2026 CN paper (`60` marks), strict `Set 1` covered `18/60`, `Review drills` covered `12/60`, and `Sets + review` covered `23/60`. Two `v1.7.0` fixes improved this without touching rankings: allowing short (`<= short + 1` marks) standalone Part B subparts as `part_a_review` fallbacks raised `Review drills` to `17/60` (adding `MODEL_PCCST501:B15b`), and letting individually `"checked": true` questions from `"review:"` papers enter drills unlocked 23 clean `CST303` questions (including `Y24_CST303:A6` on TCP 3-way handshake), lifting `Review drills` to `20/60` and `Sets + review` to `26/60` strict (`40/60` lenient: `26/60` `Set 1`, `34/60` `Review drills`). Part A still scored `3/24` strict (`12/24` lenient) because HTTP persistence, MAC classification, PPP authentication and 4B/5B vs 8B/10B block coding had no prompts in the model, `CST303` or internal papers — `FORECAST.md` now lists `Uncovered topics` per module under worked drills so future agents teach those directly from the notes.
