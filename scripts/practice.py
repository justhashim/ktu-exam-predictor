"""Assemble source-backed practice sets without changing the topic ranking."""

import json
import os
import re
from collections import defaultdict
from itertools import combinations

import safety


CALCULATE = re.compile(r"\b(?:calculat\w*|comput\w*|estimat\w*|evalua(?:te|ting)|find|solve|count|determine|how many)\b", re.I)
DERIVE = re.compile(r"\b(?:derive|prove|show that|verify|deduce)\b", re.I)
PERFORM = re.compile(r"\b(?:apply|perform|trace|construct|design|implement|run|build|draw|"
                     r"do .*? (?:step|iterations?)|write (?:an? |the )?(?:(?:assembly|ARM|C|embedded C) )?"
                     r"(?:program|ALP|code))\b", re.I)
DECIDE = re.compile(r"\b(?:diagnos\w*|recommend\w*|choose|select|classify|predict|justify|identify)\b", re.I)
CASE = re.compile(r"\b(?:given|suppose|assume|consider|scenario|dataset|data set|samples?|following|"
                  r"model (?:has|exhibits)|with .*? (?:error|accuracy))\b|\d", re.I)
DEPENDENT = re.compile(r"\b(?:above|previous part|preceding part|part\s*\([a-z]\)|from part [a-z]\b|"
                       r"same (?:data|example|model) as|using (?:your|the previous) (?:answer|result))\b", re.I)
UNCLEAR = re.compile(r"\b(?:illegible|not legible|not shown|unreadable|lost in print|partly obscured|"
                     r"figure omitted|table missing)\b|\ufffd|\b\d+\?", re.I)
MARK = re.compile(r"\s+\((\d{1,2})(?:\s*marks?)?\)(?=\s*(?:\[[^\[\]]*\])?\s*$)", re.I)
PREFIX = re.compile(r"^\s*\(?[a-z]\)\s+", re.I)
DETAIL = re.compile(r"\b(?:each|every|both|iterations?|step.by.step|justify|verify|round|"
                    r"compare|explain why|show (?:the|your))\b", re.I)


