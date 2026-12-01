# Changelog

All notable changes to the KTU exam predictor skill. The format follows Keep a Changelog 1.1.0, and versions follow Semantic Versioning 2.0.0:
- **Major:** a command, a flag or a study-folder file changes in a way that old folders or old instructions break.
- **Minor:** new features, with everything old still working.
- **Patch:** bug fixes only.

When you release, bump `metadata.version` in `SKILL.md` to match the newest heading here; a test checks the two agree.

## [1.7.0] - 2026-12-02

### Added
- **Scheme-aware practice sets.** `FORECAST.md` separates the compulsory Part A review, worked drills and mock sets from the ranked topics. For 2024-scheme exams, practice selection considers applied tasks and question depth, using the current course and model paper as evidence for format and older papers for worked variants.
- **Verified supplemental sources and answer checks.** Use verified college internals and syllabus-aligned sibling questions from `practice-sources/questions.json` separately from topic rankings and university repeat statistics, track specific `method` names, list a primary and backup Part B option per module, and attach optional `answer_check` notes (in `practice-sources/questions.json` or `papers.json`) scored under `--review`.
- **Branch-specific source lookup.** Fetch EL and CSE series papers, college models, notes and EL semester syllabus sections by course and semester, keeping college internals separate from university PYQs.
- **Per-question opt-in from `review:` papers.** Questions explicitly marked `"checked": true` inside `papers.json` entries with `extract_status: "review: ..."` now enter `worked_review`, `part_a_review` and `answer_checks` without marking partial groups as intact whole options.
- **Short-Part B review fallback and uncovered-topic gaps.** `part_a_review` tops up uncovered topics with short (`<= short + 1` marks) standalone Part B subparts when Part A prompts are scarce, and `FORECAST.md` / `results.json` (`uncovered_topics`) list module topics with zero practice prompts.
- **`ktu.py practice-init` and duplicate model detection.** `fetch.same_model_paper` flags downloaded college model PDFs matching `model/` (`duplicate_of_model`), and `practice-init` (also run during `prepare`) generates an unverified `practice-sources/questions.json` skeleton from non-duplicate PDFs.
- **Complete Part B choices with source marks.** Preserve intact options where possible, combine suitable independent subparts, and show gaps when there is insufficient verified material. A short fragment no longer becomes a whole option by relabelling it. A second set is optional and needs distinct tasks rather than a different topic in every slot.
- **Practice coverage scoring.** `score.py --practice` scores hand-reviewed, method-and-depth matches by Part A, Part B module and set. `--review` adds the separate drills and their combined coverage. Topic coverage remains a separate metric.

### Changed
- **Keep Part A prompts out of Part B when Part B fragments exist.** 9-mark option assembly now prefers Part B subparts over Part A 3-mark prompts.

### Fixed
- **False `data:` URI sanitization in `safety.md_safe`.** Only rewrite `data:` when it starts a `data:` URI (`data:<mediatype|;|,>`), keeping prose like `"transmitting data: C = ..."` intact.
- **Close inline file handles** in `fetch.py` `setup` and notes outline writes.

### Compatibility
- The existing topic ranking and `results.json` `paper` field are unchanged. New consumers should use `results.json` `practice`.

## [1.6.0] - 2026-11-29

Every topic now says where to read it, from the best notes ktunotes has for its module. Built from PBCST504, whose fuller SET 3 notes were being skipped and whose hand-built topics had no page numbers.

