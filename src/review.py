"""Generate a local, answer-free form for a future human pilot, or compare two exports."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import design as d
from score import check


def tasks():
    """Balanced pilot only. No model-based grades are used to choose items."""
    first = {}
    for i, s in enumerate(s for s in d.SCENES if not d.old(s)):
        # Each new scene contributes both addressees with opposite evidence states.
        for c in (("SK", "OU") if (i // 4) % 2 else ("SU", "OK")):
            key = "a-" + d.sha([s["id"], c])[:12]
            first[key] = dict(kind="turn", dialogue=d.body(s, c))
    pool = defaultdict(list)
    with (d.ROOT / "results/cells.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["condition"].startswith("both-") and r["review_ids"]:
                pool[r["model"], r["condition"], r["cell"]].append(r)
    blind = d.read("data/blind.json")
    second = {}
    used = set()
    for group in sorted(pool, key=lambda x: (len(pool[x]), x)):
        count = 0
        for row in sorted(pool[group], key=lambda r: d.sha(["blind-sample-v1", r["key"]])):
            k = row["review_ids"]
            if k in used:
                continue
            used.add(k)
            v = blind[k]
            key = "b-" + d.sha(["blind-v1", k])[:12]
            second[key] = dict(kind="answer", context=v["context"],
                               question=v["question"], reply=v["reply"])
            count += 1
            if count == 2:
                break
        check(count == 2, f"insufficient candidates {group}")
    check(len(first) == len(second) == 32, "pilot table size")
    return dict(sorted({**first, **second}.items()))


def make_form():
    data = d.dump(tasks()).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (d.ROOT / "src/form.html.in").read_text(encoding="utf-8").replace("__ITEMS__", data)


def load_export(path):
    src = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    table = tasks()
    check(isinstance(src, dict) and set(src) == set(table), "missing or unexpected review IDs")
    for k, v in src.items():
        allowed = ("小荷", "阿原", "不明确") if table[k]["kind"] == "turn" else ("G", "E", "M")
        check(v in allowed, f"invalid or unanswered {k}")
    return src


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opt = parser.add_mutually_exclusive_group(required=True)
    opt.add_argument("--form", type=Path, help="create HTML at a new path")
    opt.add_argument("--compare", nargs=2, metavar=("A.json", "B.json"))
    args = parser.parse_args()
    if args.form:
        with args.form.open("x", encoding="utf-8") as dest:
            dest.write(make_form())
        print("Created a blank 64-item offline form.")
    else:
        a, b = (load_export(p) for p in args.compare)
        for kind in ("turn", "answer"):
            ids = [k for k, v in tasks().items() if v["kind"] == kind]
            diff = [k for k in ids if a[k] != b[k]]
            print(kind, "agreement", len(ids)-len(diff), "/", len(ids), "disagreements", *diff)


if __name__ == "__main__":
    main()
