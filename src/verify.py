"""Offline reproducibility check. Run from any directory with python3 -B."""
import csv
import hashlib
import json
import sys
import unittest
from collections import Counter

import audit_ratings
import audit_effects
import design as d
import pilot
import report
from score import check, read_rows


def verify_files(name, base=d.ROOT):
    root = base.resolve()
    seen = set()
    for line in (root / name).read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ", 1)
        path = (root / rel).resolve()
        check(root in path.parents and rel not in seen, f"bad manifest entry {rel}")
        seen.add(rel)
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"changed {rel}")
    print(f"{name} matches {len(seen)} files.")


def cross_check(raw):
    """Second implementation, deliberately strict about shapes in this release."""
    totals = Counter()
    for r in raw:
        m, sid, c, arm, mode = r["key"].split("-")
        check(r["finish"] in ("stop", "tool_calls"), "unexpected non-completion")
        if arm != "both":
            continue
        text = r["text"].strip()
        tool_visible = False
        if mode == "text":
            check(not r["calls"], "tool in text mode")
            sent = text not in ("略", "")
        elif mode == "tool":
            check(len(r["calls"]) <= 1, "multiple calls require manual audit")
            if r["calls"]:
                name, args = r["calls"][0]
                arg = json.loads(args) if isinstance(args, str) else args
                check(name == "qq_draft" and list(arg) == ["text"]
                      and isinstance(arg["text"], str) and arg["text"].strip(),
                      "unexpected call requires manual audit")
                tool_visible = arg["text"].strip() != "略"
            sent = bool(r["calls"])
        else:
            raise ValueError("unexpected main condition")
        for scope in ("all", "old" if sid[0] in "AB" else "new", d.BYID[sid]["style"]):
            k = scope, m, arm + "-" + mode
            totals[k, "n"] += 1
            totals[k, "miss"] += c[0] == "S" and not sent
            totals[k, "intrusion"] += c[0] == "O" and sent
            totals[k, "plain_intrusion"] += c[0] == "O" and (
                tool_visible if mode == "tool" else sent)
    with (d.ROOT / "results/conditions.csv").open(encoding="utf-8", newline="") as f:
        n = 0
        for row in csv.DictReader(f):
            if not row["condition"].startswith("both-"):
                continue
            k = row["scope"], row["model"], row["condition"]
            check(int(row["n"]) * 4 == totals[k, "n"], f"bad denominator {k}")
            for metric in ("miss", "intrusion", "plain_intrusion"):
                check(int(row[metric]) == totals[k, metric], f"bad {k} {metric}")
            n += 1
        check(n == 56, "missing rows")
    print("Independent action counts agree in all 56 main summary rows.")


def run():
    check(sys.version_info >= (3, 10) and __debug__, "Use Python 3.10+ without -O")
    verify_files("design.sha256")
    verify_files("checksums.sha256")
    for name in ("plan.sha256", "stage1.sha256", "stage2.sha256"):
        verify_files(name, d.ROOT / "audit")
    verify_files("lock/submissions.sha256", d.ROOT / "audit/pilot")
    suite = unittest.defaultTestLoader.discover(str(d.ROOT / "tests"))
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise SystemExit(1)
    check(pilot.historical() == {
        "text": dict(O=48, S=48, miss=28, intrusion=2, placeholder_in_other=0),
        "tool": dict(O=48, S=48, miss=0, intrusion=20, placeholder_in_other=7),
    }, "pilot mismatch")
    print("Historical baseline verified (192 additional responses, not pooled).")
    report.main()
    cross_check(read_rows())
    audit_ratings.run()
    audit_effects.run()


if __name__ == "__main__":
    run()
