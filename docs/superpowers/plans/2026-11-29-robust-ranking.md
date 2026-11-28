# Robust Topic Ranking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed 0.25 notes-heavy blend and name-prefix families with three selectable ranking methods, measure them on frozen real-paper tests, ship the one with the best worst case as the default (v1.4.0), and make backtest/holdout measure the published ranking.

**Architecture:** `predict.py` gets one ranking entry point, `rank_topics(method, …)`, used by the final forecast, the rolling backtest and the holdouts. `v13` reproduces today's behaviour exactly. A new `scripts/evaluate.py` re-ranks frozen snapshots in memory with each method, scores them on the real papers, runs leave-one-course-out for the one parameter `k`, and perturbs inputs to measure stability. The bake-off result sets `DEFAULT_METHOD` and `DEFAULT_K`.

**Tech Stack:** Python 3.8+ standard library only; `python3 -m unittest discover -s tests -v`.

**Spec:** `docs/superpowers/specs/2026-11-29-robust-ranking-design.md`

## Global Constraints

- Standard library only; `tests/test_repo_policy.py` must stay green (add `evaluate` to its `LOCAL` set if anything imports it).
- Never commit study data: manifests, snapshots and real papers stay under `$KTU_STUDY_DIR`. The repo ships only `references/eval_manifest.example.json` with placeholder paths.
- Everything random is seeded (`random.Random(0)` for score baselines, `random.Random(seed)` per perturbation), so runs are reproducible.
- `rank_method` values: `"v13"`, `"blend"`, `"rankavg"`, `"marks"`. `alpha_history` is read only for `"v13"`.
- `k` grid: `(1, 2, 3, 5, 8)`. Shares scored: `0.3, 0.4, 0.5, 0.6`. Random orders per score: 500. Perturbations per entry: 20; page factor uniform in `[0.5, 1.5]`; random shared prefixes in groups of 2 to 4.
- Decision rule exactly as in the spec ("Decision rule"), with the course as the unit and a 2-point tie band.
- Nothing in the DAA entries influences the choice; they are printed under a "not blind" heading.

## Review Focus

1. **A course with 0, 1 or 2 usable papers** (GYMAT301 `blind_skipold` has one): every method must return a full order (notes order for A/B; marks from one paper for C) without exceptions. Test in Task 3.
2. **Topics with no `notes` field or zero pages, and ties in every score:** ordering must be deterministic (tie-break by key) and the prior must not divide by zero. Test in Task 2 and Task 3.
3. **An existing `subject.json` with `alpha_history` and no `rank_method`:** it must use `DEFAULT_METHOD`, not the old blend. Test in Task 4.
4. **A held-out model paper:** its own topics must not get the model boost in that holdout. Test in Task 5.
5. **A broken manifest entry** (missing file, tag keys not in the snapshot): the harness reports and skips it, never crashes; `NEW_*` tags count as uncoverable marks. Test in Task 6.

---

### Task 1: Families from explicit structure only (prefix rule kept for v13)

**Files:**
- Modify: `scripts/predict.py` (`topic_families`, around lines 552–586)
- Modify: `tests/test_families_covers.py` (`test_detection` and the class fixture `T`)

**Interfaces:**
- Produces: `topic_families(topics: dict, prefixes: bool = False) -> dict[str, str]` (`prefixes=True` is the exact v1.3 behaviour)

- [ ] **Step 1: Update tests**: in `test_detection`, the existing assertions run with `predict.topic_families(self.T, prefixes=True)` unchanged. Add `test_detection_explicit_only`:

```python
f = predict.topic_families(self.T)                       # default: no prefix families
self.assertNotEqual(f["RT"], f["MA"]); self.assertNotEqual(f["MA"], f["SU"])
self.assertEqual(f["S1"], f["S1a"]); self.assertEqual(f["X"], f["Y"])
self.assertNotEqual(f["X"], f["Z"])
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_families_covers -v`. Expected: FAIL (`prefixes` not accepted).
- [ ] **Step 3: Implement** the `prefixes` flag: when False, skip building `by_prefix`. Leave the rest unchanged. Every current caller passes `prefixes=True` for now (Task 5 switches callers by method).
- [ ] **Step 4: Run** the whole suite. Expected: 142 tests OK.
- [ ] **Step 5: Commit** `git commit -am "Families: prefix grouping behind a flag (kept for v13)"`