### Added
- **The best notes file per module.** ktunotes often has several sets per module (SET 1, SET 2, SET 3) of different quality. `ktu.py pages` and `prepare` now rank them, per module, in `notes/NOTES_RANKING.json`: score = 0.8 x the share of the module's syllabus items the file covers (a page matches an item by tf-idf cosine; with no syllabus, its topic names; with neither, text size) + 0.2 x usable text pages (60 = full), halved for files named problem, question, qp, pyq, solution, answer or model paper. Syllabus and contents pages count for nothing. The winner gets `"best_for_module": true` in the `materials.json` notes records, and the materials report and `FORECAST.md` gain a line per module ("Best notes for Module 1: SET 3 PBCST504 MC M1 (64 pages; covers 4 of 10 syllabus items)").
- **Scanned modules name no false winner.** When a module's best text file covers under half of it and a scan of that module is twice as long (or the module has only scans), the module is marked `scan_larger`, no text file gets `best_for_module`, and the line reads "Module 3: notes are scanned (M3 DAA, 60 pages); text notes cover 5 of 14 syllabus items".
- **`ktu.py pages <subject>`: page numbers for every topic.** Topics with no page refs (hand-built or hand-edited ones, which always had `notes: []`) get `notes` and `notes_src` from the notes text, so FORECAST shows their pages and the KTUPredict site links them. They are display refs only: the topic gets `"pages_auto": true`, and the forecast sizes it exactly as before (`predict.notes_pages` ignores them), so filling never moves a ranking. Replayed with `evaluate.py` on the frozen snapshots with refs filled, every gain matched the unfilled run. Each topic is compared with the pages of its module by tf-idf; pages come from the module's best file, and a lower-ranked file is used only when the better ones have no matching page. A page must be about the topic: cosine 0.12, a third of the name's words, mentioned at least twice, and never a syllabus or contents page. Matches merge into at most 3 ranges (a gap of 1 page is bridged), 12 pages in all. A topic with no match keeps `notes: []` (added when the key was missing) and shows "not in notes". Topics that already have refs, pieces of a split, tags and every other field are never changed, and a topic without a name or with a null or text `module` is skipped. Refs filled earlier are kept on a rerun (`pages --redo` recomputes them), so `prepare` twice gives the same `topics.json`. The step also adds `covers` to topics that lack them. `prepare` and `topics` on an existing `topics.json` do it too.
- **`fetch.notes_file_module`** reads the module from a notes file name (M1, MOD 3, Module 1, Roman numerals after MODULE/MOD); a name covering several modules is "all". A range is "Mn-k" with k greater than n ("M1-M4", "M1-4", "M1-2", "Module 1 and 2"); a part number is not ("M2-1", "M2-2 notes" are module 2).

### Changed
- **A new `topics.json` draft reads each listed topic from the module's best notes file** (`notes_see`), and listed topics get `notes` page refs like the rest, as display refs (`pages_auto`): their prior still comes from the ktunotes `weight_hint`. The fill runs after the syllabus and past-question steps of the draft.

### Fixed
- **Keep every notes set** (a713f57). ktunotes keeps several sets of notes ("SET 1", "SET 3") that reuse file names. The first file of a name won and the others were skipped, which lost PBCST504's fuller SET 3 notes for modules 1 and 2. A later file with the same name and a different Drive id is now saved as "<set folder> <name>"; one with identical content is still kept once. The set folder is the immediate parent (`NOTES/SET 2/x.pdf` becomes "SET 2 x.pdf"), more parents are added if that name is taken too, so NOTES/SET 1, SET 2 and SET 3 keep all three.
- **"M1-M4" files were pinned to module 1.** A notes file named for several modules took the first module in its name; it now has no module until a page heading says which.
- **Removing a duplicate notes file deleted other files' page images.** Only images named `<stem>-<digits>` (the names `render_pages` writes) are removed now.
- **A long prefixed notes file name lost its `.pdf`** when truncated to 150 characters; the extension is kept. Notes file keys are case-normalised on Windows, and `materials.json` flags match backslash paths.

## [1.5.1] - 2026-11-29

### Fixed
- **`prepare` no longer splits an existing `topics.json`.** A rerun kept the topic list, as documented, but then split its coarse topics again and moved hand-checked questions into the new pieces. On a real rerun this added 16 subtopics to one course and re-tagged 67 of its questions, and its ranking fell below random on the model paper. Splitting now runs only on a topic list drafted in the same run; `ktu.py split` still does it on request.

## [1.5.0] - 2026-11-29

Forecasts now carry what a later reader needs: a link to each notes PDF and the "different course" warning. Course paperwork no longer turns into topics, and courses kept in semester folders are updated in place. Built from setting up PBCST504, whose old course (CST307) shares almost nothing with it.

### Added
- **Notes records in `materials.json` carry a `url`**: the Drive `/file/d/<id>/view` link of each notes PDF, so a reader of the forecast can link the notes, not only name them.
- **The "looks like a different course" warning is stored in `results.json` `warnings`** (and so in `FORECAST.md`), not only printed by `prepare`, so whatever reads the forecast later can see it.
- **A predecessor forced with `--old` is remembered** in `subject.json` (`forced_old`), the way `--skip-old` already was, so a later `prepare` keeps it.

### Fixed
- **Course paperwork no longer becomes topics.** One filter (`ADMIN_JUNK` in `ktu.py`) drops the project/PBL and assessment parts of 2024 syllabi ("Suggestion on Project Topics", "Some of the examples would be", "Creativity in solutions and approaches") and the frame of notes files ("Learning Objectives", "Module Summary", "Question Bank") from syllabus items, notes headings and the final topic list. The syllabus parser also stops at the project section. Whole phrases only: "Reinforcement Learning", "Evaluation Metrics" and "Presentation layer" stay.
- **Subject folders grouped by semester are found** (`<study dir>/S5/<SHORT>/predictor`). Before, `prepare`, `status` and `predict` with a course code only looked one level down, so `prepare` made a second, empty folder; `short` stays the folder's own name.

