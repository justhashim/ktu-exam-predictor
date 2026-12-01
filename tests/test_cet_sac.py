import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

import _util  # sets the isolated study/cache directories before the scripts load
import fetch
import ktu
import safety


ASSET = "https://github.com/mareomanoj6/ksu-cet-sac-assets/releases/download/v3.0.0/example.pdf"
PROXY = "https://sac-pdf-proxy.ksucetsac2024.workers.dev?"


class CetSacTests(unittest.TestCase):
    def test_branch_payload_filters_subject_and_separates_internals(self):
        papers = [{"label": label, "href": PROXY + urlencode({"url": ASSET})}
                  for label in ("Series 1", "Semester Exam", "Model Question Paper", "Question Bank")]
        subject = {"name": "Power Systems", "yearGroups": [{"year": 2024, "papers": papers}]}
        data = {"el": {"sem5": {"subjects": [subject]}}, "eee": {"sem5": {"subjects": [subject]}}}
        payload = "12:" + json.dumps({"allPapers": data})
        markup = f"<script>self.__next_f.push({json.dumps([1, payload])})</script>"
        fetch.sac_index.cache_clear()
        self.addCleanup(fetch.sac_index.cache_clear)
        with patch.object(fetch, "get", return_value=markup):
            past, practice = fetch.sac_papers({"sem": "S5", "name": "Power Systems", "code": "PCEOT503"})
        self.assertEqual([p["label"] for p in past], ["CET SAC Semester Exam (2024 intake)"])
        self.assertEqual(len(practice), 3)

    def test_syllabus_section_does_not_include_other_courses(self):
        with patch.object(fetch, "pdf_raw_text", return_value=(
            "SEMESTER S5\nPOWER SYSTEMS\nCourse Code PCEOT503 details\nSYLLABUS\nM1\n"
            "\fASSESSMENT FOR POWER SYSTEMS\fANOTHER COURSE\nCourse Code PCEOT504 details\n"
        )):
            courses = fetch.sac_course_sections("example.pdf")
        name, section = courses["PCEOT503"]
        self.assertEqual(name, "Power Systems")
        self.assertIn("ASSESSMENT FOR POWER SYSTEMS", section)
        self.assertNotIn("PCEOT504", section)

    def test_subject_matching_accepts_singular_titles_used_by_sac(self):
        subject = {"name": "Microcontroller and Embedded Systems"}
        with patch.object(fetch, "sac_index", return_value={"sem5": {"subjects": [subject]}}):
            self.assertEqual(fetch.sac_subjects("question-papers", "allPapers",
                                               {"sem": "S5", "name": "Microcontrollers and Embedded Systems"}), [subject])

    def test_cse_microcontroller_series_and_model_use_the_cse_department(self):
        def subject(title, labels):
            return {"name": title, "yearGroups": [{"year": 2024, "papers": [
                {"label": label, "href": ASSET} for label in labels]}]}

        departments = {
            "cse": {"sem5": {"subjects": [subject("Microcontrollers",
                                                 ["Series 1", "Series 2", "Model Question Paper"])]}},
            "el": {"sem5": {"subjects": [subject("Microcontrollers", ["Semester Exam"])]}},
        }
        payload = "12:" + json.dumps({"allPapers": departments})
        markup = f"<script>self.__next_f.push({json.dumps([1, payload])})</script>"
        fetch.sac_index.cache_clear()
        self.addCleanup(fetch.sac_index.cache_clear)
        with patch.object(fetch, "get", return_value=markup):
            exams, practice = fetch.sac_papers(
                {"branch": "CSE", "sem": "S5", "code": "PBCST504", "name": "Microcontrollers"})
        self.assertEqual(exams, [])
        self.assertEqual([name for _, name, _ in practice], [
            "CET SAC Series 1 (2024 intake)", "CET SAC Series 2 (2024 intake)",
            "CET SAC Model Question Paper (2024 intake)",
        ])

    def test_release_proxy_cannot_forward_an_arbitrary_target(self):
        with patch.dict("os.environ", {"KTU_NO_NETWORK": ""}):
            self.assertEqual(safety.check_url(ASSET), ASSET)
            for invalid in ("https://github.com/unrelated/project/releases/download/v1/a.pdf",
                            "https://sac.ksucet.in.example.com/syllabus"):
                self.assertIsNone(fetch.sac_pdf(PROXY + urlencode({"url": invalid})))
                with self.assertRaises(safety.BlockedURL):
                    safety.check_url(invalid)

    def test_topic_draft_uses_only_target_course_in_semester_pdf(self):
        text = ("SEMESTER S5\nOTHER COURSE\nCourse Code PCEOT502\nSYLLABUS\n1\nPower Electronics\n"
                "\fSEMESTER S5\nPOWER SYSTEMS\nCourse Code PCEOT503\nSYLLABUS\n1\nLoad Duration Curve\n")
        with tempfile.TemporaryDirectory() as temp:
            study = Path(temp)
            (study / "subject.json").write_text(json.dumps({"code": "PCEOT503", "semester": "S5"}))
            (study / "syllabus").mkdir()
            (study / "syllabus" / "CET-SAC-EL-S5.pdf").touch()
            with patch.object(fetch, "pdf_raw_text", return_value=text):
                self.assertEqual(ktu.syllabus_topics(temp), [(1, "Load Duration Curve", "")])

    def test_practice_init_skips_duplicate_model_and_writes_unverified_skeleton(self):
        model_header = "MODEL QUESTION PAPER\nAPJ ABDUL KALAM TECHNOLOGICAL UNIVERSITY\nCourse Code: PCCST501\n"
        with tempfile.TemporaryDirectory() as temp:
            study = Path(temp)
            (study / "subject.json").write_text(json.dumps({"code": "PCCST501"}))
            (study / "model").mkdir()
            (study / "model" / "PCCST501_model.pdf").write_bytes(b"%PDF")
            ps = study / "practice-sources"
            ps.mkdir()
            (ps / "PCCST501 CET SAC Model Question Paper.pdf").write_bytes(b"%PDF")
            (ps / "PCCST501 CET SAC Model Question Paper.txt").write_text(model_header)
            (ps / "PCCST501 CET SAC Series 1.pdf").write_bytes(b"%PDF")
            (ps / "PCCST501 CET SAC Series 1.txt").write_text("x")
            msg = ktu.practice_init(temp)
            self.assertIn("1 unverified source(s)", msg)
            self.assertIn("skipped 1 duplicate model", msg)
            data = json.loads((ps / "questions.json").read_text())
            self.assertEqual(len(data["sources"]), 1)
            self.assertFalse(data["sources"][0]["verified"])
            self.assertEqual(ktu.practice_init(temp), "kept existing practice-sources/questions.json")