---

### Task 2: Compressed notes prior

**Files:**
- Modify: `scripts/predict.py` (`notes_prior`, around line 512)
- Test: `tests/test_ranking.py` (new)

**Interfaces:**
- Produces: `notes_prior(topics: dict, expected_topics: float, compress: str = "sqrt") -> dict[str, float]` (`"sqrt"` = v1.3; `"log"` = `min(2.5, math.log1p(pages / median))`)

- [ ] **Step 1: Write failing tests** in `tests/test_ranking.py` (import `_util` first, then `predict`):

```python
def test_log_prior_compresses(self):
    T = {"big": {"notes": ["M1:1-40"], "module": 1}, "small": {"notes": ["M1:41-44"], "module": 1},
         "none": {"module": 1}}
    s = predict.notes_prior(T, 2.0, "sqrt"); l = predict.notes_prior(T, 2.0, "log")
    self.assertLess(l["big"] / l["small"], s["big"] / s["small"])
    self.assertEqual(l["none"], predict.ADJUST["not_in_notes_prior"])

def test_sqrt_is_unchanged(self):  # notes_prior(T, e) == notes_prior(T, e, "sqrt") for a mixed fixture
def test_no_pages_anywhere(self):   # all topics without notes → every value 0.5 for both modes
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_ranking -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the suite. Expected: OK.
- [ ] **Step 5: Commit** `git add -A && git commit -m "Notes prior: optional log compression"`

---

### Task 3: The ranking methods

**Files:**
- Modify: `scripts/predict.py` (new functions after `topic_forecast`)
- Test: `tests/test_ranking.py`

**Interfaces:**
- Consumes: `history_probs`, `notes_prior`, `topic_forecast`, `ADJUST`
- Produces:
  - `METHODS = ("v13", "blend", "rankavg", "marks")`
  - `history_weight(n_papers: int, k: float) -> float` = `n / (n + k)`, 0 when `n == 0`
  - `topic_marks(papers: list, qs: list, topics: dict, upto: int) -> dict[str, float]` (each question's marks split equally over its tags; questions of papers with `p.get("model")` count ×2; only papers with index < `upto`)
  - `percentile_ranks(scores: dict[str, float]) -> dict[str, float]` (1.0 = best, 0.0 = worst; ties share the mean rank; one topic → 1.0)
  - `rank_scores(method: str, *, p_hist: dict | None, topics: dict, prior: dict, n_papers: int, k: float, marks: dict, alpha: float = 0.25) -> dict[str, dict]` returning, for every topic, `{"p": float, "p_history": float, "p_notes": float}` where `p` is in [0, 1]:
    - `v13`: `topic_forecast(p_hist, topics, prior, alpha)`
    - `blend`: `topic_forecast(p_hist, topics, prior, w)` with `w = history_weight(n_papers, k)` (0 if `p_hist is None`)
    - `rankavg`: `w·r_h + (1 − w)·r_n` from `percentile_ranks` of the adjusted history values (`topic_forecast(..., 1.0)` p) and of `prior`; normalised by its maximum
    - `marks`: if any marks > 0: `marks[t] / max(marks)` plus `1e-3 × prior[t]` as tie-break (topics with 0 marks therefore order by prior, below every asked topic); else `prior` normalised by its maximum
- [ ] **Step 1: Write failing tests**:

```python
def test_history_weight(self):
    self.assertEqual(predict.history_weight(0, 3), 0.0)
    self.assertAlmostEqual(predict.history_weight(3, 3), 0.5)
    self.assertAlmostEqual(predict.history_weight(9, 3), 0.75)

