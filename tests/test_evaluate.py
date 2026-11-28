"""The evaluation harness: replays frozen forecasts with each ranking method and scores them on real papers.
Synthetic snapshots only: course AA is one where past-paper marks beat the notes prior, BB and CC the reverse."""
import json, os, random, re, shutil, unittest

import _util as U
import evaluate
import predict

STUDY = os.path.join(U.TMP, "eval_study")


def build(name, course, hot_pages, cold_pages, seed=1, n_papers=6, blind=True, tags="topics"):
    """Snapshot dir + real paper for a 2-module course: 4 hot topics asked in every paper, 8 cold ones never asked."""
    D = os.path.join(STUDY, name, "snap")
    if os.path.exists(os.path.dirname(D)):
        shutil.rmtree(os.path.dirname(D))
    os.makedirs(D)
    rng = random.Random(seed)
    hot = ["a0", "a1", "b0", "b1"]
    topics = {}
    for m, pre in ((1, "a"), (2, "b")):
        page = 1
        for i in range(6):
            k = f"{pre}{i}"
            n = hot_pages if k in hot else cold_pages
            topics[k] = {"name": f"Topic {k}", "module": m, "notes": [f"M{m}:{page}-{page + n - 1}"], "syllabus": "in"}
            page += n
    def questions(i):
        order = hot * 3
        rng.shuffle(order)
        qs = [{"q": f"A{j + 1}", "marks": 3, "topics": [order[j]]} for j in range(6)]
        qs += [{"q": f"B{7 + j}", "marks": 9, "topics": [order[6 + j]]} for j in range(6)]
        return qs
    papers = []
    for i in range(n_papers):
        qs = questions(i)
        for q in qs:
            q["text"] = f"Explain {q['topics'][0]} in paper {i} variant {rng.random():.4f}"
        papers.append({"id": f"P{i}", "label": f"Nov {2015 + i}", "type": "regular", "course": course, "questions": qs})
    json.dump({"code": course, "name": "Synthetic", "old_codes": [], "modules": 2,
               "pattern": {"part_a": 6, "part_a_marks": 3, "part_b_marks": 9, "subq": 18}, "alpha_history": 0.25,
               "course_boost": 3.0, "new_topic_questions": {}}, open(os.path.join(D, "subject.json"), "w"))
    json.dump({"topics": topics}, open(os.path.join(D, "topics.json"), "w"))
    json.dump({"papers": papers}, open(os.path.join(D, "papers.json"), "w"))
    real = {"label": "real", "questions": [{"q": q["q"], "marks": q["marks"], "topics": q["topics"]} for q in questions(99)]}
    pp = os.path.join(STUDY, name, "real.json")
    json.dump(real, open(pp, "w"))
    return {"name": name, "course": course, "snapshot": f"{name}/snap", "paper": f"{name}/real.json", "tags": tags,
            **({} if blind else {"blind": False})}


def manifest(entries, name="manifest.json"):
    p = os.path.join(STUDY, name)
    os.makedirs(STUDY, exist_ok=True)
    json.dump(entries, open(p, "w"))
    return p


def tree_state(root):
    return sorted((os.path.join(d, f), os.path.getmtime(os.path.join(d, f))) for d, _, fs in os.walk(root) for f in fs)


