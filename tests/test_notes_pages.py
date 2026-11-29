"""Which notes file to study from per module, and page numbers for topics that have none.

PBCST504 has three sets of notes for module 1 (30, 34 and 63 pages) and a topics.json built by hand, so none of its
topics showed notes pages and the notes prior was flat. See ktu.rank_notes and ktu.fill_pages."""
import json, os, unittest
from unittest import mock

import _util as U
import fetch
import ktu
import predict

TIMER = "timer counter overflow TMOD TH0 TL0 reload mode gate"
INT = "interrupt vector priority IE enable service routine pending"
SERIAL = "serial baud SBUF SCON UART transmit receive framing"
STACK = "stack pointer MSP PSP push pop thread handler privilege"
GARDEN = "garden tomato compost soil watering seedling harvest mulch"
ITEMS = [(1, "Timer modes", "Timers"), (1, "Interrupt priority", "Interrupts"), (1, "Serial baud rate", "Serial port")]


def page(words, n=3):
    return f"Heading line\n" + (" ".join([words] * n)) + " and some more explanatory text for this page.\n"


def notes_folder(name, files):
    """Subject folder with notes/<file>.txt, each a list of page texts."""
    D = U.new_subject(name)
    os.makedirs(os.path.join(D, "notes"))
    for f, pgs in files.items():
        open(os.path.join(D, "notes", f + ".txt"), "w", encoding="utf-8").write("\f".join(pgs))
        open(os.path.join(D, "notes", f + ".pdf"), "wb").write(b"%PDF-1.4 test")
    return D


def save(D, topics):
    json.dump({"topics": topics}, open(os.path.join(D, "topics.json"), "w", encoding="utf-8"))


def load(D):
    return json.load(open(os.path.join(D, "topics.json"), encoding="utf-8"))["topics"]


def syllabus(items=ITEMS):
    return mock.patch.object(ktu, "syllabus_topics", return_value=items)


FOCUSED = [page(TIMER), page(TIMER), page(INT), page(INT), page(SERIAL), page(SERIAL), page(STACK)]


class TestFileModule(unittest.TestCase):
    def test_module_tokens(self):
        f = fetch.notes_file_module
        for name, want in [("SET 3 PBCST504 MC M1-KTUNOTES.LIVE.pdf", 1), ("M3 MC- KTUNOTES.LIVE .pdf", 3), ("MOD 3 notes", 3),
                           ("Module 1.pdf", 1), ("module1.txt", 1), ("Module IV notes.pdf", 4), ("MODULE II", 2),
                           ("DAA notes", None), ("Model paper", None)]:
            self.assertEqual(f(name), want, name)

    def test_several_modules_is_all(self):
        for name in ("CN M1-M4 notes.pdf", "Module 1 and 2.pdf", "M1 & M2", "All modules notes", "M1-4"):
            self.assertEqual(fetch.notes_file_module(name), "all", name)

    def test_notes_pages_does_not_pin_an_all_modules_file_to_module_1(self):
        D = notes_folder("pg_all", {"CN M1-M4 notes": [page(TIMER)]})
        self.assertEqual([p[2] for p in ktu.notes_pages(D)], [None])