def test_topic_marks_model_double_and_split(self):
    papers = [{"id": "p0"}, {"id": "m", "model": True}]
    qs = [{"paper": 0, "marks": 6, "topics": ["A", "B"]}, {"paper": 1, "marks": 3, "topics": ["A"]}]
    self.assertEqual(predict.topic_marks(papers, qs, {"A": {}, "B": {}, "C": {}}, 2), {"A": 9.0, "B": 3.0, "C": 0.0})
    self.assertEqual(predict.topic_marks(papers, qs, {"A": {}, "B": {}, "C": {}}, 1), {"A": 3.0, "B": 3.0, "C": 0.0})

def test_percentile_ranks_ties(self):
    self.assertEqual(predict.percentile_ranks({"a": 2, "b": 1, "c": 1}), {"a": 1.0, "b": 0.25, "c": 0.25})

def test_marks_never_asked_below_asked(self):
    # marks A=9, C=0 with prior C >> A → rank_scores("marks")["A"]["p"] > ["C"]["p"]

def test_no_history_falls_back_to_notes(self):
    # p_hist None, n_papers 2 → blend and rankavg order == order of prior; marks with all-zero marks == order of prior

def test_v13_matches_topic_forecast(self):
    # rank_scores("v13", ..., alpha=0.25) == topic_forecast(p_hist, topics, prior, 0.25)

def test_all_p_in_unit_interval(self):  # every method, random fixture of 20 topics
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_ranking -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Sort ties by key wherever an order is produced, so results are deterministic.
- [ ] **Step 4: Run** the suite. Expected: OK.
- [ ] **Step 5: Commit** `git add -A && git commit -m "Ranking methods: blend, rank average, past-paper marks"`

---

### Task 4: Method configuration

**Files:**
- Modify: `scripts/predict.py` (constants near `ADJUST`; new `resolve_method`)
- Modify: `scripts/fetch.py` (remove `cfg.setdefault("alpha_history", 0.25)`, around line 1008)
- Test: `tests/test_ranking.py`

**Interfaces:**
- Produces:
  - `DEFAULT_METHOD = "v13"` and `DEFAULT_K = 3.0` (placeholders; Task 7 sets the bake-off winner)
  - `resolve_method(cfg: dict) -> tuple[str, dict]` → `(method, {"k": float, "alpha": float, "prior": "sqrt" | "log", "prefix_families": bool})`: `method = cfg.get("rank_method", DEFAULT_METHOD)` (unknown value → `SystemExit` naming the allowed values); `k = cfg.get("rank_k", DEFAULT_K)`; `alpha = cfg.get("alpha_history", 0.25)` only for `v13`; `prior = "sqrt"` and `prefix_families = True` for `v13`, else `"log"` and `False`

- [ ] **Step 1: Write failing tests**:

```python
def test_alpha_ignored_without_v13(self):
    m, o = predict.resolve_method({"alpha_history": 0.25})
    self.assertEqual(m, predict.DEFAULT_METHOD)
def test_v13_reads_alpha(self):
    m, o = predict.resolve_method({"rank_method": "v13", "alpha_history": 0.4})
    self.assertEqual((m, o["alpha"], o["prior"], o["prefix_families"]), ("v13", 0.4, "sqrt", True))
def test_new_method_options(self):
    self.assertEqual(predict.resolve_method({"rank_method": "marks"})[1]["prefix_families"], False)
def test_unknown_method_exits(self):
    with self.assertRaises(SystemExit): predict.resolve_method({"rank_method": "magic"})
def test_fetch_no_longer_writes_alpha(self):
    # read scripts/fetch.py source: no 'setdefault("alpha_history"'
```

(With `DEFAULT_METHOD = "v13"` for now, `test_alpha_ignored_without_v13` asserts only that the method equals `DEFAULT_METHOD`; after Task 7 it also implies the new default.)

- [ ] **Step 2: Run** tests. Expected: FAIL.
- [ ] **Step 3: Implement** both changes.
- [ ] **Step 4: Run** the suite. Expected: OK.
- [ ] **Step 5: Commit** `git commit -am "rank_method config; alpha_history only for v13"`

---

### Task 5: One ranking path for forecast, backtest and holdout

