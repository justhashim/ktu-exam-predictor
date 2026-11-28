"""Ranking methods (blend, rank average, past-paper marks), the notes prior and method configuration.
See docs/superpowers/specs/2026-11-29-robust-ranking-design.md."""
import math, os, random, unittest

import _util as U  # noqa: F401  (sets sys.path for scripts/)
import predict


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


if __name__ == "__main__":
    unittest.main()
