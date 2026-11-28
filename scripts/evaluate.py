#!/usr/bin/env python3
"""
Evaluation harness: replay frozen forecasts with each ranking method and score them on the real paper.

  python3 evaluate.py MANIFEST [--methods v13,blend,rankavg,marks] [--json OUT.json]

MANIFEST (JSON, kept outside the repo, e.g. $KTU_STUDY_DIR/eval_manifest.json; references/eval_manifest.example.json
shows the shape) is a list of {"name", "course", "snapshot", "paper", "tags": "topics"|"strict", "blind": true}.
Paths are relative to $KTU_STUDY_DIR (default: the manifest's folder). A snapshot is a frozen predictor folder with
subject.json, topics.json and papers.json; the real paper is one JSON file as score.py reads. Entries with
"blind": false were seen while debugging: they are scored and reported separately and never enter the choice.

Every method re-ranks the snapshot in memory with the current predict.py (frozen results.json is not used; nothing is
written inside the study folders). Score: the share of the real paper's marks a student can answer at 30/40/50/60%
of the syllabus studied (by notes pages), minus the mean of 500 seeded random orders; gain = mean of the four
differences in points. The decision rule is in docs/superpowers/specs/2026-11-29-robust-ranking-design.md.
"""
import argparse, atexit, functools, json, os, random, shutil, statistics, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predict  # noqa: E402

SHARES = (0.3, 0.4, 0.5, 0.6)
K_GRID = (1, 2, 3, 5, 8)
N_RANDOM = 500
N_PERTURB = 20
PARAM_METHODS = ("blend", "rankavg")          # the methods with the global parameter k
SIMPLICITY = ("marks", "blend", "rankavg", "v13")    # tie-break order: simplest first
TIE_BAND = 2.0                                # points


def _json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ manifest
def load_manifest(path, study_dir):
    """(entries, problems). An entry with a missing or unreadable file, or tags (other than NEW_*) that are not
    topic keys of its snapshot, is reported in problems and left out."""
    entries, problems = [], []
    try:
        raw = _json(path)
        assert isinstance(raw, list)
    except (OSError, ValueError, AssertionError) as e:
        return [], [f"manifest {path}: unreadable ({type(e).__name__})"]
    for i, e in enumerate(raw):
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e.get(k) for k in ("name", "course", "snapshot", "paper")):
            problems.append(f"entry {i}: needs name, course, snapshot and paper")
            continue
        name = e["name"]
        snap, paper = (os.path.join(study_dir, e[k]) for k in ("snapshot", "paper"))
        field = e.get("tags", "topics")
        need = [os.path.join(snap, f) for f in ("topics.json", "papers.json")] + [paper]
        gone = [os.path.relpath(f, study_dir) for f in need if not os.path.isfile(f)]
        if gone:
            problems.append(f"{name}: missing file {', '.join(gone)}")
            continue
        if field not in ("topics", "strict"):
            problems.append(f"{name}: tags must be 'topics' or 'strict'")
            continue
        try:
            _json(os.path.join(snap, "papers.json"))
            topics = _json(os.path.join(snap, "topics.json"))["topics"]
            qs = _json(paper)["questions"]
            tags = {t for q in qs for t in (q.get(field) or q.get("topics", []))}
            predict.load(_workdir(snap))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as ex:
            problems.append(f"{name}: unreadable file ({type(ex).__name__})")
            continue
        except SystemExit as ex:       # predict.load exits on untagged questions
            problems.append(f"{name}: snapshot cannot be loaded by predict.py ({str(ex)[:80]})")
            continue
        unknown = sorted(t for t in tags if t not in topics and not str(t).startswith("NEW_"))
        if unknown:
            problems.append(f"{name}: tags not in topics: {', '.join(map(str, unknown))}")
            continue
        entries.append({"name": name, "course": e["course"], "snapshot": snap, "paper": paper, "tags": field,
                        "blind": e.get("blind", True) is not False})
    return entries, problems