class TestManifest(unittest.TestCase):
    def test_manifest_problems(self):
        good = build("m_good", "AA", 1, 20)
        missing = dict(good, name="m_missing", paper="nowhere.json")
        bad_tags = build("m_tags", "AA", 1, 20)
        p = os.path.join(STUDY, "m_tags", "real.json")
        r = json.load(open(p)); r["questions"][0]["topics"] = ["zzz_not_a_topic"]; r["questions"][1]["topics"] = ["NEW_X"]
        json.dump(r, open(p, "w"))
        entries, problems = evaluate.load_manifest(manifest([good, missing, bad_tags]), STUDY)
        self.assertEqual([e["name"] for e in entries], ["m_good"])
        self.assertTrue(any("m_missing" in x and "missing" in x for x in problems), problems)
        self.assertTrue(any("m_tags" in x and "not in topics" in x and "zzz_not_a_topic" in x and "NEW_X" not in x
                            for x in problems), problems)
        self.assertTrue(os.path.isabs(entries[0]["snapshot"]) and entries[0]["blind"] is True)

    def test_unreadable_json_is_a_problem_not_a_crash(self):
        e = build("m_junk", "AA", 1, 20)
        open(os.path.join(STUDY, "m_junk", "snap", "papers.json"), "w").write("{not json")
        entries, problems = evaluate.load_manifest(manifest([e]), STUDY)
        self.assertEqual(entries, []); self.assertEqual(len(problems), 1)

    def test_snapshot_predict_cannot_load_is_a_problem(self):
        e = build("m_untagged", "AA", 1, 20)
        pj = os.path.join(STUDY, "m_untagged", "snap", "papers.json")
        P = json.load(open(pj)); P["papers"][0]["questions"][0]["topics"] = []; json.dump(P, open(pj, "w"))
        entries, problems = evaluate.load_manifest(manifest([e]), STUDY)
        self.assertEqual(entries, []); self.assertTrue(any("m_untagged" in x and "cannot be loaded" in x for x in problems), problems)

    def test_entries_without_a_course_or_name_are_problems(self):
        entries, problems = evaluate.load_manifest(manifest([{"snapshot": "x"}, "junk"]), STUDY)
        self.assertEqual(entries, []); self.assertEqual(len(problems), 2)


class TestScoring(unittest.TestCase):
    def test_new_tags_uncoverable(self):
        e = build("s_new", "AA", 1, 20)
        topics = json.load(open(os.path.join(STUDY, "s_new", "snap", "topics.json")))["topics"]
        qs = [{"q": "A1", "marks": 3, "part": "A", "topics": ["NEW_X"]}, {"q": "A2", "marks": 3, "part": "A", "topics": ["a0"]}]
        g = evaluate.gain(sorted(topics), topics, qs)
        self.assertLessEqual(max(g["curve"].values()), 0.5 + 1e-9)       # the NEW_X half can never be covered
        qs = [{"q": "A1", "marks": 3, "part": "A", "topics": ["NEW_X"]}]
        self.assertEqual(max(evaluate.gain(sorted(topics), topics, qs)["curve"].values()), 0)

    def test_rank_snapshot_writes_nothing(self):
        build("s_ro", "AA", 1, 20)
        snap = os.path.join(STUDY, "s_ro", "snap")
        before = tree_state(STUDY)
        for m in predict.METHODS:
            order, topics = evaluate.rank_snapshot(snap, m, 3)
            self.assertEqual(sorted(order), sorted(topics))
        self.assertEqual(before, tree_state(STUDY))

    def test_marks_wins_on_aa(self):
        e = build("s_aa", "AA", 1, 20)
        entries, _ = evaluate.load_manifest(manifest([e]), STUDY)
        ent = entries[0]
        g = {m: evaluate.entry_gain(ent, m, 3)["gain"] for m in ("marks", "v13")}
        self.assertGreater(g["marks"], g["v13"])
        self.assertGreater(g["marks"], 0)

    def test_gain_is_in_points_against_seeded_random(self):
        topics = {"a": {"module": 1, "notes": ["M1:1-1"]}, "b": {"module": 1, "notes": ["M1:2-2"]}}
        qs = [{"q": "A1", "marks": 3, "part": "A", "topics": ["a"]}]
        g1 = evaluate.gain(["a", "b"], topics, qs); g2 = evaluate.gain(["a", "b"], topics, qs)
        self.assertEqual(g1, g2)
        for s, v in g1["curve"].items():
            self.assertAlmostEqual(g1["gain"], sum((g1["curve"][x] - g1["random"][x]) for x in g1["curve"]) * 100 / len(g1["curve"]))


