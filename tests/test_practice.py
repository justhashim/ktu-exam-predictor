import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import _util
import practice
from score import practice_score


PATTERN = {"code": "MLNEW", "modules": 1, "pattern": {"part_a": 2, "part_a_marks": 3, "part_b_marks": 9}}
TOPICS = {key: {"module": 1} for key in ("id3", "pca", "regression", "model-selection", "bayes")}


def question(qid, marks, topic, text, paper=0):
    return {"q": qid, "marks": marks, "topics": [topic], "text": text, "paper": paper}


def build(questions, *papers):
    return practice.build(PATTERN, papers, questions, TOPICS, list(TOPICS))


MODEL = {"id": "MODEL", "course": "MLNEW", "label": "Model paper", "model": True}
OLD = {"id": "OLD", "course": "MLOLD", "label": "June 2026"}


class PracticeTests(unittest.TestCase):
    def test_task_recognizes_exam_actions(self):
        self.assertEqual(practice.task("Define overfitting."), "explain or recall")
        self.assertEqual(practice.task("A model has 2% training error. Diagnose the problem."), "diagnose or decide")
        self.assertEqual(practice.task("Given the data, calculate the gain of each attribute."), "calculate")
        self.assertEqual(practice.task("Build a dendrogram, showing each merge."), "apply or construct")
        self.assertEqual(practice.task("Derive the MLE of lambda."), "derive or verify")

    def test_preserves_complete_option_and_repairs_an_independent_group(self):
        source = [
            question("A1", 3, "model-selection", "A model has high training error. Diagnose and justify."),
            question("A2", 3, "pca", "Given eigenvalues 4 and 1, find the variance explained."),
            question("B3a", 5, "pca", "a) Given a matrix, find its eigenvalues. (5)"),
            question("B3b", 4, "pca", "b) Using the previous result, find the variance explained. (4)"),
            question("B4a", 2, "id3", "Compute the entropy of the split (not legible)."),
            question("B4b", 3, "bayes", "Find the posterior for the given data."),
            question("B4c", 4, "regression", "Run two regression updates."),
            question("B11a", 2, "id3", "Given 4 positive labels, compute the root entropy.", 1),
            question("B11b", 12, "id3", "Explain why ID3 overfits.", 1),
        ]
        result = build(source, MODEL, OLD)
        self.assertEqual(result["basis"], "syllabus-led practice")
        self.assertEqual(len(result["sets"]), 1)
        self.assertTrue(result["sets"][0]["complete"])
        options = result["sets"][0]["modules"][0]["part_b"]
        self.assertEqual({tuple(q["id"] for q in option) for option in options},
                         {("MODEL:B3a", "MODEL:B3b"), ("MODEL:B4b", "MODEL:B4c", "OLD:B11a")})
        self.assertTrue(all(sum(q["marks"] for q in option) == 9 for option in options))
        pca = next(option for option in options if option[0]["id"] == "MODEL:B3a")
        self.assertEqual(pca[0]["text"], "Given a matrix, find its eigenvalues.")

    def test_does_not_inflate_fragments_or_use_unverified_text(self):
        source = [
            question("B3a", 4, "regression", "Calculate the fit. (3)"),
            question("B3b", 5, "pca", "From part a above, find the components."),
            question("B4a", 2, "bayes", "Find the MAP for the given observations."),
            question("A1", 3, "id3", "Given the data, calculate gain.", 1),
        ]
        result = build(source, MODEL, {**OLD, "extract_status": "review: incomplete"})
        paper = result["sets"][0]
        self.assertFalse(paper["complete"])
        self.assertEqual(paper["modules"][0]["part_a"], [])
        self.assertEqual(paper["modules"][0]["part_b"], [])
        self.assertEqual([q["id"] for q in result["worked_review"]["1"]], ["MODEL:B4a"])

    def test_legacy_pattern_preserves_fourteen_mark_question(self):
        pattern = {**PATTERN, "pattern": {**PATTERN["pattern"], "part_b_marks": 14}}
        source = [question("B11", 14, "id3", "Calculate gain for each attribute in the given table.")]
        result = practice.build(pattern, [OLD], source, TOPICS, list(TOPICS))
        self.assertEqual(result["sets"][0]["modules"][0]["part_b"][0][0]["marks"], 14)

    def test_backup_can_revisit_a_topic_with_a_different_task(self):
        source = [
            question("A1", 3, "model-selection", "A model has high training error. Diagnose the problem."),
            question("A2", 3, "pca", "Given eigenvalues 4 and 1, find the variance explained."),
            question("A3", 3, "regression", "Differentiate regression and classification."),
            question("A4", 3, "bayes", "State Bayes' theorem."),
            question("B3", 9, "pca", "Given a covariance matrix, compute every eigenvalue."),
            question("B4", 9, "regression", "Given three observations, calculate the fitted line."),
            question("B11", 9, "pca", "Derive the PCA variance criterion.", 1),
            question("B12", 9, "regression", "Derive the normal equation for least squares.", 1),
        ]
        sets = build(source, MODEL, OLD)["sets"]
        self.assertEqual(len(sets), 2)
        self.assertTrue(all(s["complete"] for s in sets))
        options = [s["modules"][0]["part_b"] for s in sets]
        self.assertEqual({option[0]["topic"] for option in options[0]}, {"pca", "regression"})
        self.assertEqual({option[0]["topic"] for option in options[1]}, {"pca", "regression"})
        self.assertFalse({option[0]["task"] for option in options[0]} & {option[0]["task"] for option in options[1]})

    def test_project_based_pattern_keeps_two_and_six_mark_questions(self):
        pattern = {**PATTERN, "pattern": {"part_a": 2, "part_a_marks": 2, "part_b_marks": 6}}
        source = [
            question("A1", 2, "model-selection", "Explain the role of validation."),
            question("A2", 2, "regression", "Compare two regression losses."),
            question("B3a", 2, "pca", "Find the variance of a supplied sample."),
            question("B3b", 4, "id3", "Construct an ID3 tree from this table."),
            question("B4", 6, "bayes", "Evaluate the posterior for each class in the given dataset."),
        ]
        result = practice.build(pattern, [MODEL], source, TOPICS, list(TOPICS))
        section = result["sets"][0]["modules"][0]
        self.assertTrue(result["sets"][0]["complete"])
        self.assertEqual(sum(q["marks"] for q in section["part_a"]), 4)
        self.assertEqual([sum(q["marks"] for q in option) for option in section["part_b"]], [6, 6])

    def test_verified_supplements_build_options_without_becoming_exam_history(self):
        directory = Path(_util.new_subject("supplemental_practice", code="PCEOT503"))
        cfg_path = directory / "subject.json"
        cfg = json.loads(cfg_path.read_text())
        cfg.update(modules=1, pattern={"part_a": 2, "part_a_marks": 3, "part_b_marks": 9, "subq": 6})
        cfg_path.write_text(json.dumps(cfg))
        topics = {name: {"name": name, "module": 1, "notes": []} for name in ("line models", "insulators")}
        (directory / "topics.json").write_text(json.dumps({"topics": topics}))
        source_dir = directory / "practice-sources"
        source_dir.mkdir()
        sources_path = source_dir / "questions.json"

        def exercise(qid, marks, topic, method, **extra):
            return {"q": qid, "marks": marks, "topics": [topic], "method": method,
                    "text": method + ".", **extra}

        internal = {"id": "series-1", "course": "PCEOT503", "label": "Series 1", "kind": "internal",
                    "verified": True, "questions": [
                        exercise("A1", 3, "line models", "Draw the nominal circuits"),
                        exercise("A2", 3, "insulators", "Define voltage grading"),
                        exercise("B4aa", 5, "line models", "Calculate nominal-T constants",
                                 answer_check="Cascade the series, shunt, and series two-port matrices."),
                        exercise("B4ab", 4, "insulators", "Calculate disc voltages"),
                        exercise("B5", 4, "line models", "Reuse an unavailable result", standalone=False),
                    ]}
        sibling = {"id": "sibling-exam", "course": "EET301", "label": "April 2026", "kind": "sibling",
                   "verified": True, "questions": [
                       exercise("B1", 5, "line models", "Calculate nominal-pi constants"),
                       exercise("B2", 4, "insulators", "Explain grading methods"),
                   ]}
        sources_path.write_text(json.dumps({"sources": [internal, sibling, {"verified": False}]}))
        subprocess.run([sys.executable, os.path.join(_util.SCRIPTS, "predict.py"), str(directory)],
                       capture_output=True, text=True, check=True)
        results = json.loads((directory / "results.json").read_text())
        self.assertEqual(results["papers"], [])
        self.assertEqual(results["backtest"], {})
        self.assertEqual(results["behaviour"]["per_paper"], [])
        self.assertEqual(len(results["practice"]["supplemental_sources"]), 2)
        first = results["practice"]["sets"][0]
        self.assertTrue(first["complete"])
        options = first["modules"][0]["part_b"]
        self.assertEqual([sum(q["marks"] for q in option) for option in options], [9, 9])
        methods = {q["method"] for option in options for q in option}
        self.assertTrue({"Calculate nominal-T constants", "Calculate nominal-pi constants"} <= methods)
        self.assertNotIn("Reuse an unavailable result", methods)
        self.assertIn("Part B study plan", (directory / "FORECAST.md").read_text())
        checks = results["practice"]["answer_checks"]["1"]
        self.assertEqual(checks[0]["id"], "check-practice-series-1:B4aa")
        actual = {"questions": [{"q": "A1", "marks": 3, "practice_matches": [checks[0]["id"]]}]}
        scores = practice_score(results["practice"], actual, include_review=True)
        self.assertEqual(scores["All sets"]["total"], 0)
        self.assertEqual(scores["Sets + review"]["total"], 3)

        sibling["questions"][0]["topics"] = ["outside target syllabus"]
        sources_path.write_text(json.dumps({"sources": [sibling]}))
        with self.assertRaisesRegex(ValueError, "sibling-exam:B1"):
            practice.load_sources(directory, cfg["code"], topics)

    def test_scores_reviewed_matches_and_counts_alternatives_once(self):
        sets = {"sets": [
            {"number": 1, "modules": [{"part_a": [{"id": "model:A1"}], "part_b": [[{"id": "model:B3a"}]]}]},
            {"number": 2, "modules": [{"part_a": [], "part_b": [[{"id": "old:B11b"}, {"id": "old:B12"}]]}]},
        ]}
        paper = {"questions": [
            {"q": "A1", "marks": 3, "practice_matches": ["model:A1"]},
            {"q": "B3a", "marks": 5, "practice_matches": ["model:B3a"]},
            {"q": "B3b", "marks": 4, "practice_matches": ["old:B11b"]},
            {"q": "B4", "marks": 9, "practice_matches": ["old:B12"]},
        ]}
        self.assertEqual([r["total"] for r in practice_score(sets, paper).values()], [8, 9, 12])
        sets["worked_review"] = {"1": [{"id": "old:A1"}]}
        paper["questions"][0]["practice_matches"] = ["old:A1"]
        self.assertEqual(practice_score(sets, paper, include_review=True)["Sets + review"]["total"], 12)
        paper["questions"][0]["practice_matches"] = ["unknown:A1"]
        with self.assertRaisesRegex(ValueError, "A1"):
            practice_score(sets, paper)

    def test_checked_questions_in_review_papers_enter_drills_and_checks(self):
        source = [
            question("B11a", 6, "pca", "Compute covariance matrix and eigenvalues of the dataset.", 0),
            question("B11b", 8, "id3", "Garbled unchecked sibling question.", 0),
        ]
        source[0]["checked"] = True
        source[0]["answer_check"] = "Compute sample covariance then solve det(S - lambda I) = 0."
        result = practice.build(PATTERN, [{**OLD, "extract_status": "review: missing A1"}], source, TOPICS, list(TOPICS))
        self.assertEqual([q["id"] for q in result["worked_review"]["1"]], ["OLD:B11a"])
        self.assertEqual(result["answer_checks"]["1"][0]["id"], "check-OLD:B11a")
        self.assertEqual(result["sets"][0]["modules"][0]["part_b"], [])

    def test_part_b_prefers_part_b_fragments_and_tracks_uncovered_topics(self):
        topics = {
            **TOPICS,
            "bayes": {"module": 1, "name": "Naive Bayes"},
            "regression": {"module": 1, "name": "Regression"},
        }
        source = [
            question("A1", 3, "model-selection", "A model has high training error. Diagnose and justify."),
            question("A2", 3, "pca", "Given eigenvalues 4 and 1, find the variance explained."),
            question("B3a", 6, "pca", "Compute eigenvalues and eigenvectors of the given matrix."),
            question("B3b", 3, "regression", "Compute ridge update for the given step size."),
            question("B4", 9, "id3", "Calculate information gain for every attribute in the dataset."),
            question("B5a", 3, "bayes", "Compute the posterior probability for the given sample."),
        ]
        supplemental = [{"id": "practice-s1", "course": "MLNEW", "label": "Series 1", "kind": "internal",
                         "questions": [question("A3", 3, "regression", "Define L1 regularization.", 0)]}]
        result = practice.build(PATTERN, [MODEL], source, topics, list(topics), supplemental)
        options = result["sets"][0]["modules"][0]["part_b"]
        chosen_ids = {q["id"] for opt in options for q in opt}
        self.assertIn("MODEL:B3b", chosen_ids)
        self.assertNotIn("practice-s1:A3", chosen_ids)
        self.assertIn("MODEL:B5a", [q["id"] for q in result["part_a_review"]["1"]])
        self.assertEqual(result["uncovered_topics"]["1"], [])


if __name__ == "__main__":
    unittest.main()