# ------------------------------------------------------------------ ranking and scoring
@functools.lru_cache(maxsize=None)
def _workdir(snapshot):
    """Folder predict.load can read. A snapshot that kept only topics.json, papers.json and results.json (some do)
    is copied to a temporary folder with the subject.json of its parent folder, else a default 2024-scheme one;
    the study folder itself is never written."""
    if os.path.isfile(os.path.join(snapshot, "subject.json")):
        return snapshot
    tmp = tempfile.mkdtemp(prefix="ktu-eval-")
    atexit.register(shutil.rmtree, tmp, True)
    for f in ("topics.json", "papers.json"):
        shutil.copy(os.path.join(snapshot, f), tmp)
    up = os.path.join(os.path.dirname(snapshot.rstrip(os.sep)), "subject.json")
    if os.path.isfile(up):
        shutil.copy(up, tmp)
    else:
        topics = _json(os.path.join(snapshot, "topics.json"))["topics"]
        papers = _json(os.path.join(snapshot, "papers.json")).get("papers", [])
        json.dump({"code": (papers[-1].get("course") if papers else None) or "COURSE", "old_codes": [],
                   "modules": max([t.get("module") or 0 for t in topics.values()] + [4]),
                   "pattern": {"part_a": 8, "part_a_marks": 3, "part_b_marks": 9, "subq": 26}},
                  open(os.path.join(tmp, "subject.json"), "w"))
    return tmp


def _matrices(papers, topics, qs):
    keys = sorted(topics)
    idx = {k: i for i, k in enumerate(keys)}
    X = [[0.0] * len(keys) for _ in papers]; C = [[0.0] * len(keys) for _ in papers]
    for q in qs:
        for t in q["topics"]:
            X[q["paper"]][idx[t]] = 1.0; C[q["paper"]][idx[t]] += 1
    return keys, X, C


def _rebuild_qs(papers):
    return [{**q, "paper": pi, "pid": p["id"], "part": q["q"][0]} for pi, p in enumerate(papers) for q in p["questions"]]


def rank_snapshot(snapshot, method, k, mutate=None, mutate_papers=None):
    """(order, topics): the snapshot re-ranked in memory with `method` from its subject.json, topics.json and
    papers.json (the real paper is not among them). `mutate(topics)` may change the loaded topics first and
    `mutate_papers(papers, topics)` the loaded papers (the questions are rebuilt from them). Writes nothing. v13 is always the fixed 0.25 blend, whatever alpha_history the snapshot carries."""
    cfg, papers, topics, qs = predict.load(_workdir(snapshot))
    if mutate:
        mutate(topics)
    if mutate_papers:
        mutate_papers(papers, topics)
        qs = _rebuild_qs(papers)
    cfg = {key: v for key, v in cfg.items() if key not in ("rank_method", "rank_k", "alpha_history")}
    cfg["rank_method"] = method
    if method == "v13":
        cfg["alpha_history"] = 0.25
    if k is not None:
        cfg["rank_k"] = k
    _, opts = predict.resolve_method(cfg)
    modules = list(range(1, cfg.get("modules", 4) + 1))
    keys, X, C = _matrices(papers, topics, qs)
    P = len(papers)
    order, _ = predict.rank_topics(method, opts, cfg, papers, topics, qs, X, C, [p["type"] for p in papers], keys, P,
                                   modules, "regular")
    return order, topics


@functools.lru_cache(maxsize=None)
def _scoring_inputs(snapshot, paper, field):
    topics = _json(os.path.join(snapshot, "topics.json"))["topics"]
    qs = [{**q, "part": q["q"][0], "topics": q.get(field) or q.get("topics", [])} for q in _json(paper)["questions"]]
    return topics, qs


@functools.lru_cache(maxsize=None)
def _random_curve(snapshot, paper, field, shares, n_random):
    topics, qs = _scoring_inputs(snapshot, paper, field)
    eff = predict.effort_map(topics)
    keys = sorted(topics)
    rng = random.Random(0)
    return {f: statistics.mean(predict.attainable(qs, predict.covers(predict.random_share(rng, keys, eff, f)))
                               for _ in range(n_random)) for f in shares}


def gain(order, topics, paper_qs, shares=SHARES, n_random=N_RANDOM, _random=None):
    """{"curve": {share: marks share covered}, "random": {...}, "gain": mean points over the shares}. `topics` gives
    the study size of each topic; tags outside it (NEW_*) can never be covered."""
    eff = predict.effort_map({t: topics[t] for t in order if t in topics})
    curve = {f: predict.attainable(paper_qs, predict.covers(predict.take_share(order, eff, f))) for f in shares}
    if _random is None:
        rng = random.Random(0)
        keys = sorted(order)
        _random = {f: statistics.mean(predict.attainable(paper_qs, predict.covers(predict.random_share(rng, keys, eff, f)))
                                      for _ in range(n_random)) for f in shares}
    return {"curve": curve, "random": dict(_random),
            "gain": sum(curve[f] - _random[f] for f in shares) * 100 / len(shares)}