class TestChoose(unittest.TestCase):
    def test_choose_drops_methods_below_random(self):
        c = evaluate.choose({"v13": {"AA": 1, "BB": 1}, "marks": {"AA": 5, "BB": -1}, "blend": {"AA": 2, "BB": 1.5}}, {},
                            {"v13": 1, "marks": 1, "blend": 1})
        self.assertEqual(c["method"], "blend")

    def test_choose_tie_band_uses_stability(self):
        c = evaluate.choose({"v13": {"AA": 0, "BB": 0.1}, "marks": {"AA": 5, "BB": 4}, "blend": {"AA": 5.5, "BB": 5}}, {},
                            {"v13": 9, "marks": 3.0, "blend": 0.5})
        self.assertEqual(c["method"], "blend")

    def test_choose_tie_on_stability_prefers_simpler(self):
        c = evaluate.choose({"v13": {"AA": 0, "BB": 0}, "blend": {"AA": 5, "BB": 5}, "marks": {"AA": 5, "BB": 5}}, {},
                            {"v13": 1, "blend": 1.0, "marks": 1.0})
        self.assertEqual(c["method"], "marks")

    def test_rule_four_keeps_v13_when_nothing_beats_it(self):
        c = evaluate.choose({"v13": {"AA": 5, "BB": 4}, "marks": {"AA": 3, "BB": 3.9}}, {}, {"v13": 1, "marks": 1})
        self.assertEqual(c["method"], "v13"); self.assertIn("rule 4", c["reason"])

    def test_all_methods_below_random_somewhere_keeps_all_in_the_race(self):
        c = evaluate.choose({"v13": {"AA": -5, "BB": 4}, "marks": {"AA": -1, "BB": 3}}, {}, {"v13": 1, "marks": 1})
        self.assertEqual(c["method"], "marks")             # highest worst case (-1 beats -5), and it beats v13's

    def test_choose_uses_loco_gains_for_parameter_methods(self):
        per_course = {"v13": {"AA": 1, "BB": 1}, "blend": {"AA": 9, "BB": 9}}
        loco = {"blend": {"AA": {"k": 3, "gain": 2}, "BB": {"k": 3, "gain": 6}}}
        c = evaluate.choose(per_course, loco, {"v13": 1, "blend": 1}, shipped_k={"blend": 5})
        self.assertEqual(c["method"], "blend"); self.assertEqual(c["k"], 5)
        loco["blend"]["AA"]["gain"] = 0.5            # out-of-sample worst case now 0.5 < v13's 1
        self.assertEqual(evaluate.choose(per_course, loco, {"v13": 1, "blend": 1}, shipped_k={"blend": 5})["method"], "v13")


class TestPerturb(unittest.TestCase):
    def topics(self):
        return json.load(open(os.path.join(STUDY, "p_t", "snap", "topics.json")))["topics"]

    def test_perturb_deterministic_and_valid(self):
        build("p_t", "AA", 3, 20)
        a, b = self.topics(), self.topics()
        evaluate.perturb(5)(a); evaluate.perturb(5)(b)
        self.assertEqual(a, b)
        c = self.topics(); evaluate.perturb(6)(c)
        self.assertNotEqual(a, c)
        for t in a.values():
            for r in t["notes"]:
                lo, _, hi = r.split(":")[1].partition("-")
                self.assertGreaterEqual(int(hi) - int(lo) + 1, 1)
        groups = {}
        for k, t in a.items():
            m = re.match(r"(X\d+): ", t["name"])
            if m:
                groups.setdefault(m.group(1), []).append(k)
        for mod in (1, 2):
            self.assertLessEqual(sum(1 for k, t in a.items() if t["module"] == mod and not t["name"].startswith("X")), 1)
        for g in groups.values():
            self.assertLessEqual(len(g), 4)
            self.assertEqual(len({a[k]["module"] for k in g}), 1, "a shared prefix stays inside one module")
        self.assertTrue(any(len(g) >= 2 for g in groups.values()))

    def test_pages_scaled_within_range(self):
        build("p_t", "AA", 10, 10)
        a = self.topics(); evaluate.perturb(1)(a)
        for k, t in a.items():
            lo, _, hi = t["notes"][0].split(":")[1].partition("-")
            self.assertTrue(5 <= int(hi) - int(lo) + 1 <= 15)


    def test_weight_hint_scaled_when_there_are_no_pages(self):
        """Snapshots built from scanned notes carry weight_hint instead of pages: it is the notes prior's input."""
        build("p_t", "AA", 3, 20)
        a = self.topics()
        for t in a.values():
            t.pop("notes"); t["weight_hint"] = 1.0
        evaluate.perturb(2)(a)
        hints = [t["weight_hint"] for t in a.values()]
        self.assertTrue(all(0.5 <= h <= 1.5 for h in hints)); self.assertGreater(len(set(hints)), 1)