**Files:**
- Modify: `scripts/predict.py` (`load`, `holdout`, `main`, `write_markdown`, `report`)
- Create: `tests/golden_v13.json` (in Step 1, from the current code)
- Test: `tests/test_ranking.py`

**Interfaces:**
- Consumes: Tasks 1–4
- Produces:
  - `load()` additionally records `t["model_hand"] = bool(t.get("model"))` for every topic before applying model-paper flags
  - `model_flags(topics: dict, papers: list, qs: list, upto: int) -> dict` → a shallow copy of `topics` whose `model` flag = `model_hand` or tagged by a model paper with index < `upto`
  - `rank_topics(method: str, opts: dict, cfg: dict, papers: list, topics: dict, qs: list, X: list, C: list, types: list, keys: list, upto: int, modules: list, ttype: str) -> tuple[list[str], dict]` → `(order, adj)` for papers < `upto`: computes `p_hist = history_probs(X, C, types, upto, ttype, keys)`, `prior = notes_prior(model_flags(...), expected_topics(cfg, papers, qs, upto), opts["prior"])`, `marks = topic_marks(papers, qs, topics, upto)`, `adj = rank_scores(...)`, `order = order_balanced(adj, topics_upto, modules, topic_families(topics_upto, opts["prefix_families"]) if use_families(cfg) else None)`
  - `results.json`: new top-level `"rank_method"` and `"rank_k"`; `backtest` rows score `rank_topics(...)` orders; each `holdout` has curves `"<method>"` (the configured one), `"history only"`, `"notes only"`, `"random"`

- [ ] **Step 1: Capture the golden v13 output first, before any change in this task**: using the synthetic subject that `tests/test_core.py` already builds for its `predict` tests (or an equivalent built with `_util` helpers), run the current `predict` and save `{"order": [...], "backtest": {...}, "holdout": [...]}` to `tests/golden_v13.json`. Write `test_v13_reproduces_v130` that runs the new code with `"rank_method": "v13"` on the same subject and asserts `order` equals the golden list and the `blend a=0.25` holdout curve equals the golden `"v13"` curve. Holdout curve names change; the backtest does not stay equal (it now scores the blend, not history only), so it is not compared.

- [ ] **Step 2: Write the other failing tests**:

```python
def test_backtest_scores_configured_method(self):
    # synthetic subject where marks and v13 orders differ; run main twice (rank_method marks / v13):
    # results["backtest"] rows differ, and each row's curve equals scoring rank_topics(method, ..., upto=k) by hand
def test_holdout_model_paper_does_not_boost_itself(self):
    # subject whose last paper is a model paper tagging topic Z only, Z without model_hand:
    # in that paper's holdout, model_flags(..., upto=h)["Z"].get("model") is falsy, and Z's p equals the value without boost
def test_results_record_method(self):  # results["rank_method"] == configured method, results["rank_k"] present
def test_forecast_md_names_method(self):  # FORECAST.md states the method in plain words (e.g. "Ranking: past-paper marks")
```

- [ ] **Step 3: Run** tests. Expected: FAIL (except the golden test, which passes until code changes; keep it running throughout).
- [ ] **Step 4: Implement.** Replace the three ranking sites in `main` and `holdout` with `rank_topics`. `write_markdown`: replace the fixed "Topic probability = history x … + notes prior x …" sentence with one per method: `v13` keeps it; `blend` says "Topic probability = history x w + notes prior x (1 − w), w = P/(P + k) = …"; `rankavg` says "Topics ranked by the average of their history rank and notes rank, weighted w = …"; `marks` says "Topics ranked by the marks they carried in past papers (model paper counted twice); topics never asked follow, by notes size." Keep all other output unchanged.
- [ ] **Step 5: Run** the suite. Expected: OK, including `test_v13_reproduces_v130`.
- [ ] **Step 6: Commit** `git add -A && git commit -m "One ranking path for forecast, backtest and holdout"`

---

### Task 6: Evaluation harness

**Files:**
- Create: `scripts/evaluate.py`, `references/eval_manifest.example.json`, `tests/test_evaluate.py`
- Modify: `tests/test_repo_policy.py` (`LOCAL` gets `"evaluate"` only if needed)

