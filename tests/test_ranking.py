"""Ranking methods (blend, rank average, past-paper marks), the notes prior and method configuration.
See docs/superpowers/specs/2026-11-29-robust-ranking-design.md."""
import json, math, os, random, shutil, subprocess, sys, unittest

import _util as U  # noqa: F401  (sets sys.path for scripts/)
import predict


def make_subject(name, rank_method=None, extra=None, n_papers=8, model_last=False, seed=3):
    """A small hand-built subject folder (no extraction): 3 modules, 14 topics, `n_papers` papers of the course.
    Returns its predictor folder. rank_method None leaves the key out (like every pre-1.4 subject.json)."""
    D = os.path.join(U.TMP, name, "predictor")
    if os.path.exists(os.path.dirname(D)):
        shutil.rmtree(os.path.dirname(D))
    os.makedirs(D)
    rng = random.Random(seed)
    names = {"R1": "Rec: tree", "R2": "Rec: master", "R3": "Rec: substitution", "A1": "Asymptotics", "S1": "Sorting",
             "G1": "Greedy", "G2": "Knapsack", "D1": "Dynamic programming", "D2": "Shortest paths", "B1": "Backtracking",
             "B2": "Bin packing", "C1": "Complexity classes", "C2": "Approximation", "C3": "Randomised"}
    mod = {"R1": 1, "R2": 1, "R3": 1, "A1": 1, "S1": 1, "G1": 2, "G2": 2, "D1": 2, "D2": 2, "B1": 3, "B2": 3, "C1": 3, "C2": 3, "C3": 3}
    topics, page = {}, {1: 1, 2: 1, 3: 1}
    for k, nm in names.items():
        n = rng.randint(1, 12)
        topics[k] = {"name": nm, "module": mod[k], "notes": [f"M{mod[k]}:{page[mod[k]]}-{page[mod[k]] + n - 1}"], "syllabus": "in"}
        page[mod[k]] += n
    topics["B2"]["notes"] = [f"M3:{page[3]}-{page[3]}"]      # asked every time, one notes page (the DAA bin-packing case)
    page[3] += 1
    topics["C3"].pop("notes")                                # a topic with no notes at all
    keys = sorted(topics)
    weights = {k: (6 if k in ("B2", "R2", "G1") else 1 + rng.randint(0, 3)) for k in keys}
    papers = []
    for i in range(n_papers):
        model = model_last and i == n_papers - 1
        qs = []
        for qi in range(1, 13):
            tags = list(dict.fromkeys(rng.choices(keys, [weights[k] for k in keys], k=rng.choice([1, 1, 2]))))
            part = "A" if qi <= 6 else "B"
            qs.append({"q": f"{part}{qi}", "marks": 3 if part == "A" else 9, "topics": tags,
                       "text": f"Explain {' and '.join(names[t] for t in tags)} point {qi} of paper {i} {rng.random():.4f}"})
        papers.append({"id": f"P{i}", "label": f"Nov {2015 + i}", "type": "regular", "course": "PCXXT501",
                       "questions": qs, **({"model": True} if model else {})})
    json.dump({"code": "PCXXT501", "name": "Test Course", "old_codes": [], "modules": 3,
               "pattern": {"part_a": 6, "part_a_marks": 3, "part_b_marks": 9, "subq": 18},
               "alpha_history": 0.25, "course_boost": 3.0, "new_topic_questions": {},
               **({"rank_method": rank_method} if rank_method else {}), **(extra or {})},
              open(os.path.join(D, "subject.json"), "w"))
    json.dump({"topics": topics}, open(os.path.join(D, "topics.json"), "w"))
    json.dump({"papers": papers}, open(os.path.join(D, "papers.json"), "w"))
    return D


