"""Which notes file to study from per module, and page numbers for topics that have none.

PBCST504 has three sets of notes for module 1 (30, 34 and 63 pages) and a topics.json built by hand, so none of its
topics showed notes pages and the notes prior was flat. See ktu.rank_notes and ktu.fill_pages."""
import contextlib, io, json, os, unittest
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

    def test_pages_command_prints_and_fills(self):
        D = notes_folder("fill_cli", {"Focused M1": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 1}})
        with syllabus([]), mock.patch("sys.argv", ["ktu.py", "pages", D]), mock.patch("builtins.print") as pr:
            ktu.main()
        text = "\n".join(str(c.args[0]) for c in pr.call_args_list)
        self.assertIn("T: M1:1-2", text)


    def test_filled_refs_are_display_only_and_do_not_move_the_forecast(self):
        import copy
        D = notes_folder("fill_prior", {"Focused M1": FOCUSED})
        topics = {"T": {"name": "Timer modes", "module": 1, "notes": [], "weight_hint": 1.2},
                  "U": {"name": "Quantum chromodynamics", "module": 1, "notes": [], "weight_hint": 0.8},
                  "R": {"name": "Real refs", "module": 1, "notes": ["M1:1-4"]}}
        before = copy.deepcopy(topics)
        save(D, topics)
        with syllabus([]):
            ktu.fill_pages(D)
        T = load(D)
        self.assertEqual((T["T"]["notes"], T["T"]["pages_auto"]), (["M1:1-2"], True))
        self.assertEqual(predict.notes_pages(T["T"]), 0)
        self.assertEqual(predict.notes_prior(T, 3), predict.notes_prior(before, 3))
        self.assertEqual(predict.effort_map(T), predict.effort_map(before))

    def test_a_rerun_changes_nothing_and_redo_recomputes(self):
        D = notes_folder("fill_again", {"Focused M1": FOCUSED})
        save(D, {"T": {"name": "Timer modes", "module": 1}, "U": {"name": "Interrupt priority", "module": 1}})
        with syllabus([]):
            ktu.fill_pages(D)
            first = open(os.path.join(D, "topics.json")).read()
            out = ktu.fill_pages(D)
            self.assertEqual(open(os.path.join(D, "topics.json")).read(), first)
            self.assertIn("Page refs added to 0", out[-1])
            ktu.fill_pages(D, redo=True)
        self.assertEqual(open(os.path.join(D, "topics.json")).read(), first)

    def test_two_prepares_give_the_same_topics_file(self):
        D = notes_folder("fill_twice", {"Focused M1": FOCUSED})
        page_ = {"modules": [{"module": 1, "topics": [{"name": "Timer modes", "weightage": "High"},
                                                      {"name": "Interrupt priority", "weightage": "Low"}]}]}
        with syllabus(), mock.patch.object(ktu, "topics_page", return_value=page_):
            ktu.draft_topics(D)
            one = open(os.path.join(D, "topics.json")).read()
            ktu.draft_topics(D)
            two = open(os.path.join(D, "topics.json")).read()
        self.assertEqual(one, two)
        T = json.loads(one)["topics"]
        listed = [t for k, t in T.items() if k != "OFF_SYLLABUS"]
        self.assertTrue(all(t.get("notes") and t.get("pages_auto") for t in listed))
        self.assertTrue(all(t.get("weight_hint") for t in listed), "listed topics keep their hint-based prior")

    def test_odd_topics_are_skipped_without_crashing_or_changing_them(self):
        D = notes_folder("fill_odd", {"Focused M1": FOCUSED})
        odd = {"S": "just a string", "N": {"module": 1}, "NULL": {"name": "Timer modes", "module": None},
               "STR": {"name": "Timer modes", "module": "1"}, "B": {"name": "Timer modes", "module": True},
               "OK": {"name": "Timer modes", "module": 1}}
        save(D, odd)
        with syllabus([]):
            out = ktu.fill_pages(D)
        T = load(D)
        self.assertEqual(T["OK"]["notes"], ["M1:1-2"])
        for k in ("S", "N", "NULL", "STR", "B"):
            self.assertEqual(T[k], odd[k], k)
        self.assertIn("Page refs added to 1", out[-1])

    def test_syllabus_and_contents_pages_are_never_refs_or_coverage(self):
        syl = "Syllabus for this unit\n" + " ".join([TIMER] * 4) + " listed for the exam\n"
        toc = "Contents\n" + " ".join([TIMER] * 4) + " 1 2 3 4 5 6\n"
        D = notes_folder("fill_front", {"Focused M1": [syl, toc, page(GARDEN), page(TIMER), page(TIMER)]})
        save(D, {"T": {"name": "Timer modes", "module": 1}})
        with syllabus([]):
            ktu.fill_pages(D)
            self.assertEqual(ktu.rank_notes(D, {})["modules"]["1"]["files"][0]["pages"], 3)
        self.assertEqual(load(D)["T"]["notes_src"], [["Focused M1", 4, 5]])

    def test_a_passing_mention_is_not_a_match(self):
        passing = "Heading line\n" + " ".join([GARDEN] * 3) + " the routing protocol uses flooding once here, and more garden text.\n"
        D = notes_folder("fill_pass", {"Focused M1": [passing, passing, page("flooding flooding sends packets on every link flooding")]})
        save(D, {"F": {"name": "Flooding", "module": 1}})
        with syllabus([]):
            ktu.fill_pages(D)
        self.assertEqual(load(D)["F"]["notes_src"], [["Focused M1", 3, 3]])