## [1.4.0] - 2026-11-29

**Licence change:** from this version the skill is under the GNU Affero General Public License v3 (AGPL-3.0-only) instead of MIT. It stays open source: anyone may use, change and share it, but a changed version that is distributed or run as a network service must publish its source under the same licence. Versions up to 1.3.0 remain under MIT, and `NOTICE` keeps the MIT notice for code contributed under it.

The ranking now beats random on every real paper it was replayed on, and the backtest and holdout tables measure the ranking `FORECAST.md` publishes. Built from the DAA fix-pass regression: after its inputs were improved the forecast fell from 78% to 30% of marks at 40% of the syllabus (random 53%), because of the ranking, not the data.

### Added
- **Three ranking methods beside v1.3**, picked with `"rank_method"` in `subject.json`: `marks` (marks carried in past papers, model paper twice, never-asked topics by notes size), `blend` (`w = P / (P + k)` history weight, `rank_k`, default 2) and `rankavg` (percentile-rank average). `v13` keeps the old fixed 0.25 blend.
- **`scripts/evaluate.py`**: replays frozen forecasts with each method on hand-tagged real papers, picks the global `k` leave-one-course-out, measures stability under perturbed notes weights and topic names (the decision input), plus two report-only perturbations (one past paper dropped; 15% of tags moved within their module), and applies the decision rule. `references/eval_manifest.example.json` shows the manifest shape; manifests and snapshots stay outside the repository. Results: `docs/superpowers/specs/2026-11-29-robust-ranking-results.md`.
- `results.json` records `rank_method`, `rank_k`, `history_weight` and `score_kind` (`probability` for `v13` and `blend`, `score` for `marks` and `rankavg`), and every topic's past-paper `marks`; `FORECAST.md` names the method.

### Changed
- **The default ranking is `marks`.** On four courses (eight frozen forecasts) its worst course gains 18.8 points over random, against 18.6 for v1.3, and perturbing notes weights and topic names moves its gain by 0.4 points (v1.3: 7.6). That figure is near zero by construction: `marks` ignores names and uses notes only for ties. On the two report-only perturbations it is no steadier than v1.3: dropping one past paper moves the gain by 1.4 points (v1.3: 1.3) and moving 15% of tags by 3.5 (v1.3: 2.4, the least stable with blend). The case for `marks` is the equal worst case, immunity to the name and page-range failures, and being above random on every entry.
- **`alpha_history` is read only by `v13`.** Every existing `subject.json` carries it, so honouring it elsewhere would have kept every course on the old method. `fetch.py` no longer writes it.
- **Backtest and holdout score the configured method** (they used to score the history model alone). The history-only and notes-only curves stay for comparison. A held-out model paper no longer boosts its own topics, including the `model` flags `ktu.py` writes into `topics.json` from that paper.
- **`FORECAST.md` labels follow the method.** For `marks` and `rankavg` the study-order column is "Score (0-1)", not "P(asked)", so the top topic no longer reads as a certain 1.00, and `marks` shows a "Marks" column instead of "history". With no usable papers, `marks` says topics are ordered by notes size.
- **The "nearly equal" module warning** for `marks` and `rankavg` fires when a module's top topic scores within 10% of its median topic (the 0.08 probability test stays for `v13` and `blend`).
- **Notes prior** is `log1p(pages / median)`, capped at 2.5, for the new methods (v13 keeps the square root). It widens the spread below the median compared with the square root; it does not compress it there.
- **Topic families come only from a `family` field or a split topic's parent.** The "Name:" prefix rule is gone for the new methods (kept for `v13`), because clean names pulled weak pieces to the top (DAA: "Union by Rank", asked once, ranked 8th).

## [1.3.0] - 2026-11-28

Ranks parts of one topic together, says how deep each module's Part B needs a student to go, and lists the notes sections inside each topic. Built from two real papers scored blind: DAA lost 11 marks to a heavily asked topic split into four small ones, and CN to sections hidden inside broader topics.

### Added
- **Topic families.** Parts of one topic are ranked as one family, by the chance any of them is asked (pieces split from one topic: by their best piece), and sit together in the study order. A family comes from a `family` field in `topics.json`, a split topic's parent, or 2 to 6 topics in a module sharing a "Name:" prefix (not generic ones like "Module 1:"). `"family_order": false` in `subject.json` turns it off.
- **Part B depth line** in `FORECAST.md` and `results.json` (`part_b_depth`): per module, how many of its top topics past papers needed to answer one Part B question in full.
- **Covers lists.** Each topic lists the notes sections it covers (`covers` in `topics.json`, a Covers column in `FORECAST.md`), from page-top and numbered mid-page headings: "Digital line coding" shows Block Coding, Scrambling, PCM.