class TestReportOnlyPerturbations(unittest.TestCase):
    def snap(self, model_last=False):
        build("p_x", "AA", 3, 20, n_papers=8)
        D = os.path.join(STUDY, "p_x", "snap")
        papers = json.load(open(os.path.join(D, "papers.json")))["papers"]
        if model_last:
            papers[-1]["model"] = True
        topics = json.load(open(os.path.join(D, "topics.json")))["topics"]
        return papers, topics

    def test_drop_paper_deterministic_drops_exactly_one_non_model_paper(self):
        papers, topics = self.snap(model_last=True)
        a, b = json.loads(json.dumps(papers)), json.loads(json.dumps(papers))
        evaluate.perturb_drop_paper(3)(a, topics); evaluate.perturb_drop_paper(3)(b, topics)
        self.assertEqual(a, b)
        self.assertEqual(len(a), len(papers) - 1)
        self.assertTrue(a[-1].get("model"), "the model paper is never dropped")
        dropped = {p["id"] for p in papers} - {p["id"] for p in a}
        self.assertEqual(len(dropped), 1)
        seen = set()
        for sd in range(20):
            c = json.loads(json.dumps(papers)); evaluate.perturb_drop_paper(sd)(c, topics)
            seen |= {p["id"] for p in papers} - {p["id"] for p in c}
        self.assertGreater(len(seen), 1); self.assertNotIn("P7", seen)

    def test_tag_noise_deterministic_moves_15_percent_within_module(self):
        papers, topics = self.snap()
        a, b = json.loads(json.dumps(papers)), json.loads(json.dumps(papers))
        evaluate.perturb_tags(4)(a, topics); evaluate.perturb_tags(4)(b, topics)
        self.assertEqual(a, b)
        c = json.loads(json.dumps(papers)); evaluate.perturb_tags(5)(c, topics)
        self.assertNotEqual(a, c)
        total = changed = 0
        for p0, p1 in zip(papers, a):
            for q0, q1 in zip(p0["questions"], p1["questions"]):
                self.assertEqual(len(q0["topics"]), len(q1["topics"]))
                self.assertEqual(len(set(q1["topics"])), len(q1["topics"]))
                for t0, t1 in zip(q0["topics"], q1["topics"]):
                    total += 1
                    if t0 != t1:
                        changed += 1
                        self.assertEqual(topics[t0]["module"], topics[t1]["module"])
        self.assertEqual(changed, round(0.15 * total))

    def test_rank_snapshot_uses_mutated_papers_and_run_reports_both(self):
        papers, topics = self.snap()
        e = build("p_x", "AA", 3, 20, n_papers=8)
        entries = evaluate.load_manifest(manifest([e], "px.json"), STUDY)[0]
        base, _ = evaluate.rank_snapshot(entries[0]["snapshot"], "marks", None)
        moved, _ = evaluate.rank_snapshot(entries[0]["snapshot"], "marks", None, mutate_papers=evaluate.perturb_tags(1))
        self.assertNotEqual(base, moved)
        r = evaluate.run(entries, k_grid=(1,), n_perturb=2, methods=("marks", "v13"))
        for m in ("marks", "v13"):
            for key in ("drop_paper", "tag_noise"):
                self.assertIn("gain_sd", r["stability"][m][key])
                self.assertIn(key, r["stability"][m]["per_entry"]["p_x"])
        txt = evaluate.format_report(r, [])
        self.assertIn("drop one past paper", txt); self.assertIn("tag noise", txt)


