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


def fw_eval(q, rules, flow):
    """Mirror of the app's firewall engine: first match wins, then implicit deny."""
    def match(rule_val, host_id):
        if rule_val in ("any", host_id):
            return True
        host = next((o for o in q["objects"] if o["id"] == host_id), None)
        return bool(host and rule_val in host.get("in", []))
    for act, src, dst, port in rules:
        if match(src, flow["s"]) and match(dst, flow["d"]) and port in ("any", flow["p"]):
            return act
    return "deny"


def check_firewall(q):
    errs, qid = [], q["id"]
    ids = {"any"} | {o["id"] for o in q["objects"]}
    ports = {"any"} | {p["id"] for p in q["ports"]}
    for f in q["flows"]:
        if f["s"] not in ids or f["d"] not in ids or f["p"] not in ports or f["expect"] not in ("allow", "deny"):
            errs.append(f"{qid}: bad flow {f}")
    if len(q["solution"]) > q["rows"]:
        errs.append(f"{qid}: model solution needs more rows than the table has")
    for r in q["solution"]:
        if r[0] not in ("allow", "deny") or r[1] not in ids or r[2] not in ids or r[3] not in ports:
            errs.append(f"{qid}: bad solution rule {r}")
    if errs:
        return errs
    for f in q["flows"]:
        if fw_eval(q, q["solution"], f) != f["expect"]:
            errs.append(f"{qid}: model solution fails flow {f}")
    for name, rules in (("an empty rule set", []), ("'allow any any any'", [("allow", "any", "any", "any")])):
        if all(fw_eval(q, rules, f) == f["expect"] for f in q["flows"]):
            errs.append(f"{qid}: {name} passes every flow, so the test traffic is too weak")
    return errs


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
        elif t == "firewall":
            errors.extend(check_firewall(q))
        elif t == "placement":
            zones = {z["id"] for z in q["zones"]}
            for d in q["devices"]:
                if not d.get("answer") or set(d["answer"]) - zones:
                    errors.append(f"{qid}: device {d['name']!r} has an answer outside the zones")
                if not d.get("why"):
                    errors.append(f"{qid}: device {d['name']!r} needs a 'why'")
        elif t == "hardening":
            for st in q["settings"]:
                if st["current"] not in st["options"] or not st["answer"] or set(st["answer"]) - set(st["options"]):
                    errors.append(f"{qid}: setting {st['name']!r} current/answer not among its options")
                if not st.get("why"):
                    errors.append(f"{qid}: setting {st['name']!r} needs a 'why'")
            if all(st["current"] in st["answer"] for st in q["settings"]):
                errors.append(f"{qid}: every setting already complies, nothing to harden")
        elif t == "logtriage":
            if not any(line["bad"] for line in q["lines"]) or all(line["bad"] for line in q["lines"]):
                errors.append(f"{qid}: log needs both malicious and benign lines")
            if q["attack"] not in q["choices"]:
                errors.append(f"{qid}: attack answer not in choices")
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