### Fixed
- Sentence fragments at the top of a notes page ("Two connecting devices joined by one") no longer become topics.

## [1.2.0] - 2026-11-28

Two past papers were "left out, could not read" for a user until they tinkered with them. This release makes the skill retry what failed, read what the OCR lost, and say what it found, read and used before it shows the forecast.

### Added
- **Retries.** Each paper, notes PDF, syllabus and model paper gets up to 3 tries. A download that fails, or arrives cut off or damaged, is downloaded again. A web page cut short of its declared length is retried too.
- **Materials report**, printed by `prepare` before the forecast, at the top of `FORECAST.md`, and in `status`:
  - past papers available, selected, downloaded (and how many needed a retry) and read
  - papers and questions used in the forecast
  - **Read with gaps:** used papers whose drafted questions miss question numbers, or carry numbers the paper doesn't have
  - each paper not used, with its reason (download failed, unreadable, scan not transcribed, duplicate, garbled)
  - notes, syllabus and model paper
  - files that needed more than one try, and how to fill what's still missing
- `materials.json` in the subject folder: every file `prepare` tried, its tries, whether it was read as text or a scan, and why it failed.
- **Page images for every question paper** (past papers, the model paper and the student's own papers) in `pyq/img/` and `model/img/`, even when the PDF has text. ktunotes papers are scans with an OCR text layer, which can drop question numbers, words or a Part B heading; the images are where to read them from.
- **SKILL.md step 2:** if a file still failed after 3 tries, rerun `prepare` once; then open the first message to the student with the materials report, in a fixed order.
- `metadata.version` in `SKILL.md`, and this changelog.

### Changed
- A failure that another try won't change (HTTP 403/404, a blocked link, a private Drive file) is reported after one try instead of being retried.
- A rerun of `prepare` skips papers whose page images are already there and newer than the PDF.
- `ktu.py predict` prints the materials report after the forecast summary; `prepare` prints it once.

### Fixed
- A cut-off or damaged PDF was reported as a scan or as "no text tool", and later runs kept the broken file. It is now reported as unreadable and downloaded again.
- An unreadable file from an earlier run is kept until a new copy arrives, so a failed re-download can't lose the only copy.
- A valid PDF with padding after its end marker is no longer rejected as cut off.
- An unreadable syllabus was reported as "read (0 modules)"; an unreadable model paper as found. Both now say "could not be read".
- Failure messages state the real number of tries.
- `status` counted papers the forecast leaves out as garbled; it now agrees with the forecast.
- Notes kept from an earlier run are counted, and scanned notes are no longer counted as used.

## [1.1.0] - 2026-11-26

### Changed
- `ktu.py prepare` downloads and converts papers and notes in parallel, and renders scanned pages as JPEG instead of PNG (#13, closes #12). PCCST502 on Windows: 128 s → 38 s; PBCST504 on Linux: about 70–80 s → about 30 s.
- The syllabus page and syllabus text are fetched and read once per run instead of several times.
- Scanned pages are saved as `pyq/img/*.jpg` and `notes/img/*.jpg` (previously `.png`).

### Fixed
- Notes files that ktunotes lists twice are added to `notes/OUTLINE.txt` once, so they no longer count double when topics are drafted.
- `test_hostile_file_names_and_symlinks` no longer fails on Windows.

### Docs
- README: how to use the skill in web ChatGPT or Gemini (#11).

## [1.0.0] - 2026-11-25

First tagged release.

### Added
- `ktu.py prepare "<code or name>"` builds a forecast in one command:
  - finds the course and its older-scheme predecessors (e.g. PCCST502 → CST306)
  - downloads about 10 past papers, the ktunotes notes, the official syllabus and the model paper
  - extracts the questions, drafts and auto-tags topics, and splits coarse topics into subtopics
  - writes `FORECAST.md` with a module-balanced study order, likely-repeat questions and an assembled likely paper
- `status`, `predict` and `autotag` subcommands for iterating, and `score.py` for blind scoring after the real exam.
- Measured on four real Nov 2026 papers: studying the top 40% / 60% of topics covered 67–90% / 90–95% of marks (lenient), against 48–54% / 67–73% for random topic choice.

[1.7.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.5.1...v1.6.0
[1.5.1]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.5.0...v1.5.1
[1.5.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/justhashim/ktu-exam-predictor/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/justhashim/ktu-exam-predictor/releases/tag/v1.0.0