class TestScans(unittest.TestCase):
    def scan_folder(self, name, text_pages, scan_pages):
        D = notes_folder(name, {"Weak M3": text_pages})
        open(os.path.join(D, "notes", "Scan M3.txt"), "w").write("\f" * scan_pages)    # no text: a scan
        open(os.path.join(D, "notes", "Scan M3.pdf"), "wb").write(b"%PDF-1.4 test")
        return D

    def test_a_weak_text_file_next_to_a_much_larger_scan_is_not_the_winner(self):
        D = self.scan_folder("scan_big", [page(TIMER)] * 3, 40)
        items = [(3, "Timer modes", ""), (3, "Interrupt priority", ""), (3, "Serial baud rate", ""), (3, "Stack pointers", "")]
        json.dump({"records": [{"kind": "notes", "name": "Weak M3", "file": os.path.join(D, "notes", "Weak M3.pdf")}]},
                  open(os.path.join(D, "materials.json"), "w"))
        with syllabus(items):
            r = ktu.rank_notes(D)["modules"]["3"]
        self.assertTrue(r["scan_larger"])
        self.assertEqual(r["scans"], [{"file": "Scan M3", "pages": 40}])
        self.assertEqual(predict.best_notes_lines(D),
                         ["- Module 3: notes are scanned (Scan M3, 40 pages); text notes cover 1 of 4 syllabus items"])
        rec = json.load(open(os.path.join(D, "materials.json")))["records"][0]
        self.assertFalse(rec["best_for_module"], "a weak text file is not flagged over a larger scan")

    def test_a_text_file_that_covers_the_module_stays_the_winner(self):
        D = self.scan_folder("scan_small", FOCUSED, 10)
        with syllabus([(3, "Timer modes", "")]):
            r = ktu.rank_notes(D)["modules"]["3"]
        self.assertFalse(r["scan_larger"])

    def test_scan_only_module_is_reported_as_scanned(self):
        D = notes_folder("scan_only", {"Text M1": FOCUSED})
        open(os.path.join(D, "notes", "Scan M3.txt"), "w").write("\f" * 30)
        with syllabus([]):
            ktu.rank_notes(D)
        self.assertEqual(predict.best_notes_lines(D)[1], "- Module 3: notes are scanned (Scan M3, 30 pages); no text notes")


