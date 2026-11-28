"""Ranking methods (blend, rank average, past-paper marks), the notes prior and method configuration.
See docs/superpowers/specs/2026-11-29-robust-ranking-design.md."""
import unittest

import _util as U  # noqa: F401  (sets sys.path for scripts/)
import predict


class TestNotesPrior(unittest.TestCase):
    MIXED = {"big": {"notes": ["M1:1-40"], "module": 1}, "small": {"notes": ["M1:41-44"], "module": 1},
             "mid": {"notes": ["M1:50-59"], "module": 1}, "none": {"module": 1}}

    def test_log_prior_compresses(self):
        T = self.MIXED
        s = predict.notes_prior(T, 2.0, "sqrt"); l = predict.notes_prior(T, 2.0, "log")
        self.assertLess(l["big"] / l["small"], s["big"] / s["small"])
        self.assertEqual(l["none"], predict.ADJUST["not_in_notes_prior"])

    def test_sqrt_is_unchanged(self):
        T = self.MIXED
        self.assertEqual(predict.notes_prior(T, 2.0), predict.notes_prior(T, 2.0, "sqrt"))

    def test_no_pages_anywhere(self):
        T = {"a": {"module": 1}, "b": {"module": 2}}
        for mode in ("sqrt", "log"):
            self.assertEqual(predict.notes_prior(T, 2.0, mode), {"a": 0.5, "b": 0.5})


if __name__ == "__main__":
    unittest.main()