def entry_gain(entry, method, k, mutate=None):
    """Gain of `method` (with k) on one manifest entry. With `mutate`, the order comes from the perturbed topics but
    is scored with the true study sizes."""
    order, _ = rank_snapshot(entry["snapshot"], method, k, mutate)
    topics, qs = _scoring_inputs(entry["snapshot"], entry["paper"], entry["tags"])
    rnd = _random_curve(entry["snapshot"], entry["paper"], entry["tags"], SHARES, N_RANDOM)
    return gain(order, topics, qs, _random=rnd)


# ------------------------------------------------------------------ perturbation
def perturb(seed):
    """mutate(topics) for one stability trial: every topic's notes page count scaled by a factor in [0.5, 1.5]
    (never below one page; weight_hint, the prior's input where there are no pages, is scaled likewise), and topics of each module given shared "Xn: " name prefixes in groups of 2 to 4."""
    def mutate(topics):
        rng = random.Random(seed)
        for k in sorted(topics):
            f = rng.uniform(0.5, 1.5)
            new = []
            for r in topics[k].get("notes", []):
                head, _, span = r.partition(":")
                a, _, b = span.partition("-")
                n = max(1, round((int(b or a) - int(a) + 1) * f))
                new.append(f"{head}:{int(a)}-{int(a) + n - 1}")
            if new:
                topics[k]["notes"] = new
            if topics[k].get("weight_hint"):         # snapshots built from scanned notes: the hint is the prior's input
                topics[k]["weight_hint"] = float(topics[k]["weight_hint"]) * f
        n_prefix = 0
        for m in sorted({t.get("module") for t in topics.values()}, key=str):
            ks = sorted(k for k in topics if topics[k].get("module") == m)
            rng.shuffle(ks)
            i = 0
            while len(ks) - i >= 2:
                size = min(rng.choice((2, 3, 4)), len(ks) - i)
                n_prefix += 1
                for k in ks[i:i + size]:
                    topics[k]["name"] = f"X{n_prefix}: {topics[k].get('name', k)}"
                i += size
    return mutate


def perturb_drop_paper(seed):
    """mutate_papers(papers, topics) for one stability trial: one random non-model past paper is removed from the
    snapshot before ranking (nothing is dropped when there is no other paper to keep)."""
    def mutate(papers, topics):
        rng = random.Random(seed)
        cand = [i for i, p in enumerate(papers) if not p.get("model")]
        if len(papers) > 1 and cand:
            del papers[rng.choice(cand)]
    return mutate


TAG_NOISE = 0.15


def perturb_tags(seed, share=TAG_NOISE):
    """mutate_papers(papers, topics) for one stability trial: `share` of all question tags are moved to another
    topic of the same module (a tag whose module has no other free topic stays)."""
    def mutate(papers, topics):
        rng = random.Random(seed)
        slots = [(q, i) for p in papers for q in p["questions"] for i in range(len(q.get("topics", [])))]
        by_mod = {}
        for k in sorted(topics):
            by_mod.setdefault(topics[k].get("module"), []).append(k)
        for q, i in rng.sample(slots, round(share * len(slots))):
            t = q["topics"][i]
            if t not in topics:
                continue
            free = [x for x in by_mod[topics[t].get("module")] if x != t and x not in q["topics"]]
            if free:
                q["topics"][i] = rng.choice(free)
    return mutate


def _rank_shift(a, b):
    pos = {t: i for i, t in enumerate(b)}
    return statistics.mean(abs(i - pos[t]) for i, t in enumerate(a))


# ------------------------------------------------------------------ decision
def choose(per_course, loco, stability, shipped_k=None):
    """The spec's decision rule. per_course {method: {course: gain}}; loco {method: {course: {"k", "gain"}}} for the
    methods with a parameter (their out-of-sample gains replace per_course); stability {method: gain sd}."""
    eff = {m: ({c: v["gain"] for c, v in loco[m].items()} if loco.get(m) else dict(g)) for m, g in per_course.items()}
    worst = {m: min(g.values()) for m, g in eff.items() if g}
    clean = [m for m in worst if all(v > 0 for v in eff[m].values())]
    pool = clean or list(worst)
    best = max(worst[m] for m in pool)
    near = [m for m in pool if worst[m] >= best - TIE_BAND]
    rank = lambda m: SIMPLICITY.index(m) if m in SIMPLICITY else len(SIMPLICITY)
    pick = min(near, key=lambda m: (round(stability.get(m, 0.0), 3), rank(m)))
    reason = (f"highest worst case over courses ({worst[pick]:+.1f} points)" if len(near) == 1 else
              f"{len(near)} methods within {TIE_BAND:g} points on the worst case; lowest stability sd, then simplest")
    if "v13" in worst and not any(worst[m] > worst["v13"] for m in worst):
        pick, reason = "v13", "rule 4: no method beats v13's worst case; ship only the common changes"
    return {"method": pick, "k": (shipped_k or {}).get(pick), "reason": reason, "worst": worst}


