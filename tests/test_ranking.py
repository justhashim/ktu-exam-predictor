"""Ranking methods (blend, rank average, past-paper marks), the notes prior and method configuration.
See docs/superpowers/specs/2026-11-29-robust-ranking-design.md."""
import math, unittest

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


if __name__ == "__main__":
    unittest.main()
