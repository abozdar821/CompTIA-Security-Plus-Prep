#!/usr/bin/env python3
"""Validate the question bank, flashcards, acronyms and study guide embedded in index.html.

Usage: python3 tools/validate.py [path/to/index.html]
Exits non-zero if any check fails, so it can run in CI.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

WORDS = {"two": 2, "three": 3, "four": 4}


def load_blob(html: str, blob_id: str):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % blob_id, html, re.S)
    if not m:
        raise SystemExit(f"missing <script id={blob_id}> block")
    return json.loads(m.group(1))


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "index.html")
    html = path.read_text(encoding="utf-8")
    bank, guide = load_blob(html, "bank-data"), load_blob(html, "guide-data")
    qs, cards, acr = bank["questions"], bank["flashcards"], bank["acronyms"]
    errors = []

    for k, v in Counter(q["id"] for q in qs).items():
        if v > 1:
            errors.append(f"duplicate question id {k}")
    for k, v in Counter(c["id"] for c in cards).items():
        if v > 1:
            errors.append(f"duplicate flashcard id {k}")
    for k, v in Counter(a["id"] for a in acr).items():
        if v > 1:
            errors.append(f"duplicate acronym id {k}")

    for q in qs:
        qid, t = q["id"], q["type"]
        if q.get("v8") is None and q.get("v7") is None:
            errors.append(f"{qid}: in neither exam version")
        for key in ("v8", "v7"):
            if q.get(key) not in (None, 1, 2, 3, 4, 5):
                errors.append(f"{qid}: bad {key} domain {q.get(key)!r}")
        if not re.fullmatch(r"[1-5]\.\d+", q.get("obj", "")):
            errors.append(f"{qid}: bad objective {q.get('obj')!r}")
        if not q.get("stem") or not q.get("explain"):
            errors.append(f"{qid}: missing stem or explanation")
        if t in ("mc", "multi"):
            n = len(q["options"])
            ans = q["answer"] if isinstance(q["answer"], list) else [q["answer"]]
            if t == "mc" and not isinstance(q["answer"], int):
                errors.append(f"{qid}: mc answer must be one index")
            if any(not (0 <= a < n) for a in ans):
                errors.append(f"{qid}: answer index out of range")
            if len(q.get("why", [])) != n:
                errors.append(f"{qid}: needs one 'why' per option ({len(q.get('why', []))} vs {n})")
            if len({o.lower() for o in q["options"]}) != n:
                errors.append(f"{qid}: duplicate options")
            m = re.search(r"\(Choose (\w+)\.\)", q["stem"])
            if t == "multi":
                want = WORDS.get(m.group(1).lower()) if m else None
                if want != len(ans):
                    errors.append(f"{qid}: '(Choose N.)' does not match {len(ans)} answers")
            elif m:
                errors.append(f"{qid}: single-answer question says '(Choose ...)'")
        elif t == "match":
            used = {i["answer"] for i in q["items"]}
            missing = used - set(q["choices"])
            if missing:
                errors.append(f"{qid}: answers not in choices: {sorted(missing)}")
            if "exactly once" in q["stem"] and (len(used) != len(q["items"]) or set(q["choices"]) - used):
                errors.append(f"{qid}: says 'exactly once' but choices are reused or unused")
        elif t == "order":
            if len(q["items"]) < 3:
                errors.append(f"{qid}: order question needs at least 3 items")
        else:
            errors.append(f"{qid}: unknown type {t!r}")

    for c in cards:
        if not c.get("front") or not c.get("back"):
            errors.append(f"{c['id']}: empty flashcard side")
    for a in acr:
        if not set(a.get("v", [])) <= {"v7", "v8"} or not a.get("v"):
            errors.append(f"acronym {a['a']}: bad version list {a.get('v')}")

    for s in guide["sections"]:
        for sub in s.get("subs", []):
            if f'id="{sub["id"]}"' not in s["html"]:
                errors.append(f"guide {s['key']}: sub-heading id {sub['id']} not found")
        for v in re.findall(r'data-ver="([^"]*)"', s["html"]):
            if v not in ("v7", "v8"):
                errors.append(f"guide {s['key']}: bad data-ver {v!r}")

    counts = {v: Counter(q[v] for q in qs if q.get(v)) for v in ("v8", "v7")}
    print(f"{len(qs)} questions, {len(cards)} flashcards, {len(acr)} acronyms, {len(guide['sections'])} guide sections")
    for v, c in counts.items():
        print(f"  {v}: {sum(c.values())} questions by domain {dict(sorted(c.items()))}")
    if errors:
        print(f"\n{len(errors)} problem(s):")
        for e in errors:
            print("  -", e)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