def run_predict(D):
    r = subprocess.run([sys.executable, os.path.join(U.SCRIPTS, "predict.py"), D, "--label", "Nov 2026"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.load(open(os.path.join(D, "results.json"), encoding="utf-8"))


class TestNotesPrior(unittest.TestCase):
    MIXED = {"big": {"notes": ["M1:1-40"], "module": 1}, "small": {"notes": ["M1:41-44"], "module": 1},
             "mid": {"notes": ["M1:50-59"], "module": 1}, "none": {"module": 1}}

    def test_log_prior_follows_log1p_of_pages_over_median(self):
        T = self.MIXED                                   # pages 40, 4, 10; median 10
        s = predict.notes_prior(T, 0.5, "sqrt"); l = predict.notes_prior(T, 0.5, "log")
        self.assertAlmostEqual(l["big"] / l["small"], math.log1p(4.0) / math.log1p(0.4))
        self.assertNotAlmostEqual(l["big"] / l["small"], s["big"] / s["small"])
        self.assertEqual(l["none"], predict.ADJUST["not_in_notes_prior"])

    def test_log_prior_is_capped(self):
        T = {"huge": {"notes": ["M1:1-500"], "module": 1}, "a": {"notes": ["M1:501-505"], "module": 1},
             "b": {"notes": ["M1:506-510"], "module": 1}}
        l = predict.notes_prior(T, 0.3, "log")
        self.assertAlmostEqual(l["huge"] / l["a"], 2.5 / math.log1p(1.0))

    def test_sqrt_is_unchanged(self):
        T = self.MIXED
        self.assertEqual(predict.notes_prior(T, 2.0), predict.notes_prior(T, 2.0, "sqrt"))

    def test_no_pages_anywhere(self):
        T = {"a": {"module": 1}, "b": {"module": 2}}
        for mode in ("sqrt", "log"):
            self.assertEqual(predict.notes_prior(T, 2.0, mode), {"a": 0.5, "b": 0.5})


def fixture(n=20):
    rng = random.Random(7)
    topics = {f"T{i:02d}": {"module": 1 + i % 3, "notes": [f"M{1 + i % 3}:{10 * i + 1}-{10 * i + 1 + rng.randint(0, 9)}"]}
              for i in range(n)}
    p_hist = {t: rng.random() for t in topics}
    marks = {t: float(rng.choice([0, 0, 3, 6, 9])) for t in topics}
    prior = predict.notes_prior(topics, 3.0, "log")
    return topics, p_hist, prior, marks


def run(method, p_hist, topics, prior, marks, n_papers=6, k=3.0, alpha=0.25):
    return predict.rank_scores(method, p_hist=p_hist, topics=topics, prior=prior, n_papers=n_papers, k=k,
                               marks=marks, alpha=alpha)


def order_of(adj):
    return sorted(adj, key=lambda t: (-adj[t]["p"], t))


class TestMethods(unittest.TestCase):
    def test_history_weight(self):
        self.assertEqual(predict.history_weight(0, 3), 0.0)
        self.assertAlmostEqual(predict.history_weight(3, 3), 0.5)
        self.assertAlmostEqual(predict.history_weight(9, 3), 0.75)

    def test_topic_marks_model_double_and_split(self):
        papers = [{"id": "p0"}, {"id": "m", "model": True}]
        qs = [{"paper": 0, "marks": 6, "topics": ["A", "B"]}, {"paper": 1, "marks": 3, "topics": ["A"]}]
        T = {"A": {}, "B": {}, "C": {}}
        self.assertEqual(predict.topic_marks(papers, qs, T, 2), {"A": 9.0, "B": 3.0, "C": 0.0})
        self.assertEqual(predict.topic_marks(papers, qs, T, 1), {"A": 3.0, "B": 3.0, "C": 0.0})

    def test_percentile_ranks_ties(self):
        self.assertEqual(predict.percentile_ranks({"a": 2, "b": 1, "c": 1}), {"a": 1.0, "b": 0.25, "c": 0.25})
        self.assertEqual(predict.percentile_ranks({"only": 5}), {"only": 1.0})

    def test_marks_never_asked_below_asked(self):
        T = {"A": {"module": 1}, "C": {"module": 1}}
        adj = run("marks", None, T, {"A": 0.1, "C": 0.9}, {"A": 9.0, "C": 0.0})
        self.assertGreater(adj["A"]["p"], adj["C"]["p"])

    def test_no_history_falls_back_to_notes(self):
        topics, _, prior, _ = fixture()
        want = order_of({t: {"p": prior[t]} for t in topics})
        for m in ("blend", "rankavg"):
            self.assertEqual(order_of(run(m, None, topics, prior, {t: 0.0 for t in topics}, n_papers=2)), want, m)
        self.assertEqual(order_of(run("marks", None, topics, prior, {t: 0.0 for t in topics}, n_papers=2)), want)

    def test_one_paper_marks_still_full_order(self):
        topics, _, prior, _ = fixture()
        marks = {t: 0.0 for t in topics}; marks["T05"] = 8.0
        adj = run("marks", None, topics, prior, marks, n_papers=1)
        self.assertEqual(len(adj), len(topics)); self.assertEqual(order_of(adj)[0], "T05")

    def test_v13_matches_topic_forecast(self):
        topics, p_hist, prior, marks = fixture()
        self.assertEqual(run("v13", p_hist, topics, prior, marks, alpha=0.25),
                         predict.topic_forecast(p_hist, topics, prior, 0.25))

    def test_blend_weight_grows_with_papers(self):
        topics, p_hist, prior, marks = fixture()
        few = run("blend", p_hist, topics, prior, marks, n_papers=3, k=3)
        many = run("blend", p_hist, topics, prior, marks, n_papers=30, k=3)
        t = max(topics, key=lambda x: abs(p_hist[x] - prior[x]))
        self.assertLess(abs(many[t]["p"] - p_hist[t]), abs(few[t]["p"] - p_hist[t]))

    def test_all_p_in_unit_interval_and_deterministic(self):
        topics, p_hist, prior, marks = fixture()
        for m in predict.METHODS:
            adj = run(m, p_hist, topics, prior, marks)
            self.assertEqual(set(adj), set(topics))
            for v in adj.values():
                self.assertTrue(0.0 <= v["p"] <= 1.0, (m, v))
                self.assertIn("p_history", v); self.assertIn("p_notes", v)
            self.assertEqual(adj, run(m, p_hist, topics, prior, marks))

    def test_no_notes_topics_do_not_crash(self):
        T = {"a": {"module": 1}, "b": {"module": 1}}
        prior = predict.notes_prior(T, 1.0, "log")
        for m in predict.METHODS:
            adj = run(m, {"a": 0.3, "b": 0.3}, T, prior, {"a": 0.0, "b": 0.0})
            self.assertEqual(len(adj), 2)


class TestResolveMethod(unittest.TestCase):
    def test_alpha_ignored_without_v13(self):
        m, o = predict.resolve_method({"alpha_history": 0.25})
        self.assertEqual(m, predict.DEFAULT_METHOD)
        self.assertEqual(m, "marks")          # the bake-off's choice: an old subject.json must not keep the v1.3 blend
        self.assertFalse(o["prefix_families"])

    def test_v13_reads_alpha(self):
        m, o = predict.resolve_method({"rank_method": "v13", "alpha_history": 0.4})
        self.assertEqual((m, o["alpha"], o["prior"], o["prefix_families"]), ("v13", 0.4, "sqrt", True))

    def test_new_method_options(self):
        m, o = predict.resolve_method({"rank_method": "marks", "alpha_history": 0.4, "rank_k": 5})
        self.assertEqual((o["prefix_families"], o["prior"], o["k"]), (False, "log", 5))
        self.assertEqual(predict.resolve_method({"rank_method": "blend"})[1]["k"], predict.DEFAULT_K)

    def test_unknown_method_exits(self):
        with self.assertRaises(SystemExit) as c:
            predict.resolve_method({"rank_method": "magic"})
        for m in predict.METHODS:
            self.assertIn(m, str(c.exception))

    def test_fetch_no_longer_writes_alpha(self):
        src = open(os.path.join(os.path.dirname(U.__file__), "..", "scripts", "fetch.py"), encoding="utf-8").read()
        self.assertNotIn('setdefault("alpha_history"', src)


def history_matrices(cfg, papers, topics, qs):
    keys = sorted(topics)
    X = [[0.0] * len(keys) for _ in papers]; C = [[0.0] * len(keys) for _ in papers]
    for q in qs:
        for t in q["topics"]:
            X[q["paper"]][keys.index(t)] = 1.0; C[q["paper"]][keys.index(t)] += 1
    return keys, X, C


class TestForecastLabels(unittest.TestCase):
    """What FORECAST.md and results.json call the number in the study-order table."""
    def forecast(self, name, method, **kw):
        D = make_subject(name, method, **kw)
        R = run_predict(D)
        return R, open(os.path.join(D, "FORECAST.md"), encoding="utf-8").read()

    def header(self, md):
        return next(l for l in md.splitlines() if l.startswith("| # | Topic"))

    def test_header_per_method(self):
        for m, kind in (("v13", "probability"), ("blend", "probability"), ("rankavg", "score"), ("marks", "score")):
            R, md = self.forecast(f"lab_{m}", m)
            self.assertEqual(R["score_kind"], kind, m)
            h = self.header(md)
            self.assertIn("P(asked)" if kind == "probability" else "Score (0-1)", h, m)
            self.assertNotIn("Score (0-1)" if kind == "probability" else "P(asked)", h, m)
            self.assertEqual("| Marks |" in h, m == "marks", m)
            self.assertEqual("| history |" in h, m != "marks", m)

    def test_marks_column_holds_past_paper_marks(self):
        R, md = self.forecast("lab_marks_col", "marks")
        cfg, papers, topics, qs = predict.load(os.path.join(U.TMP, "lab_marks_col", "predictor"))
        want = predict.topic_marks(papers, qs, topics, len(papers))
        for t in R["topics"]:
            self.assertAlmostEqual(t["marks"], want[t["key"]], places=1)

    def test_flat_warning_for_score_methods(self):
        D = make_subject("flat_marks", "marks", n_papers=4)
        topics = {f"{m}{i}": {"name": f"T {m}{i}", "module": m, "notes": [f"M{m}:{i * 2 + 1}-{i * 2 + 2}"], "syllabus": "in"}
                  for m in (1, 2) for i in range(8)}
        papers = []
        for n in range(4):
            qs = [{"q": f"A{i + 1}", "marks": 3, "topics": [f"1{i}"], "text": f"flat {i} {n}"} for i in range(8)]
            c = 9
            for i in range(8):                            # module 2: one standout topic, the rest equal (still informative)
                for r in range(10 if i == 0 else 1):
                    qs.append({"q": f"B{c}", "marks": 9, "topics": [f"2{i}"], "text": f"sep {i} {r} {n}"}); c += 1
            papers.append({"id": f"P{n}", "label": f"Nov {2016 + n}", "type": "regular", "course": "PCXXT501", "questions": qs})
        json.dump({"topics": topics}, open(os.path.join(D, "topics.json"), "w"))
        json.dump({"papers": papers}, open(os.path.join(D, "papers.json"), "w"))
        R = run_predict(D)
        flat = [w for w in R["warnings"] if "nearly equal" in w]
        self.assertTrue(any("Module 1" in w for w in flat), R["warnings"])
        self.assertFalse(any("Module 2" in w for w in flat), R["warnings"])

    def test_zero_papers_marks_says_notes_size(self):
        R, md = self.forecast("lab_zero", "marks", n_papers=0)
        self.assertEqual(R["papers"], [])
        self.assertIn("notes size", md)
        self.assertNotIn("by the marks they carried", md)
        R2, md2 = self.forecast("lab_one", "marks", n_papers=1)
        self.assertIn("by the marks they carried", md2)


class TestOneRankingPath(unittest.TestCase):
    def test_v13_reproduces_v130(self):
        gold = json.load(open(os.path.join(os.path.dirname(__file__), "golden_v13.json"), encoding="utf-8"))
        R = run_predict(make_subject("g13", "v13"))
        self.assertEqual([t["key"] for t in R["topics"]], gold["order"])
        for t in R["topics"]:
            self.assertAlmostEqual(t["p"], gold["p"][t["key"]], places=8)
        self.assertEqual([h["paper"] for h in R["holdout"]], [h["paper"] for h in gold["holdout"]])
        for h, g in zip(R["holdout"], gold["holdout"]):
            self.assertEqual(h["curves"]["v13"], g["curve"])

    def test_results_record_method(self):
        for m in ("marks", "blend"):
            R = run_predict(make_subject("rec_" + m, m, extra={"rank_k": 4}))
            self.assertEqual(R["rank_method"], m)
            self.assertEqual(R["rank_k"], 4.0 if m == "blend" else None)
            self.assertIn(m, R["holdout"][0]["curves"])
            for c in ("history only", "notes only", "random"):
                self.assertIn(c, R["holdout"][0]["curves"])

    def test_alpha_history_without_rank_method_uses_default(self):
        R = run_predict(make_subject("alpha_only", None, extra={"alpha_history": 0.9}))
        self.assertEqual(R["rank_method"], predict.DEFAULT_METHOD)

    def test_forecast_md_names_method(self):
        words = {"v13": "history x", "blend": "w = P/(P + k)", "rankavg": "average of their history rank",
                 "marks": "marks they carried in past papers"}
        for m, w in words.items():
            D = make_subject("md_" + m, m); run_predict(D)
            self.assertIn(w, open(os.path.join(D, "FORECAST.md"), encoding="utf-8").read(), m)

    def test_backtest_scores_configured_method(self):
        rows = {}
        for m in ("marks", "v13"):
            D = make_subject("bt_" + m, m)
            R = run_predict(D)
            cfg, papers, topics, qs = predict.load(D)
            keys, X, C = history_matrices(cfg, papers, topics, qs)
            types = [p["type"] for p in papers]
            _, opts = predict.resolve_method(cfg)
            eff = predict.effort_map(topics)
            want = []
            for k in range(3, len(papers)):
                order, _ = predict.rank_topics(m, opts, cfg, papers, topics, qs, X, C, types, keys, k, [1, 2, 3], types[k])
                pq = [q for q in qs if q["paper"] == k]
                want.append(predict.attainable(pq, predict.covers(predict.take_share(order, eff, 0.4))))
            self.assertAlmostEqual(R["backtest"]["40%"]["mean"], sum(want) / len(want), places=9)
            rows[m] = R["backtest"]["40%"]["mean"]
        self.assertNotEqual(rows["marks"], rows["v13"])

    def test_holdout_model_paper_does_not_boost_itself(self):
        D = make_subject("model_ho", "blend", model_last=True)
        cfg, papers, topics, qs = predict.load(D)
        last = len(papers) - 1
        tagged = {t for q in qs if q["paper"] == last for t in q["topics"]}
        self.assertTrue(all(topics[t].get("model") for t in tagged))          # load(): the final forecast boosts them
        before = predict.model_flags(topics, papers, qs, last)
        for t in tagged:
            self.assertFalse(before[t].get("model"), t)
        self.assertTrue(all(predict.model_flags(topics, papers, qs, last + 1)[t].get("model") for t in tagged))
        self.assertEqual(sum(1 for t in topics.values() if t.get("model")), len(tagged))   # input not mutated

    def test_hand_set_model_flag_survives(self):
        D = make_subject("model_hand", "blend")
        tj = os.path.join(D, "topics.json"); T = json.load(open(tj))
        T["topics"]["A1"]["model"] = True; json.dump(T, open(tj, "w"))
        cfg, papers, topics, qs = predict.load(D)
        self.assertTrue(predict.model_flags(topics, papers, qs, 3)["A1"]["model"])

    def test_ktu_style_model_flag_does_not_leak_into_holdout(self):
        """ktu.py writes "model": true into topics.json from the model paper's own topics, so it is not hand-set:
        while a model paper is held out (or future) those flags must be ignored."""
        D = make_subject("model_leak", "blend", model_last=True)
        cfg0, papers0, topics0, qs0 = predict.load(D)
        last = len(papers0) - 1
        tagged = sorted({t for q in qs0 if q["paper"] == last for t in q["topics"]})
        tj = os.path.join(D, "topics.json"); T = json.load(open(tj))
        for t in tagged:
            T["topics"][t]["model"] = True                 # as ktu.py writes it
        json.dump(T, open(tj, "w"))
        cfg, papers, topics, qs = predict.load(D)
        held = predict.model_flags(topics, papers, qs, last)
        for t in tagged:
            self.assertFalse(held[t].get("model"), t)
        prior = lambda tp: predict.notes_prior(tp, predict.expected_topics(cfg, papers, qs, last), "log")
        none = {t: dict(m, model=False) for t, m in topics.items()}
        self.assertEqual(prior(held), prior(none))          # p equals the unboosted value
        after = predict.model_flags(topics, papers, qs, last + 1)   # model paper < upto: flags apply
        for t in tagged:
            self.assertTrue(after[t]["model"], t)

    def test_few_papers_every_method_gives_full_order(self):
        for n in (1, 2):
            for m in predict.METHODS:
                R = run_predict(make_subject(f"few{n}{m}", m, n_papers=n))
                self.assertEqual(len(R["topics"]), 14, (n, m))
                self.assertEqual(R["holdout"], [])


if __name__ == "__main__":
    unittest.main()