**Interfaces:**
- Consumes: `predict.load`, `predict.rank_topics`, `predict.effort_map`, `predict.take_share`, `predict.random_share`, `predict.attainable`, `predict.covers`, `predict.resolve_method`
- Produces:
  - `load_manifest(path: str, study_dir: str) -> tuple[list[dict], list[str]]` → `(entries, problems)`; entry = `{"name", "course", "snapshot", "paper", "tags", "blind"}` with absolute paths; an entry with a missing file, or tags (other than `NEW_*`) not in the snapshot's topics, goes to `problems` with a reason
  - `rank_snapshot(snapshot: str, method: str, k: float, mutate: Callable[[dict], None] | None = None) -> tuple[list[str], dict]` → `(order, topics)`; loads a deep copy into memory via `predict.load`, applies `mutate(topics)` if given, ranks with `upto = len(papers)`; never writes files
  - `gain(order: list, topics: dict, paper_qs: list, shares=(0.3, 0.4, 0.5, 0.6), n_random=500) -> dict` → `{"curve": {share: x}, "random": {share: x}, "gain": mean points}`
  - `perturb(seed: int) -> Callable[[dict], None]` (scales each topic's page ranges by `rng.uniform(0.5, 1.5)`, keeping ranges ≥ 1 page; gives random groups of 2–4 topics within a module a shared random `"Xn: "` name prefix)
  - `run(entries, methods=("v13", "blend", "rankavg", "marks"), k_grid=(1, 2, 3, 5, 8), n_perturb=20) -> dict` with keys `per_entry`, `per_course`, `worst_case`, `loco`, `stability`, `not_blind`, `choice`
  - `choose(per_course: dict, loco: dict, stability: dict) -> dict` implementing the spec's decision rule; returns `{"method", "k", "reason"}`
  - CLI: `python3 scripts/evaluate.py MANIFEST [--methods ...] [--json OUT]`, manifest paths relative to `$KTU_STUDY_DIR`; prints the tables and the choice

- [ ] **Step 1: Write failing tests** (build two tiny synthetic snapshot folders under `_util.TMP`: course "AA" where past-paper marks predict the real paper and notes do not, course "BB" the reverse):

```python
def test_manifest_problems(self):
    entries, problems = evaluate.load_manifest(bad_manifest, study)
    self.assertEqual(len(entries), 1)
    self.assertTrue(any("missing" in p for p in problems)); self.assertTrue(any("not in topics" in p for p in problems))
def test_new_tags_uncoverable(self):
    # paper whose one question is tagged NEW_X: gain(...)["curve"][0.6] == 0
def test_rank_snapshot_writes_nothing(self):
    before = snapshot_mtimes(); evaluate.rank_snapshot(snap, "marks", 3); self.assertEqual(before, snapshot_mtimes())
def test_marks_wins_on_aa(self):
    g = {m: evaluate.gain(*rank_and_paper("AA", m)) ["gain"] for m in ("marks", "v13")}
    self.assertGreater(g["marks"], g["v13"])
def test_choose_drops_methods_below_random(self):
    c = evaluate.choose({"x": {"AA": 5, "BB": -1}, "y": {"AA": 2, "BB": 1}}, {}, {"x": 1, "y": 1})
    self.assertEqual(c["method"], "y")
def test_choose_tie_band_uses_stability(self):
    c = evaluate.choose({"x": {"AA": 5, "BB": 4}, "y": {"AA": 5.5, "BB": 5}}, {}, {"x": 0.5, "y": 3.0})
    self.assertEqual(c["method"], "x")
def test_loco_uses_other_courses(self):
    # with 3 synthetic courses, loco[method][course]["k"] is the k with the best worst case on the other two
def test_perturb_deterministic(self):
    # same seed → identical mutated topics; ranges stay >= 1 page; prefixes only within one module
def test_not_blind_excluded_from_choice(self):
    # an entry with blind False changes run(...)["not_blind"] but not run(...)["choice"]
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_evaluate -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Scoring follows `score.py`: questions get `part = q["q"][0]`, `topics = q.get(field) or q.get("topics", [])`; random baseline uses `random.Random(0)` and `n_random` draws. LOCO: for each method in (`blend`, `rankavg`) and each held-out course, choose the k with the best worst case over the other courses, record the held-out course's gain at that k. Worst case for `v13` and `marks` is over plain per-course gains. `references/eval_manifest.example.json`: two placeholder entries showing every field.
- [ ] **Step 4: Run** the whole suite, including `test_repo_policy`. Expected: OK.
- [ ] **Step 5: Commit** `git add -A && git commit -m "evaluate.py: replay frozen forecasts, LOCO and stability"`

---

### Task 7: Run the bake-off and set the default

**Files:**
- Create (outside the repo): `$KTU_STUDY_DIR/eval_manifest.json` with the eight blind entries and two DAA "not blind" entries listed in the spec ("Evaluation harness")
- Create: `docs/superpowers/specs/2026-11-29-robust-ranking-results.md` (numbers only: course codes, gains, choice; no question text)
- Modify: `scripts/predict.py` (`DEFAULT_METHOD`, `DEFAULT_K`)

- [ ] **Step 1: Write the manifest** with the spec's paths, `"tags": "topics"` for all, `"blind": false` for the two DAA entries.
- [ ] **Step 2: Run** `python3 scripts/evaluate.py "$KTU_STUDY_DIR/eval_manifest.json" --json /tmp/…/bakeoff.json` (scratch path). Expected: no manifest problems; a choice printed.
- [ ] **Step 3: Write the results doc**: per-course gain per method, worst cases, LOCO table, stability, the DAA "not blind" rows, and the decision with its reason. If the chosen method is below random on both DAA entries, say so in a line at the top.
- [ ] **Step 4: Set** `DEFAULT_METHOD` and `DEFAULT_K` to the choice (if rule 4 applies, keep `"v13"` and record that only Tasks 1 and 5 ship as behaviour changes). Update `test_alpha_ignored_without_v13` to assert the concrete default.
- [ ] **Step 5: Run** the suite. Expected: OK.
- [ ] **Step 6: Commit** `git add -A && git commit -m "Default ranking chosen by the bake-off"`

---

### Task 8: Docs and release 1.4.0

**Files:**
- Modify: `SKILL.md` (metadata version `"1.4.0"`; section 3 "What is accurate as-is" numbers and wording), `README.md` (accuracy table/text), `CHANGELOG.md`, `references/lessons.md`

- [ ] **Step 1: Update docs** from the results doc only: per course, the new default's gain at 40% and 60% of the syllabus against random, the worst case, and how it was measured (frozen forecasts, hand-tagged real papers, four courses). `lessons.md` gets a section "Robust ranking check (29 Nov 2026)": the DAA fix-pass regression (78% → 30% at 40%), the two causes, what was removed and why, the bake-off result, and that DAA was not used to choose.
- [ ] **Step 2: Run** the suite (repo policy checks the docs). Expected: OK.
- [ ] **Step 3: Commit** `git add -A && git commit -m "Release 1.4.0: robust ranking"` (do not push; the owner decides).

---

### Task 9: The owner's ML forecast before the exam (1 Dec)

**Files (outside the repo):** `$KTU_STUDY_DIR/S5/ML/predictor/`

- [ ] **Step 1:** Copy `subject.json`, then run `python3 scripts/ktu.py predict "$KTU_STUDY_DIR/S5/ML/predictor" --label "Dec 2026"` with `"rank_method": "v13"` set temporarily in `subject.json`; copy `topics.json results.json papers.json FORECAST.md subject.json` to `predictor/blind_v13/`.
- [ ] **Step 2:** Remove the temporary `rank_method`, run `predict` again (new default), copy the same files to `predictor/blind_v14/`. Expected: both snapshots exist and `results.json` `rank_method` differs between them.
- [ ] **Step 3:** Report to the owner: the new forecast's top topics per module, its warnings, and where the two rankings disagree most. Do not change ML papers or topics.