# ------------------------------------------------------------------ the bake-off
def run(entries, methods=predict.METHODS, k_grid=K_GRID, n_perturb=N_PERTURB):
    blind = [e for e in entries if e["blind"]]
    courses = sorted({e["course"] for e in blind})
    variants = [(m, k) for m in methods for k in (k_grid if m in PARAM_METHODS else (None,))]
    label = lambda m, k: m if k is None else f"{m}@{k:g}"
    per_entry = {e["name"]: {label(m, k): entry_gain(e, m, k) for m, k in variants} for e in blind}
    per_course_k = {}
    for m in methods:
        per_course_k[m] = {}
        for k in (k_grid if m in PARAM_METHODS else (None,)):
            per_course_k[m][k] = {c: statistics.mean(per_entry[e["name"]][label(m, k)]["gain"] for e in blind if e["course"] == c)
                                  for c in courses}
    shipped_k = {m: max(k_grid, key=lambda k: (min(per_entry[e["name"]][label(m, k)]["gain"] for e in blind), -k))
                 for m in methods if m in PARAM_METHODS and blind}
    per_course = {m: per_course_k[m][shipped_k.get(m)] for m in methods if blind}
    loco = {}
    for m in methods:
        if m in PARAM_METHODS and len(courses) >= 2:
            loco[m] = {}
            for held in courses:
                others = [c for c in courses if c != held]
                k = max(k_grid, key=lambda k: (min(per_course_k[m][k][c] for c in others), -k))
                loco[m][held] = {"k": k, "gain": per_course_k[m][k][held]}
    worst_case = {}
    for m in methods:
        k = shipped_k.get(m)
        worst_case[m] = {"entries": min((per_entry[e["name"]][label(m, k)]["gain"] for e in blind), default=None),
                         "courses": min(per_course[m].values(), default=None) if blind else None}
        if m in loco:
            worst_case[m]["loco"] = min(v["gain"] for v in loco[m].values())
    stability = {}
    for m in methods:
        k = shipped_k.get(m)
        per = {}
        for e in blind:
            base, _ = rank_snapshot(e["snapshot"], m, k)
            rnd = _random_curve(e["snapshot"], e["paper"], e["tags"], SHARES, N_RANDOM)
            topics, qs = _scoring_inputs(e["snapshot"], e["paper"], e["tags"])
            gains, shifts = [], []
            for s in range(n_perturb):
                order, _ = rank_snapshot(e["snapshot"], m, k, perturb(s))
                gains.append(gain(order, topics, qs, _random=rnd)["gain"])
                shifts.append(_rank_shift(order, base))
            per[e["name"]] = {"gain_sd": statistics.pstdev(gains) if gains else 0.0,
                              "rank_shift": statistics.mean(shifts) if shifts else 0.0}
            for key, fn in (("drop_paper", perturb_drop_paper), ("tag_noise", perturb_tags)):
                gs = [gain(rank_snapshot(e["snapshot"], m, k, mutate_papers=fn(s))[0], topics, qs, _random=rnd)["gain"]
                      for s in range(n_perturb)]
                per[e["name"]][key] = {"gain_sd": statistics.pstdev(gs) if gs else 0.0}
        stability[m] = {"gain_sd": statistics.mean(v["gain_sd"] for v in per.values()) if per else 0.0,
                        "rank_shift": statistics.mean(v["rank_shift"] for v in per.values()) if per else 0.0,
                        **{key: {"gain_sd": statistics.mean(v[key]["gain_sd"] for v in per.values()) if per else 0.0}
                           for key in ("drop_paper", "tag_noise")},
                        "per_entry": per}
    not_blind = {}
    for e in entries:
        if not e["blind"]:
            not_blind[e["name"]] = {m: entry_gain(e, m, shipped_k.get(m)) for m in methods}
    choice = choose(per_course, loco, {m: stability[m]["gain_sd"] for m in methods}, shipped_k) if blind else None
    return {"per_entry": per_entry, "per_course": per_course, "per_course_k": per_course_k, "shipped_k": shipped_k,
            "worst_case": worst_case, "loco": loco, "stability": stability, "not_blind": not_blind, "choice": choice}


