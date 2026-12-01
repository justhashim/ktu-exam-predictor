#!/usr/bin/env python3
"""
Score a real exam paper against a forecast that was frozen BEFORE the paper was seen.

  python3 score.py SNAPSHOT_DIR PAPER.json [--tags topics|strict]
  python3 score.py SNAPSHOT_DIR PAPER.json --practice

SNAPSHOT_DIR holds the frozen topics.json and results.json (e.g. <subject>/predictor/blind_auto/, a copy made
right after `ktu.py predict`). PAPER.json is one paper: {"questions": [{"q": "A1", "marks": 3, "topics": [...],
"strict": [...]}]}, hand-tagged against the snapshot's topic keys. Tags not in the snapshot (e.g. NEW_ARM for
content no past paper had) can never be covered, which is the point: they measure what the forecast missed.

Prints, per share of the syllabus studied (by study size, as in predict.py): marks covered by the forecast's
module-balanced order, by random topic choice, and the ceiling (studying every topic in the snapshot).
With --practice, each actual question must have a hand-judged "practice_matches" list of source IDs from
the frozen practice sets, empty if no prompt prepares the full requested method and depth.
Add --review to include the Part A review and worked drills in separate rows.
"""
import json, os, random, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predict  # noqa: E402

SHARES = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]


def score(snap, paper, field="topics"):
    topics = json.load(open(os.path.join(snap, "topics.json"), encoding="utf-8"))["topics"]
    res = json.load(open(os.path.join(snap, "results.json"), encoding="utf-8"))
    order = [t["key"] for t in res["topics"]]
    eff = predict.effort_map({k: v for k, v in topics.items() if k in order})
    qs = [{**q, "part": q["q"][0], "topics": q.get(field) or q.get("topics", [])} for q in paper["questions"]]
    total = sum(q["marks"] for q in qs)
    unseen = sorted({t for q in qs for t in q["topics"] if t not in topics})
    rng = random.Random(0)
    rows = []
    for f in SHARES:
        top = predict.take_share(order, eff, f)
        rnd = statistics.mean(predict.attainable(qs, predict.covers(predict.random_share(rng, order, eff, f)))
                              for _ in range(500))
        rows.append((f, predict.attainable(qs, predict.covers(top)), rnd))
    lost = {}
    for q in qs:
        for t in q["topics"]:
            if t not in topics:
                lost[t] = lost.get(t, 0) + q["marks"]
    return {"rows": rows, "unseen": unseen, "lost_marks": lost, "total": total,
            "ranks": {q["q"]: [order.index(t) + 1 if t in order else None for t in q["topics"]] for q in qs},
             "n_topics": len(order)}


def practice_score(practice, paper, include_review=False):
    """Score reviewed matches separately for each set and for the union; never infer from topic tags."""
    sets = {}
    for practice_set in practice["sets"]:
        sets[f"Set {practice_set['number']}"] = {
            q["id"] for module in practice_set["modules"]
            for option in [module["part_a"]] + module["part_b"] for q in option
        }
    all_ids = set().union(*sets.values())
    sets["All sets"] = all_ids
    if include_review:
        review = {q["id"] for key in ("part_a_review", "worked_review", "answer_checks")
                  for items in practice.get(key, {}).values() for q in items}
        sets["Review drills"] = review
        all_ids = sets["Sets + review"] = all_ids | review
    questions = []
    for q in paper["questions"]:
        matches = q.get("practice_matches")
        if not isinstance(matches, list) or any(not isinstance(match, str) or match not in all_ids for match in matches):
            raise ValueError(f"{q['q']}: supply a reviewed practice_matches list using IDs from these sets")
        questions.append({**q, "part": q["q"][0], "matches": set(matches)})

    def marks(ids):
        compulsory = sum(q["marks"] for q in questions if q["part"] == "A" and q["matches"] & ids)
        options = {}
        for q in questions:
            if q["part"] == "B":
                n = int(re.match(r"B(\d+)", q["q"])[1])
                options[n] = options.get(n, 0) + (q["marks"] if q["matches"] & ids else 0)
        pairs = predict.b_pairs(questions)
        modules = [max(options.get(left, 0), options.get(right, 0)) for left, right in pairs]
        return {"part_a": compulsory, "modules": modules, "total": compulsory + sum(modules)}

    return {name: marks(ids) for name, ids in sets.items()}


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    field = a[a.index("--tags") + 1] if "--tags" in a else "topics"
    paper = json.load(open(a[1], encoding="utf-8"))
    if "--practice" in a:
        practice = json.load(open(os.path.join(a[0], "results.json"), encoding="utf-8")).get("practice")
        if not practice:
            sys.exit("This snapshot has no practice sets from v1.7 or later.")
        try:
            rows = practice_score(practice, paper, include_review="--review" in a)
        except ValueError as e:
            sys.exit(str(e))
        print("| Practice material | Part A | Part B by module | Total |")
        print("|---|---:|---|---:|")
        for name, row in rows.items():
            modules = ", ".join(map(str, row["modules"]))
            print(f"| {name} | {row['part_a']} | {modules} | {row['total']} |")
        return
    o = score(a[0], paper, field)
    print(f"{paper.get('label', a[1])}: {o['total']} marks offered (choices included), tags = {field}, "
          f"forecast of {o['n_topics']} topics; coverage = share of the marks a student can answer")
    print("| Syllabus studied | forecast | random |")
    print("|---|---|---|")
    for f, c, r in o["rows"]:
        print(f"| {f:.0%} | {c:.0%} | {r:.0%} |")
    if o["lost_marks"]:
        print("Marks on content the forecast never listed:",
              ", ".join(f"{t} {m}" for t, m in sorted(o["lost_marks"].items(), key=lambda x: -x[1])))
    print("Rank of each question's topics:", "  ".join(f"{q}:{r}" for q, r in o["ranks"].items()))


if __name__ == "__main__":
    main()
