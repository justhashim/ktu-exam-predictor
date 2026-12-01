<div align="center">

# KTU Exam Predictor

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#install)
[![Agent skill](https://img.shields.io/badge/agent-skill-d97757.svg)](https://www.npmjs.com/package/skills)
[![Tests](https://github.com/justhashim/ktu-exam-predictor/actions/workflows/tests.yml/badge.svg)](https://github.com/justhashim/ktu-exam-predictor/actions/workflows/tests.yml)

Tell it your KTU subject. It tells you which topics to study first.

</div>

## Index

**For students:** plain words, no jargon
- [What it does](#what-it-does)
- [Does it work?](#does-it-work)
- [Install](#install)
- [Use it](#use-it)
- [Use it in web ChatGPT or Gemini](#use-it-in-web-chatgpt-or-gemini)
- [Is it safe?](#is-it-safe)
- [Licence](#licence)

**For developers:** how it's built and measured
- [Pipeline](#pipeline)
- [Sources and how each is used](#sources-and-how-each-is-used)
- [Ranking model](#ranking-model)
- [Evaluation](#evaluation)
- [Command line](#command-line)
- [Data files](#data-files)
- [Security design](#security-design)
- [Tests, CI and contributing](#tests-ci-and-contributing)

---

# For students

## What it does

You type something like *"predict DAA, exam on 27 Nov"* into an AI coding agent (Claude Code, opencode and others). The skill then:

1. **Collects everything about the subject:** the official syllabus, the module notes, about 10 past question papers (including the older version of the course), the official model question paper, and college internals or branch syllabus sections where available.
2. **Reads every question** from those papers, with its marks.
3. **Works out which topics come up most,** and which take the most space in the notes and syllabus.
4. **Gives you a study plan:** topics in order, module by module, with every past version of each question, plus a Part A review, worked drills, and source-backed practice sets.
5. **Teaches it,** one topic at a time. Say "next" to move on.

It takes about a minute, and it's free: plain Python, nothing to install from pip, no accounts.

## Does it work?

**How we check it.** Say a subject's syllabus is 10 chapters, and you only have time for 4.
- **With the tool:** you study the 4 chapters it ranks highest.
- **Without it:** you pick 4 chapters at random.

Then we take the real exam paper and count how many marks you could have answered each way. The forecast only sees material from before the exam. No peeking at the paper it's tested on.

**Numbers for version 1.4.0.** We took forecasts frozen before four real Nov 2026 exams (eight versions in all), re-ranked them with the default method, and scored them on the real papers, with every question tagged by hand. Each cell is the share of the paper's marks you could answer after studying the top 40% or 60% of the syllabus. Random is the average of 500 random topic orders.

| Real exam (Nov 2026) | Top 40% studied | Top 60% studied |
|---|---|---|
| **Computer Networks** (PCCST501) | **77%** (random 51%) | **95%** (random 69%) |
| **Microcontrollers & Embedded Systems** (PCEOT501), automatic topics | **67%** (random 40%) | **72%** (random 57%) |
| PCEOT501, topics from the syllabus | **72%** (random 49%) | **77%** (random 68%) |
| **Maths for Electrical & Physical Science 3** (GYMAT301) | **95%** (random 48%) | **100%** (random 68%) |
| **Maths for Computer & Information Science 3** (GAMAT301) | **85%** (random 51%) | **90–95%** (random 73%) |

Averaged over 30%, 40%, 50% and 60% of the syllabus, the forecast beat random by 15 to 41 points on every one of the eight versions. **The worst case is +15.5 points** (PCEOT501 from syllabus topics). These are lenient scores: a question counts if a topic you studied holds it. Strict scores weren't re-measured for 1.4.0.

**Practice sets (version 1.7.0).** Topic rankings tell you which chapters matter, not whether a single mock covers every calculation or derivation step. Across seven Nov 2026 exams (`score.py --practice --review`, strict matching out of 60 on retrospective replays), sets covered **54/60** on GYMAT301, **49/60** on GAMAT301, **35/60** on DAA, **36/60** with worked drills on ML (PCCST503), **26/60** with review drills on CN (PCCST501, 40/60 lenient), **39/60** on Power Systems (PCEOT503) when verified internals and answer checks were supplied, and **3–6/60** on PCEOT501 where the saved inputs missed the exam's assembly programs.

> [!WARNING]
> **The topic-ranking method was chosen on four courses, and the v1.7.0 practice checks across seven Nov 2026 courses are retrospective replays, so treat all numbers as rough.** The tool tells you which **topics** matter and builds source-backed practice, not the exact exam questions. Cover every module, because each one carries the same marks. No forecast replaces studying.

## Install

With the [`skills`](https://www.npmjs.com/package/skills) tool:

```bash
# Claude Code, for all your projects
pnpm dlx skills add justhashim/ktu-exam-predictor -g -a claude-code

# opencode, for all your projects
pnpm dlx skills add justhashim/ktu-exam-predictor -g -a opencode
```

`npx skills add …` and `bunx skills add …` also work.

**You also need:**
- **Python 3.8 or newer.**
- **A PDF reader for the scripts.** Strongly recommended. Without it, papers download but can't be read:

  ```bash
  sudo apt install poppler-utils     # Debian/Ubuntu
  sudo dnf install poppler-utils     # Fedora
  brew install poppler               # macOS
  ```

## Use it

Just ask your agent in normal words:

```text
predict DAA, exam is on 27 Nov
what are the important topics for PCCST503?
I have the supply exam for computer networks next month, what will come?
```

You get a file called `FORECAST.md` with:
- **a materials report:** how many papers and notes were found, downloaded and read, how many went into the forecast, and why each one left out was skipped (each download is tried up to 3 times). The agent tells you this before the forecast.
- **the study order,** module by module
- **the questions most likely to come back,** with every past wording
- **practice sets and worked drills:** a compulsory Part A review, worked drills by module, source-backed practice sets with gaps noted where verified material is short, and any uncovered syllabus topics
- **warnings,** for example when there are too few papers to trust the ranking

**No notes or papers online for your subject?** That's common for new branches. The agent asks you to drop your own into a folder. Phone photos of question papers are fine. If you don't have any, it carries on with what it can find.

Your files go in `~/Documents/Study Materials/<SUBJECT>/` (or a semester folder under it if one already exists), otherwise in `~/KTU Exams/`.

## Use it in web ChatGPT or Gemini

ChatGPT and Gemini in the browser are chat windows: they can't reach the terminal on your computer, so they can't run the skill's scripts or save files for you. There are still two ways to use it there.

### 1. Let an agent build the forecast, then study it in web chat

Collecting the papers and ranking the topics needs a terminal. Teaching doesn't.

1. Run the skill once in an agent that has a terminal and supports skills (Claude Code, opencode and others). You get a `FORECAST.md` file.
2. Upload that file to a new ChatGPT or Gemini conversation (drag it in, or paste its contents).
3. Ask:

```text
Read this exam forecast, starting with its warnings, and tell me if the
ranking is weak. Then teach it to me module by module in the order it gives.
For each topic: explain it, show every past version of its likely questions
from the file, and work through the numericals. Wait for me to say "next"
before moving on. If the warnings say the ranking is weak, cover every
module evenly instead of trusting the order.
```

The forecast file is yours. It stays on your computer until you upload it.

### 2. Have the chatbot do the whole job (no install, no terminal)

Both chatbots read uploaded PDFs, so you can ask one to build the forecast by hand:

1. **Gather the PDFs:** the syllabus, the model paper and about 10 past papers of the course (plus its older version, if it has one). They're on syllabus.ktunotes.live, model.ktunotes.live and pyq.ktunotes.live. Photos of papers work as well as PDFs.
2. **Upload them** into a fresh conversation. If you hit the upload limit, split them across two chats.
3. **Paste this prompt** with them:

```text
You are an exam forecast tool for KTU B.Tech. Use only the uploaded
syllabus, notes and past papers — never invent a question.

1. List every question from every past paper with its marks, following the
   exam pattern in the syllabus (2024 scheme: 8 questions × 3 marks plus
   4 questions × 9 marks; older scheme: 10 × 3 marks plus 14-mark questions).
2. For every syllabus topic record: how often it was asked, how recently,
   and how much space the syllabus and notes give it.
3. Rank the topics round-robin across modules (each module carries the same
   marks), then give me:
   - a study order, module by module
   - the questions most likely to come back, with every past wording
   - a Part A review, worked drills, and practice sets that keep each question's real marks and note any gaps
4. Put warnings at the top for anything you could not read (scans, garbled
   maths) and for how many papers were usable.
```

> [!WARNING]
> **This is not the tested tool.** The numbers in [Does it work?](#does-it-work) come from the scripts. A chatbot doing the job by hand has no score at all. Treat its ranking as a rough guide and cover every module. If you can run the real thing even once, do that, especially for maths and scanned papers, which need transcribing, not guessing.

Uploading sends copies of those files to OpenAI or Google. They are past papers and public syllabus documents, so nothing private is shared.

## Is it safe?

Yes, it was built with that in mind. Papers and notes are written by other people, so the tool treats them as study material only:
- **It never runs anything** found inside them.
- **It only downloads** from the few sites it needs.
- **Anything that looks like a trick aimed at the AI is hidden,** and you're told about it.

## Licence

It's open source under the [GNU AGPL v3](LICENSE). Anyone can use it, study it, change it and share it, including for work or for money.

The one condition: if you change it and share your version, or run your version as a website or app for other people, you have to publish your source code under the same licence. So improvements stay open for every student.

Versions up to 1.3.0 were released under the MIT License, and copies of those keep their MIT terms. See [NOTICE](NOTICE).

---

# For developers

The skill is a `SKILL.md` (the agent's playbook) plus standard-library Python scripts in `scripts/`. The agent runs one command, reads the result, fixes what the status report flags, then teaches.

## Pipeline

```mermaid
flowchart LR
    A[course code or name] --> R[resolve: catalogue,<br/>predecessor codes]
    R --> F[fetch: papers, notes,<br/>syllabus, model paper]
    F --> X[extract questions<br/>+ KTU marks check]
    F --> T[draft topics: ktunotes list<br/>+ notes gaps + syllabus gaps]
    X --> G[autotag: TF-IDF cosine<br/>question to topic]
    T --> G
    G --> S[split coarse topics<br/>by question clusters]
    S --> P[predict: past-paper marks,<br/>module-balanced order]
    S --> R[practice: Part A review,<br/>worked drills, mock sets]
    P --> O[FORECAST.md + results.json]
    R --> O
```

`ktu.py prepare` runs every stage. Each stage is also its own subcommand, and every intermediate file is plain JSON that you can edit by hand.

## Sources and how each is used

| Source | Where from | Used for |
|---|---|---|
| **Syllabus** | Public syllabus PDFs (course and branch semester PDFs) | Exam pattern (`8x3 + 4x9`, or `8x2 + 4x6` for project-based courses). Topic gaps: syllabus items with TF-IDF cosine below 0.10 to every topic become topics. Matched items are added to their topic's tagging text. Predecessor fit check. Whole topic list when a course has no notes. |
| **Notes** | Public course note folders | Topic sizes (pages), which drive the prior and the study effort. Notes sections the topic list misses become topics. |
| **Past papers** | Public KTU question-paper archives | Question history. Current-course papers weigh 3x for likely questions. |
| **Model paper** | Official KTU model question papers | Added as a current-course paper. Topics it asks get the model-paper prior boost. Duplicate copies in `practice-sources/` are flagged and counted once. |
| **Practice sources** | College internals/models, `practice-sources/questions.json` | Assembling Part A review, worked drills, and practice sets with verified marks. Never enters topic rankings or PYQ repeat statistics. |
| **Topic list** | Public curated topic lists | Curated topics per module, with recurrence as a weight hint. |
| **Student's own files** | `<subject>/notes/`, `<subject>/papers/` | Picked up on every `prepare`. Photos become papers to transcribe. |

**Predecessor fit.** Older-scheme codes are found by name similarity, and a similar name can hide a different subject. Each predecessor is checked two ways:
- **Syllabus match:** the share of its questions with cosine ≥ 0.12 to some syllabus item. Under 0.5 means a misfit.
- **Chip names:** for microprocessor-type courses, the share of chip-naming questions (8085, 8051, STM32, Cortex, …) that name chips absent from the syllabus. 0.6 or more, over at least 8 questions, means a misfit.

A misfit prints a warning, and `--skip-old CODE` drops it for good. On 7 calibration pairs, correct predecessors scored 0.69–0.95 syllabus match. Wrong ones scored 0.10–0.17, or 0.87–0.93 chip mismatch.

## Ranking model

There are four ranking methods. `"rank_method"` in `subject.json` picks one. The default is **`marks`**, chosen by measurement (see Evaluation).

- **`marks` (default):** a topic's score is the marks it carried in past papers (a question's marks are split equally among its tagged topics, and the model paper counts twice). Topics never asked follow, ordered by the notes prior.
- **`blend`:** `P(t) = w · history(t) + (1 − w) · prior(t)` with `w = P / (P + k)`, P the number of papers used and `rank_k` (default 2) the one global setting.
- **`rankavg`:** the same `w`, applied to each topic's percentile rank by history and by notes.
- **`v13`:** the v1.3 method (fixed 0.25 / 0.75 blend, square-root prior, "Name:" prefix families), kept for comparison. It's the only method that reads `alpha_history`.

The backtest and holdout tables in `FORECAST.md` score whichever method produced the study order. Families come only from a `family` field or a split topic's parent, not from topic names.

- **history (blend, rankavg):** an L2-regularised logistic regression, trained on rolling windows of past papers. Its features are frequency, recency (decay 0.7 per paper), presence in the last paper, presence in the last paper of the same type (regular or supplementary), intensity and gap. It needs at least 3 papers. Below that, w falls to 0 and the order is the notes order.
- **prior:** `log1p(pages / median pages)`, capped at 2.5, which widens the spread below the median (v13: `min(2.5, sqrt(pages / median))`), scaled to the expected number of distinct topics per paper. Topics with no notes pages use a weight hint (ktunotes recurrence, or 1.0 for syllabus items). Model-paper topics get `1 − (1 − p)(1 − 0.3)`.
- **Study order:** round-robin across modules by score, because each 2024-scheme module carries equal marks.
- **Likely questions:** questions are clustered into families (TF-IDF cosine, average linkage at 0.55, at most one question per paper in a family). Each family's chance is scaled so that the expected repeats match the observed reuse rate of recent same-type papers.

## Evaluation

**Metric:** the share of a real paper's marks that are *attainable* after studying the top *k*% of the syllabus, against random topic choice.
- **Syllabus share:** sized by notes pages, not topic count, because counting topics flatters coarse lists.
- **Attainable marks:** Part A, plus the better option of each Part B pair. A question counts only if every topic it is tagged with was studied.
- **Random baseline:** the mean over 300–500 shuffled orders.
- **Tagging:** the real paper's questions are tagged by hand, so mistakes in the automatic tags can't flatter the score. Two tag sets:
  - **lenient:** the topic whose notes pages or past questions hold the content, even if its name doesn't (PPP under Framing and PCM under Modulation in CN, Maclaurin series under Laurent series in GYMAT301)
  - **strict:** only a topic named for the content. Otherwise the question gets a `NEW_*` tag that no forecast can cover. `score.py --tags strict` uses this set.
- **Freezing:** the forecast uses pre-exam material only. `score.py` scores a real paper against a frozen snapshot of the forecast.

**Practice sets (v1.7.0).** Read the compulsory Part A review and worked drills in `FORECAST.md` before relying on a mock set. The sets preserve checked source marks, avoid inflating short prompts to full questions, and list uncovered syllabus topics per module. Their coverage is separate from the topic backtest. To measure it, add a `practice_matches` list to every actual sub-question with the source IDs printed in the set, or `[]` for a miss. Credit the same work at comparable depth, even with different numbers. Run `score.py <snapshot> <paper.json> --practice`. Add `--review` to also measure the review drills and answer checks. The machine-readable output is `results.json` → `practice`.

On retrospective replays against seven November 2026 exams (strict method-and-depth matching, out of 60):
- **GYMAT301 / GAMAT301:** 54/60 and 49/60 from repaired inputs.
- **PCCST502 (DAA):** 35/60 from repaired inputs.
- **PCCST503 (ML):** 25/60 from the single complete mock, 36/60 with worked drills (Part A was 3/24).
- **PCCST501 (CN):** 18/60 from Set 1, 26/60 with review drills and clean `checked` predecessor prompts (40/60 lenient). Part A stayed 3/24 strict where short questions had no matching source prompts, which now show under uncovered topics.
- **PCEOT503 (Power Systems):** 23/60 on the first-sitting mock (28/60 with drills), rising to 39/60 when verified internals, sibling exercises, and answer checks were added.
- **PCEOT501 (Microcontrollers):** 6/60 from predecessor inputs and 3/60 from the syllabus-tagged variant, where available exercises missed the assembly and ARM tasks.

These are development replays on saved inputs rather than fresh blind predictions. Full details are in `references/lessons.md`.

**Practice-only sources.** In the predictor folder, create `practice-sources/questions.json` (or run `ktu.py practice-init` to draft an unverified skeleton from PDFs in `practice-sources/`, skipping duplicate model papers):

```json
{
  "sources": [
    {
      "id": "college-series-1",
      "label": "College Series 1, Aug 2026",
      "course": "PCEOT503",
      "kind": "internal",
      "verified": true,
      "questions": [
        {
          "q": "A4",
          "marks": 3,
          "text": "Differentiate nominal-T and nominal-π transmission line models with diagrams.",
          "topics": ["ABCD"],
          "method": "draw and compare nominal-T and nominal-π equivalents"
        }
      ]
    }
  ]
}
```

Use `kind: "sibling"` and the source course code for a syllabus-aligned exercise from another course. Use the target course's topic keys. Preserve printed IDs and marks, supply any figure data needed, and set `verified` only after checking the source and matching each prompt to the syllabus. Leave out ambiguous or out-of-syllabus items. The generator can use independent prompts in a new slot of the same mark value. Subparts that rely on another answer must be marked `standalone: false`. Add an optional `answer_check` with a reviewed solution or method checklist. Selected checks appear after the mocks and can be credited separately as review evidence. You can also mark clean single questions inside a `"review:"` paper in `papers.json` with `"checked": true` (and optional `method` or `answer_check`) so they enter drills without finishing every OCR gap in that paper. `predict` lists the sources and shows a primary and backup Part B option per module where possible. These sources never enter rankings or university statistics.

**Choosing the default (v1.4.0).** `scripts/evaluate.py` replays frozen forecasts with each method on the real papers, never touching the study folders:
- **Score:** the share of marks a student can answer at 30/40/50/60% of the syllabus, minus the mean of 500 seeded random orders. The gain is the mean difference in points.
- **Unit:** the course (CN, PCEOT501, GAMAT301, GYMAT301). A course's gain is the mean over its forecast versions.
- **Parameter:** `k` for `blend` and `rankavg` is chosen leave-one-course-out, so its gain on each course is out-of-sample.
- **Stability:** 20 seeded perturbations per forecast and the spread of the gain. The decision uses notes weights scaled by 0.5 to 1.5 plus random shared "Name:" prefixes. Two more are report-only: one past paper dropped, and 15% of question tags moved to another topic of the module.
- **Rule:** drop methods at or below random on any course, then pick the highest worst case. Within 2 points, pick the most stable, then the simplest.

Gain over random, by course, in points. The per-course columns are in-sample at the shipped k (blend and rankavg use k = 2 and 3, set on all four courses). Only the "Worst course (LOCO)" column is out-of-sample for them, with k chosen on the other three courses. marks and v1.3 have no parameter.

| Method | CN | GAMAT301 | GYMAT301 | PCEOT501 | Worst course (LOCO) |
|---|---|---|---|---|---|
| **marks (default)** | +25.7 | +24.4 | +41.2 | +18.8 | **+18.8** |
| v13 (v1.3) | +29.0 | +32.9 | +19.2 | +18.6 | +18.6 |
| blend | +30.2 | +32.9 | +28.3 | +18.2 | +14.4 |
| rankavg | +29.0 | +32.9 | +28.4 | +17.7 | +14.4 |

Stability, sd of the gain in points over 20 seeded perturbations (lower is steadier):

| Method | Notes weights and names (decides) | Drop one past paper | Tag noise (15% of tags) |
|---|---|---|---|
| marks (default) | 0.42 | 1.36 | 3.49 |
| v13 (v1.3) | 7.57 | 1.30 | 2.35 |
| blend | 3.96 | 1.40 | 3.51 |
| rankavg | 3.85 | 1.10 | 3.10 |

`marks` and v1.3 tie on the worst course (`marks` is 0.2 ahead, inside the 2-point band), so stability decides. Perturbing notes weights and topic names moves the v1.3 gain by about 7.6 points and the `marks` gain by 0.4. That 0.4 is near zero by construction, because `marks` ignores names and uses notes only to break ties. On the other two perturbations `marks` is no steadier than v1.3, and on tag noise it's the least stable, together with blend.

So the case for `marks` is narrow. Its worst case equals v1.3's (+18.8 against +18.6), it can't be thrown off by the name and page-range changes that broke DAA, and it beat random on every entry. Four courses isn't much data, so the numbers are rough.

The DAA paper (Nov 2026) was seen while debugging and kept out of the choice. On its two forecast versions `marks` gained +29.6 and +10.1 points over random, and v1.3 gained +26.7 and -21.1. The full tables are in `docs/superpowers/specs/2026-11-29-robust-ranking-results.md`.

**Caveats:**
- **Topic-ranking bake-off (v1.4.0):** n = 4 courses, and the method was chosen on them (DAA was checked separately, and v1.7.0 practice replays now span 7 Nov 2026 courses).
- **Notes prior:** the frozen forecasts hold their notes prior as weight hints rather than page counts, so the page prior, log1p(pages/median) capped at 2.5, was not exercised by real page counts.
- **Topic size:** in every blind snapshot the effort ("share of the syllabus") is effectively the topic count, because there are no page ranges, and `marks` ignores topic size. The bake-off therefore cannot show whether `marks` over-picks big topics once page sizes vary.
- **Strict scores** were measured for v1.3 (CN 65% / 83%, GYMAT301 67% / 88%) but not re-measured for 1.4.0.
- **PCEOT501:** no notes, so the topics are syllabus items, with 7 RAT206 papers as history. The syllabus parser was written after this paper was seen, so it isn't a blind result.
- **GYMAT301 and GAMAT301:** blind. Every forecast was frozen before the paper was opened. The "automatic" versions drop papers whose text garbled. The "fixed" versions have their own papers transcribed from page images.
- **The full record** is in `references/lessons.md`.

## Command line

```bash
S=~/.claude/skills/ktu-exam-predictor/scripts

python3 $S/ktu.py prepare "DAA" --label "Nov 2026"      # all stages, about a minute
python3 $S/ktu.py status  "DAA"                         # materials used, weak spots, warnings
python3 $S/ktu.py predict "DAA" --type supplementary    # re-run after edits
python3 $S/ktu.py topics|autotag|split "DAA"            # single stages (--redo / --all)
python3 $S/ktu.py pages "DAA"                         # rank notes per module, add page refs to topics without them
python3 $S/ktu.py practice-init "DAA"                 # draft unverified practice-sources/questions.json skeleton

python3 $S/ktu.py prepare PCEOT501 --name "Microcontrollers and Embedded Systems"   # code not in the catalogue
python3 $S/ktu.py prepare PCEOT501 --notes-from PBECT404                             # borrow a similar course's notes
python3 $S/ktu.py prepare PBCST504 --skip-old CST307                                 # drop a misfit predecessor

python3 $S/extract_questions.py <subject dir> --check                # validate papers.json against the KTU pattern
python3 $S/score.py <frozen snapshot dir> <paper.json>               # score topic coverage (--tags strict)
python3 $S/score.py <frozen snapshot dir> <paper.json> --practice --review  # score practice sets and drills
```

`fetch.py` has its own subcommands: `resolve`, `setup`, `search`, `list-notes`, `notes`, `pyqs`, `outline`.

Environment variables:
- `KTU_STUDY_DIR`: where subject folders go. The default is `~/Documents/Study Materials` if it exists, else `~/KTU Exams`.
- `KTU_CACHE_DIR`: index cache, default `~/.cache/ktu-exam-predictor`.
- `KTU_NO_NETWORK=1`: blocks all downloads.

The code needs Python 3.8+ and the standard library only. Optional: `pdftotext`/`pdftoppm` (poppler), or `pypdf`.

## Data files

```text
<study dir>/<SUBJECT>/
├── notes/, papers/      the student's own files (picked up by prepare)
└── predictor/
    ├── subject.json     code, predecessors, skip_old, exam pattern, rank_method, course_boost
    ├── topics.json      key -> {name, module, source, notes pages, weight_hint, model, syllabus_items, family, covers}
    ├── notes/NOTES_RANKING.json   notes files per module, best first, with scores (ktu.py pages / prepare)
    ├── papers.json      papers[] -> {id, label, type, course, scheme, model, questions[]}
    │                    question: {q: "A1" | "B11a", marks, topics: [keys], text, checked, method, answer_check}
    ├── materials.json   every file prepare tried: downloaded or not, tries, text or scan, why it failed
    ├── results.json     everything in FORECAST.md, machine-readable
    ├── FORECAST.md      the forecast, starting with a "Materials used" line and the materials report
    ├── syllabus/        PDF, text, MODULES.md
    ├── model/           model question paper (img/ for scans)
    ├── practice-sources/ college internals and models (img/, verified questions.json)
    ├── notes/           notes PDFs, text, OUTLINE.txt
    └── pyq/             past papers, text, EXTRACTION.md
```

Question ids follow the paper. 2024 scheme: `A1`–`A8`, then `B9`–`B16` (two per module). 2019 scheme: `A1`–`A10`, then `B11`–`B20`. Sub-parts are `a`, `b`, `c`.

## Security design

Downloaded text is untrusted, and an LLM agent reads what the skill writes from it. All of it goes through `scripts/safety.py`:
- **`check_url`:** https only. The hosts must be on a strict allowlist defined in `scripts/safety.py`. User-info URLs and look-alike hosts are rejected. Every redirect is checked too, and downloads are capped at 60 MB. `fetch.get` is the only network call site.
- **`clean_text`:** removes zero-width, bidi-override, Unicode tag and control characters. It uses NFC normalisation, so `n²` survives. NFKC is used only for detection.
- **`looks_like_injection` and `scrub`:** pattern detection for text that addresses an AI agent: overrides of earlier directions, role-play, chat tokens, pipe-to-shell, secret paths. Matching text is withheld before it reaches `papers.json`, `topics.json`, `practice-sources/` or `OUTLINE.txt`. On 1,183 real questions and 31,336 lines of notes it flagged nothing.
- **`md_safe`:** every outside string written to `FORECAST.md` has its images and links flattened, HTML escaped, schemes broken and pipes neutralised.
- **`safe_join`:** outside file names can't escape their folder. Symlinks among the student's files are skipped.

## Tests, CI and contributing

- **254 offline tests in `tests/`.** They cover the safety unit tests, downloads, retries and the materials report, the ranking methods and the evaluation harness, branch source lookup, practice set assembly and scoring, end-to-end injection through every input route, core regressions, and a policy suite for pull requests. The policy suite enforces standard library only, one network call site, `subprocess` only for known tools, no `eval` or `shell=`, URL literals on the allowlist, and no hidden characters, HTML comments, shell commands or unknown links in the docs the agent reads.
- **CI** runs on Python 3.8, 3.12 and 3.14 with a read-only token.
- **`main` is protected by a ruleset:** required checks, linear history, no force pushes, no bypass.
- **Releases** follow semantic versioning (major when something old breaks, minor for new features, patch for fixes only). Each one is listed in [CHANGELOG.md](CHANGELOG.md), and `metadata.version` in `SKILL.md` matches the newest entry.

```bash
python3 -m unittest discover -s tests -v    # a few seconds, offline
```

See [CONTRIBUTING.md](CONTRIBUTING.md). The most valuable contribution is a real exam result: freeze the forecast before the exam, then score it with `score.py` afterwards.

> [!NOTE]
> This project is not connected to KTU or ktunotes.live. It downloads publicly shared files for personal study. Please respect the sources and their terms of use.