class TestRanking(unittest.TestCase):
    def test_file_covering_more_syllabus_beats_a_longer_off_topic_one(self):
        D = notes_folder("rank_cov", {"Focused M1": FOCUSED, "Long M1": [page(GARDEN)] * 40 + [page(TIMER)]})
        with syllabus():
            r = ktu.rank_notes(D)["modules"]["1"]
        self.assertEqual([e["file"] for e in r["files"]], ["Focused M1", "Long M1"])
        self.assertEqual((r["basis"], r["items"], r["files"][0]["covered"]), ("syllabus", 3, 3))
        self.assertGreater(r["files"][1]["pages"], r["files"][0]["pages"])

    def test_problems_file_is_penalised(self):
        D = notes_folder("rank_prob", {"M1 Problems and Solutions": FOCUSED, "M1 Notes": FOCUSED})
        with syllabus():
            r = ktu.rank_notes(D)["modules"]["1"]["files"]
        self.assertEqual([e["file"] for e in r], ["M1 Notes", "M1 Problems and Solutions"])
        self.assertEqual([e["penalised"] for e in r], [False, True])
        self.assertAlmostEqual(r[1]["score"], r[0]["score"] * ktu.RANK_PENALTY, places=2)

    def test_no_syllabus_falls_back_to_topic_names_then_size(self):
        D = notes_folder("rank_fb", {"Focused M1": FOCUSED, "Long M1": [page(GARDEN)] * 30})
        topics = {"T": {"name": "Timer modes", "module": 1}, "I": {"name": "Interrupt priority", "module": 1}}
        with syllabus([]):
            r = ktu.rank_notes(D, topics)["modules"]["1"]
            self.assertEqual((r["basis"], r["files"][0]["file"]), ("topics", "Focused M1"))
            r = ktu.rank_notes(D, {})["modules"]["1"]
        self.assertEqual((r["basis"], r["files"][0]["file"]), ("size", "Long M1"))

    def test_ranking_is_written_and_marked_in_materials(self):
        D = notes_folder("rank_rec", {"Focused M1": FOCUSED, "Long M1": [page(GARDEN)] * 40})
        recs = [{"kind": "notes", "name": n, "file": os.path.join(D, "notes", n + ".pdf")} for n in ("Focused M1", "Long M1")]
        json.dump({"records": recs}, open(os.path.join(D, "materials.json"), "w"))
        with syllabus():
            ktu.rank_notes(D)
        saved = json.load(open(os.path.join(D, "notes", "NOTES_RANKING.json")))
        self.assertEqual(saved["modules"]["1"]["files"][0]["file"], "Focused M1")
        got = {r["name"]: r for r in json.load(open(os.path.join(D, "materials.json")))["records"]}
        self.assertTrue(got["Focused M1"]["best_for_module"])
        self.assertFalse(got["Long M1"]["best_for_module"])
        self.assertEqual(got["Focused M1"]["best_modules"], [1])

    def test_report_line_names_the_best_notes(self):
        D = notes_folder("rank_line", {"SET 3 X M1-KTUNOTES.LIVE": FOCUSED})
        with syllabus():
            ktu.rank_notes(D)
        self.assertEqual(predict.best_notes_lines(D),
                         ["- Best notes for Module 1: SET 3 X M1 (7 pages; covers 3 of 3 syllabus items)"])


class TestRanges(unittest.TestCase):
    def test_contiguous_pages_merge_across_a_gap_of_one(self):
        self.assertEqual(ktu.pick_ranges([(2, .5), (3, .5), (5, .4)]), [(2, 5)])
        self.assertEqual(ktu.pick_ranges([(2, .5), (4, .5), (7, .5)]), [(2, 4), (7, 7)])

    def test_top_three_ranges_and_no_stray_pages(self):
        got = ktu.pick_ranges([(2, .5), (10, .5), (20, .5), (30, .5)])
        self.assertEqual(len(got), 3)
        self.assertEqual(ktu.pick_ranges([(2, .5), (3, .5), (4, .5), (20, .1)]), [(2, 4)], "a weak lone page is dropped")

    def test_total_pages_are_capped(self):
        got = ktu.pick_ranges([(p, .5 if p != 9 else .9) for p in range(1, 31)])
        self.assertEqual(sum(b - a + 1 for a, b in got), ktu.PAGES_MAX)
        self.assertTrue(any(a <= 9 <= b for a, b in got), "the cut keeps the best page")