class TestMissingSubject(unittest.TestCase):
    def test_snapshot_without_subject_json_uses_parent_folder_then_default(self):
        e = build("n_subj", "AA", 1, 20)
        snap = os.path.join(STUDY, "n_subj", "snap")
        parent = os.path.join(STUDY, "n_subj")
        shutil.move(os.path.join(snap, "subject.json"), os.path.join(parent, "subject.json"))
        before = tree_state(STUDY)
        entries, problems = evaluate.load_manifest(manifest([e]), STUDY)
        self.assertEqual(problems, []); self.assertEqual(len(entries), 1)
        order, _ = evaluate.rank_snapshot(entries[0]["snapshot"], "marks", 3)
        self.assertEqual(len(order), 12)
        os.remove(os.path.join(parent, "subject.json"))               # no config anywhere: a default one
        entries, problems = evaluate.load_manifest(manifest([e]), STUDY)
        self.assertEqual(problems, [])
        self.assertEqual(len(evaluate.rank_snapshot(entries[0]["snapshot"], "marks", 3)[0]), 12)
        self.assertFalse(os.path.exists(os.path.join(snap, "subject.json")), "never written into the study folder")


class TestRun(unittest.TestCase):
    def entries(self, extra=()):
        es = [build("r_aa", "AA", 1, 20, seed=1), build("r_bb", "BB", 20, 1, seed=2), build("r_cc", "CC", 20, 2, seed=3),
              *extra]
        return evaluate.load_manifest(manifest(es, "run.json"), STUDY)[0]

    def test_not_blind_excluded_from_choice(self):
        base = evaluate.run(self.entries(), k_grid=(1, 3), n_perturb=2)
        extra = build("r_daa", "DD", 1, 20, seed=4, blind=False)
        more = evaluate.run(self.entries([extra]), k_grid=(1, 3), n_perturb=2)
        self.assertEqual(base["choice"], more["choice"])
        self.assertEqual(base["per_course"], more["per_course"])
        self.assertEqual(base["not_blind"], {})
        self.assertIn("r_daa", more["not_blind"]); self.assertNotIn("DD", more["per_course"]["marks"])

    def test_loco_uses_other_courses(self):
        r = evaluate.run(self.entries(), k_grid=(1, 3, 8), n_perturb=1, methods=("blend",))
        pk = r["per_course_k"]["blend"]
        for held, got in r["loco"]["blend"].items():
            others = [c for c in pk[1] if c != held]
            want = max((1, 3, 8), key=lambda k: (min(pk[k][c] for c in others), -k))
            self.assertEqual(got["k"], want)
            self.assertAlmostEqual(got["gain"], pk[want][held])

    def test_result_shape(self):
        r = evaluate.run(self.entries(), k_grid=(1, 3), n_perturb=2)
        for key in ("per_entry", "per_course", "worst_case", "loco", "stability", "not_blind", "choice"):
            self.assertIn(key, r)
        self.assertEqual(set(r["per_course"]["v13"]), {"AA", "BB", "CC"})
        self.assertIn(r["choice"]["method"], predict.METHODS)
        self.assertEqual(set(r["stability"]["marks"]), {"gain_sd", "rank_shift", "drop_paper", "tag_noise", "per_entry"})
        txt = evaluate.format_report(r, [])
        self.assertIn("not blind", evaluate.format_report(dict(r, not_blind={"x": {"v13": {"curve": {}, "gain": 1.0}}}), []))
        self.assertIn("worst", txt.lower())


if __name__ == "__main__":
    unittest.main()