class TestFetchNaming(unittest.TestCase):
    def run_notes(self, name, items):
        import shutil
        D = os.path.join(U.TMP, name, "predictor")
        shutil.rmtree(os.path.dirname(D), ignore_errors=True)
        os.makedirs(D)

        def fake_download(fid, path):
            open(path, "wb").write(fid.encode() * 3)
            return True
        fetch.RECORDS.clear()
        with mock.patch.object(fetch, "tree", return_value=items), mock.patch.object(fetch, "notes_root", return_value="R"), \
                mock.patch.object(fetch, "download_drive", side_effect=fake_download), \
                mock.patch.object(fetch, "to_text", return_value="text"), mock.patch.object(fetch, "outline", return_value=[]):
            with contextlib.redirect_stdout(io.StringIO()):
                fetch.cmd_notes("PCXXT501", D)
        return sorted(x for x in os.listdir(os.path.join(D, "notes")) if x.endswith(".pdf"))

    def test_nested_set_folders_use_the_immediate_parent_and_three_sets_are_kept(self):
        f = lambda n, i: {"type": "file", "name": n, "id": i}
        sets = [{"type": "folder", "name": f"SET {n}", "id": f"fold{n}_xxxxx", "children": [f("C M1.pdf", f"id_set{n}_m1_xxxxx")]}
                for n in (1, 2, 3)]
        items = [{"type": "folder", "name": "NOTES", "id": "notes_xxxxxx", "children": sets}]
        self.assertEqual(self.run_notes("nested3", items), ["C M1.pdf", "SET 2 C M1.pdf", "SET 3 C M1.pdf"])

    def test_a_clash_after_renaming_adds_more_parents(self):
        f = lambda n, i: {"type": "file", "name": n, "id": i}
        mk = lambda top, i: {"type": "folder", "name": top, "id": f"f{top}_xxxxxxxx", "children": [
            {"type": "folder", "name": "SET 1", "id": f"g{top}_xxxxxxxx", "children": [f("C M1.pdf", f"id_{i}_xxxxxxx")]}]}
        got = self.run_notes("nested_clash", [mk("A", 1), mk("B", 2), mk("C", 3)])
        self.assertEqual(got, ["C M1.pdf", "C SET 1 C M1.pdf", "SET 1 C M1.pdf"])

    def test_prefixed_name_keeps_pdf_when_truncated(self):
        n = fetch.pdf_name("x" * 200 + ".pdf", "PBCST504")
        self.assertTrue(n.endswith(".pdf") and len(n) <= 150, n)
        self.assertEqual(fetch.pdf_name("Notes M1.pdf", "DAA"), "DAA Notes M1.pdf")

    def test_duplicate_removal_only_deletes_the_files_own_images(self):
        D = os.path.join(U.TMP, "dropimg", "predictor")
        img = os.path.join(D, "notes", "img")
        os.makedirs(img, exist_ok=True)
        for n in ("M1-1.jpg", "M1-12.jpg", "M1-extra-1.jpg", "M1-notes-3.jpg", "M1-2.png"):
            open(os.path.join(img, n), "wb").write(b"x")
        for n in ("M1.pdf", "M1.txt"):
            open(os.path.join(D, "notes", n), "wb").write(b"x")
        fetch.drop_notes_copy(os.path.join(D, "notes", "M1.pdf"), D)
        self.assertEqual(sorted(os.listdir(img)), ["M1-extra-1.jpg", "M1-notes-3.jpg"])

    def test_part_numbers_are_not_ranges(self):
        f = fetch.notes_file_module
        self.assertEqual((f("M2-1.pdf"), f("M2-2 notes.pdf"), f("Module 3-1"), f("M4-3.pdf")), (2, 2, 3, 4))
        self.assertEqual((f("M1-2"), f("M1-M2"), f("M1-4"), f("M2-2019.pdf")), ("all", "all", "all", 2))

    def test_materials_flag_matches_windows_paths(self):
        D = notes_folder("win_paths", {"Focused M1": FOCUSED})
        json.dump({"records": [{"kind": "notes", "name": "x", "file": "C:\\study\\notes\\Focused M1.pdf"}]},
                  open(os.path.join(D, "materials.json"), "w"))
        with syllabus([]):
            ktu.rank_notes(D, {"T": {"name": "Timer modes", "module": 1}})
        self.assertTrue(json.load(open(os.path.join(D, "materials.json")))["records"][0]["best_for_module"])


if __name__ == "__main__":
    unittest.main()