class TestFillPages(unittest.TestCase):
    def test_topic_without_refs_gets_ranges_from_the_best_file(self):
        D = notes_folder("fill_best", {"Focused M1": FOCUSED, "Weak M1": [page(TIMER)] * 2 + [page(GARDEN)] * 3})
        save(D, {"T": {"name": "Timer modes", "module": 1, "notes": []}})
        with syllabus():
            ktu.fill_pages(D)
        t = load(D)["T"]
        self.assertEqual(t["notes"], ["M1:1-2"])
        self.assertEqual(t["notes_src"], [["Focused M1", 1, 2]])

    def test_topic_found_only_in_a_lower_ranked_file_uses_it(self):
        extra = [page(GARDEN)] * 2 + [page(STACK)] * 3
        D = notes_folder("fill_low", {"Focused M1": [p for p in FOCUSED if STACK not in p], "SET 2 M1": extra})
        save(D, {"S": {"name": "Stack pointers MSP PSP", "module": 1}, "T": {"name": "Timer modes", "module": 1}})
        with syllabus():
            r = ktu.rank_notes(D)["modules"]["1"]["files"]
            self.assertEqual(r[0]["file"], "Focused M1")
            ktu.fill_pages(D)
        T = load(D)
        self.assertEqual(T["S"]["notes_src"], [["SET 2 M1", 3, 5]])
        self.assertEqual(T["T"]["notes_src"][0][0], "Focused M1", "a topic the best file covers stays there")

    def test_existing_refs_are_untouched(self):
        D = notes_folder("fill_keep", {"Focused M1": FOCUSED})
        keep = {"name": "Timer modes", "module": 1, "notes": ["M1:30-35"], "notes_src": [["Elsewhere", 30, 35]]}
        child = {"name": "Timer modes: gate", "module": 1, "notes": [], "notes_parent": ["M1:1-2"], "parent": "K"}
        save(D, {"K": keep, "C": child, "Z": {"name": "Timer modes", "module": 1, "notes": []}})
        with syllabus():
            ktu.fill_pages(D)
        T = load(D)
        self.assertEqual({k: v for k, v in T["K"].items() if k != "covers"}, keep)
        self.assertEqual(T["C"]["notes"], [])
        self.assertEqual(T["Z"]["notes"], ["M1:1-2"])

    def test_no_match_keeps_empty_notes_and_other_modules_are_not_searched(self):
        D = notes_folder("fill_none", {"Focused M1": FOCUSED, "Focused M2": [page(GARDEN)] * 3})
        save(D, {"N": {"name": "Quantum chromodynamics", "module": 1}, "M": {"name": "Timer modes", "module": 2},
                 "OFF_SYLLABUS": {"name": "Old", "module": 0, "notes": []}})
        with syllabus([]):
            out = ktu.fill_pages(D)
        T = load(D)
        self.assertEqual((T["N"]["notes"], T["M"]["notes"], T["OFF_SYLLABUS"]["notes"]), ([], [], []))
        self.assertIn("not in the notes", out[-1])

    def test_all_modules_file_is_used_for_any_module(self):
        D = notes_folder("fill_all", {"CN M1-M4 notes": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 3}})
        with syllabus([]):
            ktu.fill_pages(D)
        self.assertEqual(load(D)["T"]["notes"], ["M3:1-2"])

    def test_no_tags_or_other_files_change(self):
        D = notes_folder("fill_tags", {"Focused M1": FOCUSED})
        papers = {"papers": [{"id": "p", "questions": [{"q": "A1", "text": "Explain timer modes", "topics": ["T"]}]}]}
        pj = os.path.join(D, "papers.json")
        json.dump(papers, open(pj, "w"))
        before = open(pj).read()
        save(D, {"T": {"name": "Timer modes", "module": 1, "family": "f", "model": True, "weight_hint": 1.3}})
        with syllabus():
            ktu.fill_pages(D)
        self.assertEqual(open(pj).read(), before)
        t = load(D)["T"]
        self.assertEqual((t["family"], t["model"], t["weight_hint"], list(load(D))), ("f", True, 1.3, ["T"]))

    def test_draft_topics_on_an_existing_file_fills_pages_and_covers(self):
        D = notes_folder("fill_draft", {"Focused M1": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 1, "notes": []}})
        with syllabus():
            msg = ktu.draft_topics(D)
        self.assertIn("added page refs to 1 topics", msg)
        self.assertEqual(load(D)["T"]["notes"], ["M1:1-2"])

    def test_prior_now_sees_the_pages(self):
        D = notes_folder("fill_prior", {"Focused M1": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 1, "notes": []}})
        with syllabus([]):
            ktu.fill_pages(D)
        self.assertEqual(predict.notes_pages(load(D)["T"]), 2)

    def test_pages_command_prints_and_fills(self):
        D = notes_folder("fill_cli", {"Focused M1": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 1}})
        with syllabus([]), mock.patch("sys.argv", ["ktu.py", "pages", D]), mock.patch("builtins.print") as pr:
            ktu.main()
        text = "\n".join(str(c.args[0]) for c in pr.call_args_list)
        self.assertIn("T: M1:1-2", text)


if __name__ == "__main__":
    unittest.main()