def load_sources(directory, code, topics):
    """Load manually verified, target-tagged exercises separately from university papers."""
    path = os.path.join(directory, "practice-sources", "questions.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise ValueError(f"{path}: expected a sources list")
    verified, ids = [], set()
    for source in data["sources"]:
        if not isinstance(source, dict):
            raise ValueError(f"{path}: each practice source must be an object")
        if source.get("verified") is not True:
            continue
        sid, course, kind = (source.get(k) for k in ("id", "course", "kind"))
        if (not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or sid in ids
                or not isinstance(course, str) or not re.fullmatch(r"[A-Z]{2,6}\d{3}", course)
                or kind not in ("internal", "sibling") or (course == code) != (kind == "internal")
                or not isinstance(source.get("label"), str) or not source["label"].strip()
                or not isinstance(source.get("questions"), list)):
            raise ValueError(f"{path}: invalid or duplicate verified practice source {sid!r}")
        seen = set()
        for question in source["questions"]:
            if not isinstance(question, dict):
                raise ValueError(f"{path}: invalid exercise in {sid}")
            qid = question.get("q", "")
            keys = question.get("topics")
            if (not isinstance(qid, str) or not re.fullmatch(r"[AB]\d+[a-z]{0,3}", qid) or qid in seen
                    or not isinstance(keys, list) or not keys
                    or any(not isinstance(key, str) or key not in topics for key in keys)
                    or len({topics[key]["module"] for key in keys}) != 1 or not topics[keys[0]]["module"]
                    or type(question.get("marks")) is not int or question["marks"] <= 0
                    or not isinstance(question.get("text"), str) or not question["text"].strip()
                    or not isinstance(question.get("method"), str) or not question["method"].strip()
                    or type(question.get("standalone", True)) is not bool
                    or not isinstance(question.get("answer_check", ""), str)):
                raise ValueError(f"{path}: invalid or duplicate exercise {sid}:{qid}")
            seen.add(qid)
        ids.add(sid)
        verified.append({**source, "id": f"practice-{sid}", "label": safety.scrub(source["label"])})
    return verified


def task(text):
    """A prompt-style hint, never a test of whether two problems are equivalent."""
    if DERIVE.search(text):
        return "derive or verify"
    if CALCULATE.search(text) and CASE.search(text):
        return "calculate"
    if PERFORM.search(text):
        return "apply or construct"
    if DECIDE.search(text) and CASE.search(text):
        return "diagnose or decide"
    return "explain or recall"


def _candidate(q, paper, modules, ranks, code):
    keys = q.get("topics", [])
    if not keys or any(key not in modules for key in keys) or q.get("checked") is False:
        return None
    marks = q.get("marks")
    if type(marks) is not int or marks <= 0:
        return None
    text = safety.scrub(q.get("text", "")).strip()
    if not text or safety.WITHHELD in text or UNCLEAR.search(text):
        return None
    printed = MARK.search(text) if "\n" not in text else None
    if printed and int(printed[1]) != marks:
        return None
    if printed:
        text = (text[:printed.start()] + text[printed.end():]).strip()
    text = PREFIX.sub("", text)
    if not text:
        return None
    style = task(text)
    key = min(keys, key=ranks.__getitem__)
    source = paper.get("kind") or (
        ("model" if paper.get("model") else "current exam") if paper["course"] == code else "predecessor")
    method = safety.scrub(q.get("method", ""))
    return {"id": f"{paper['id']}:{q['q']}", "part": q["q"][0], "text": text, "marks": marks, "topic": key,
            "module": modules[key], "task": style, "source": source,
            "method": method if method != safety.WITHHELD else "", "session": paper["label"],
            "standalone": q.get("standalone", True) and not DEPENDENT.search(text)}


def _signature(q):
    return " ".join(q["text"].casefold().split())


def _skills(option):
    return {(q["topic"], q["method"].strip().rstrip(".").casefold() or q["task"]) for q in option}


def _select(options, count, used, skills, application, ranks, require_new=False, drill=False, short_marks=None,
            spread=False):
    chosen = []
    for _ in range(count):
        def priority(option):
            applied = sum(q["marks"] for q in option if q["task"] != "explain or recall")
            current = sum(q["marks"] for q in option if q["source"] in ("model", "current exam", "internal"))
            depth = sum(len(DETAIL.findall(q["text"])) for q in option)
            intact = len({q["id"].rstrip("abcdefghijklmnopqrstuvwxyz") for q in option}) == 1
            new_skills = _skills(option) - skills
            skill_count = len(new_skills)
            breadth = len({topic for topic, _ in new_skills} - {topic for topic, _ in skills})
            rank = -min(ranks[q["topic"]] for q in option)
            if drill:
                return breadth if spread else 0, skill_count, depth > 0, applied, depth, current, rank
            if short_marks is not None:
                uses_part_a = any(q["part"] == "A" for q in option)
                return (skill_count > 0, not uses_part_a, max(q["marks"] for q in option) > short_marks,
                        breadth, intact, skill_count, current, applied, depth, rank)
            if spread:
                return breadth, skill_count, bool(applied) if application else False, current, applied, depth, rank
            return skill_count, bool(applied) if application else False, current, intact, applied, depth, rank

        best = max((option for option in options if not used.intersection(map(_signature, option))
                    and (not require_new or _skills(option) - skills)), key=priority, default=None)
        if best is None:
            break
        chosen.append(best)
        used.update(map(_signature, best))
        skills.update(_skills(best))
    return chosen


def _part_b_choices(options, short_options, count_a, short_marks, used, skills, application, ranks):
    """Prefer two disjoint complete options over a top pick that leaves no viable backup."""
    available = [option for option in options if not used.intersection(map(_signature, option))]
    signatures = [(set(map(_signature, option)), _skills(option)) for option in available]
    short_texts = {_signature(option[0]) for option in short_options} - used
    short_target = min(count_a, len(short_texts))

    def can_pair(texts, methods, other, other_methods, reserve_a):
        return (texts.isdisjoint(other) and bool(other_methods - methods - skills)
                and (not reserve_a or len(short_texts - texts - other) >= short_target))

    first_choices = []
    for reserve_a in (True, False):
        first_choices = [option for option, (texts, methods) in zip(available, signatures)
                         if any(can_pair(texts, methods, other, other_methods, reserve_a)
                                for other, other_methods in signatures)]
        if first_choices:
            break
    primary = _select(first_choices or available, 1, used, skills, application, ranks, short_marks=short_marks)
    backups = [option for option, (texts, _) in zip(available, signatures)
               if not reserve_a or len(short_texts - used - texts) >= short_target]
    backup = _select(backups, 1, used, skills, application, ranks, require_new=True, short_marks=short_marks)
    return primary + backup


def build(cfg, papers, qs, topics, order, practice_sources=()):
    """Use original marks; preserve intact options and pair only independent subparts of the right size."""
    pattern = cfg["pattern"]
    module_count = cfg.get("modules", 4)
    part_a, short, long = (pattern[k] for k in ("part_a", "part_a_marks", "part_b_marks"))
    ranks = {key: i for i, key in enumerate(order)}
    modules = {key: topics[key]["module"] for key in ranks}
    short_options, long_options, drills = defaultdict(list), defaultdict(list), defaultdict(list)
    groups = defaultdict(list)
    fragments, incomplete = defaultdict(list), defaultdict(list)
    has_current_exam = False
    supplemental = [{**q, "paper": i} for i, paper in enumerate(practice_sources, len(papers))
                    for q in paper["questions"]]
    papers = [*papers, *practice_sources]
    for q in [*qs, *supplemental]:
        paper = papers[q["paper"]]
        match = re.fullmatch(r"([AB])(\d+)([a-z]{0,3})", q["q"])
        if not match:
            continue
        part, number, suffix = match.groups()
        paper_ok = str(paper.get("extract_status", "ok")).startswith("ok")
        if not paper_ok and q.get("checked") is not True:
            if part == "B":
                groups[q["paper"], int(number)].append((suffix, None))
            continue
        candidate = _candidate(q, paper, modules, ranks, cfg["code"])
        if part == "B":
            groups[q["paper"], int(number)].append((suffix, candidate))
        if candidate is None:
            continue
        has_current_exam |= candidate["source"] == "current exam"
        module = candidate["module"]
        drills[module].append(candidate)
        supplemental_source = candidate["source"] in ("internal", "sibling")
        if (part == "A" or supplemental_source) and candidate["marks"] == short and candidate["standalone"]:
            short_options[module].append([candidate])
        if part == "A" and supplemental_source and candidate["standalone"] and candidate["marks"] < long:
            fragments[module].append(candidate)

    for (paper_index, number), entries in groups.items():
        suffixes = sorted(suffix for suffix, _ in entries)
        paper = papers[paper_index]
        if not paper.get("kind") and suffixes != ([""] if suffixes == [""] else [chr(97 + i) for i in range(len(entries))]):
            continue
        group = [candidate for _, candidate in sorted(entries) if candidate is not None]
        if not group:
            continue
        own_course = paper["course"] == cfg["code"] and not paper.get("kind")
        slot_module = (number - part_a - 1) // 2 + 1
        module = slot_module if own_course else group[0]["module"]
        total = sum(q["marks"] for q in group)
        if 1 <= module <= module_count and (own_course or all(q["module"] == module for q in group)):
            if len(group) == len(entries) and total == long:
                long_options[module].append(group)
            elif own_course and len(group) > 1 and total < long and all(q["standalone"] for q in group):
                incomplete[module].append(group)
        for q in group:
            if not q["standalone"]:
                continue
            target = slot_module if own_course and 1 <= slot_module <= module_count else q["module"]
            if q["marks"] < long:
                fragments[target].append(q)
            elif q["marks"] == long and len(entries) > 1:
                # Some older 14-mark options contain a self-contained 9-mark exercise.
                long_options[target].append([q])

    for module, candidates in fragments.items():
        for first, second in combinations(candidates, 2):
            if (first["marks"] + second["marks"] == long and len(_skills([first, second])) == 2
                    and (practice_sources or first["topic"] != second["topic"])
                    and _signature(first) != _signature(second)):
                long_options[module].append([first, second])
        if practice_sources and 3 * short == long:
            for option in combinations((q for q in candidates if q["marks"] == short), 3):
                if len(_skills(option)) == 3 and len(set(map(_signature, option))) == 3:
                    long_options[module].append(list(option))
        for group in incomplete[module]:
            remaining = long - sum(q["marks"] for q in group)
            signatures = {_signature(q) for q in group}
            for q in candidates:
                if q["marks"] == remaining and _signature(q) not in signatures:
                    long_options[module].append([*group, q])

    used, skills, sets = set(), set(), []
    application = long in (6, 9) and module_count == 4
    for index in range(2):
        sections = []
        for module in range(1, module_count + 1):
            count_a = part_a // module_count + (module <= part_a % module_count)
            if practice_sources and index == 0:
                long_picks = _part_b_choices(long_options[module], short_options[module], count_a, short,
                                             used, skills, application, ranks)
                short_picks = _select(short_options[module], count_a, used, set(), application, ranks, spread=True)
            else:
                short_picks = _select(short_options[module], count_a, used, set(), application, ranks)
                long_picks = _select(long_options[module], 2, used, skills, application, ranks, require_new=index == 1)
            sections.append({"module": module, "part_a": [option[0] for option in short_picks],
                             "part_a_expected": count_a, "part_b": long_picks})
        complete = all(len(m["part_a"]) == m["part_a_expected"] and len(m["part_b"]) == 2 for m in sections)
        if index == 0 or complete:
            sets.append({"number": index + 1, "modules": sections, "complete": complete})

    # Supplement the set with substantial worked variants, even at older-scheme mark values.
    set_texts = {_signature(q) for paper in sets for module in paper["modules"]
                 for option in [module["part_a"]] + module["part_b"] for q in option}
    short_review, worked_review = {}, {}
    review_count = 6 if practice_sources else 4
    for module in range(1, module_count + 1):
        short_review[str(module)] = [
            option[0] for option in _select(short_options[module], review_count, set(), set(), application, ranks,
                                            require_new=True, spread=bool(practice_sources))
        ]
        if len(short_review[str(module)]) < review_count:
            reviewed_topics = {q["topic"] for q in short_review[str(module)]}
            fallback_short = [
                [q] for q in drills[module]
                if q["part"] == "B" and q["marks"] <= short + 1 and q["standalone"]
                and q["topic"] not in reviewed_topics
            ]
            extra = _select(
                fallback_short,
                review_count - len(short_review[str(module)]),
                {_signature(q) for q in short_review[str(module)]},
                _skills(short_review[str(module)]),
                application, ranks, require_new=True, spread=True,
            )
            short_review[str(module)].extend(option[0] for option in extra)
        worked = [[q] for q in drills[module] if (q["task"] != "explain or recall" or q["method"]) and q["standalone"]]
        worked_review[str(module)] = [
            option[0] for option in _select(worked, review_count, set_texts.copy(), set(), application, ranks,
                                            require_new=True, drill=True, spread=bool(practice_sources))
        ]
    selected = {q["id"]: q for paper in sets for module in paper["modules"]
                for option in [module["part_a"]] + module["part_b"] for q in option}
    selected.update((q["id"], q) for review in (short_review, worked_review) for items in review.values() for q in items)
    checks = defaultdict(list)
    for q in [*qs, *supplemental]:
        qid = f"{papers[q['paper']]['id']}:{q['q']}"
        check = safety.scrub(q.get("answer_check", "")).strip()
        if qid in selected and check and check != safety.WITHHELD:
            item = selected[qid]
            checks[str(item["module"])].append({"id": f"check-{qid}", "question_id": qid,
                                                "method": item["method"] or item["task"], "text": check})
    covered_topics = {q["topic"] for q in selected.values()}
    uncovered_topics = {
        str(m): [
            {"key": key, "name": topics[key].get("name", key)}
            for key in order
            if topics[key].get("module") == m and key != "OFF_SYLLABUS" and key not in covered_topics
        ]
        for m in range(1, module_count + 1)
    }
    return {"basis": "same-course practice" if has_current_exam else "syllabus-led practice",
            "sets": sets, "part_a_review": short_review, "worked_review": worked_review,
            "answer_checks": dict(checks), "uncovered_topics": uncovered_topics,
            "supplemental_sources": [{k: source[k] for k in ("id", "course", "label", "kind")}
                                     for source in practice_sources]}