# ------------------------------------------------------------------ output
def format_report(r, problems):
    L = []
    if problems:
        L += ["Manifest problems (entries skipped):"] + [f"  - {p}" for p in problems] + [""]
    pct = lambda f: f"{round(f * 100)}%"
    def rows(title, table):
        L.append(title)
        L.append("| entry | method | " + " | ".join(pct(f) for f in SHARES) + " | mean gain (pts) |")
        L.append("|---|---|" + "---|" * (len(SHARES) + 1))
        for name, by in table.items():
            for lab, g in by.items():
                cells = " | ".join(f"{g['curve'][f] * 100:.0f} vs {g['random'][f] * 100:.0f}" if f in g["curve"] else "-" for f in SHARES)
                L.append(f"| {name} | {lab} | {cells} | {g['gain']:+.1f} |")
        L.append("")
    rows("Per entry (marks covered vs random, %; gain = mean of the differences):", r["per_entry"])
    L.append("Per course, mean gain in points (blend/rankavg at the shipped k):")
    for m, by in r["per_course"].items():
        L.append(f"  {m}" + (f" (k={r['shipped_k'][m]:g})" if m in r["shipped_k"] else "") + ": " +
                 ", ".join(f"{c} {v:+.1f}" for c, v in by.items()))
    L += ["", "Worst case (points): entries / courses / leave-one-course-out"]
    for m, w in r["worst_case"].items():
        f = lambda v: "n/a" if v is None else f"{v:+.1f}"
        L.append(f"  {m}: {f(w['entries'])} / {f(w['courses'])} / {f(w.get('loco'))}")
    if r["loco"]:
        L += ["", "Leave-one-course-out (k chosen on the other courses, gain on the held-out course):"]
        for m, by in r["loco"].items():
            L.append(f"  {m}: " + ", ".join(f"{c} k={v['k']:g} {v['gain']:+.1f}" for c, v in by.items()))
    L += ["", "Stability under perturbed notes pages and topic-name prefixes (sd of gain in points / mean rank-position change).",
          "This is the perturbation the decision rule uses; marks ignores names and uses notes only for ties, so it is",
          "insensitive to it by construction:"]
    for m, s in r["stability"].items():
        L.append(f"  {m}: {s['gain_sd']:.2f} / {s['rank_shift']:.2f}")
    L += ["", "Stability, report only (not used in the choice), sd of gain in points:",
          "  method: drop one past paper / tag noise (15% of tags moved within the module)"]
    for m, s in r["stability"].items():
        if "drop_paper" in s:
            L.append(f"  {m}: {s['drop_paper']['gain_sd']:.2f} / {s['tag_noise']['gain_sd']:.2f}")
    if r["not_blind"]:
        L += ["", "NOT BLIND (seen while debugging; reported only, never used in the choice):"]
        for name, by in r["not_blind"].items():
            L.append(f"  {name} (not blind): " + ", ".join(f"{m} {g['gain']:+.1f}" for m, g in by.items()))
    if r["choice"]:
        c = r["choice"]
        L += ["", f"Choice: {c['method']}" + (f" with k={c['k']:g}" if c.get("k") else "") + f" ({c['reason']})"]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--methods", default=",".join(predict.METHODS))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    methods = tuple(m for m in a.methods.split(",") if m)
    bad = [m for m in methods if m not in predict.METHODS]
    if bad:
        sys.exit(f"unknown method(s) {', '.join(bad)}; allowed: {', '.join(predict.METHODS)}")
    study = os.environ.get("KTU_STUDY_DIR") or os.path.dirname(os.path.abspath(a.manifest))
    entries, problems = load_manifest(a.manifest, study)
    if not entries:
        sys.exit("no usable manifest entries\n" + "\n".join(problems))
    r = run(entries, methods)
    print(format_report(r, problems))
    if a.json:
        json.dump({"problems": problems, **{k: v for k, v in r.items() if k != "per_course_k"},
                   "per_course_k": {m: {str(k): v for k, v in d.items()} for m, d in r["per_course_k"].items()}},
                  open(a.json, "w", encoding="utf-8"), indent=1, default=str)


if __name__ == "__main__":
    main()
