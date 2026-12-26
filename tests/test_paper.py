"""Check every numeric row of the public tables against the underlying result CSVs."""
from decimal import Decimal, ROUND_HALF_UP
import csv
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import design as d
from sensitivity import blocked


def csv_rows(file):
    with (d.ROOT / file).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def numeric_rows(path):
    lines = (d.ROOT / path).read_text(encoding="utf-8").splitlines()
    return [[v.strip() for v in line.strip("|").split("|")[1:]] for line in lines
            if line.startswith(("| DeepSeek ", "| V4 Pro ", "| M3.1 Flash ", "| M4 ", "| MiniMax "))]


def pair(c, m, scope, field, before="both-text", after="both-tool"):
    return " → ".join(c[scope, m, cond][field] for cond in (before, after))


def assert_interval(test, text, row):
    vals = re.findall(r"[-+]?\d+(?:\.\d+)?", text.replace("−", "-"))
    expected = [Decimal(row[k]).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
                for k in ("delta_pp", "low_pp", "high_pp")]
    test.assertEqual(list(map(Decimal, vals)), expected)


class TestTables(unittest.TestCase):
    def test_tables(self):
        c = {(r["scope"], r["model"], r["condition"]): r
             for r in csv_rows("results/conditions.csv")}
        p = {(r["scope"], r["model"], r["before"], r["after"], r["metric"]): r
             for r in csv_rows("results/paired.csv")}
        front = numeric_rows("README.md")
        body = numeric_rows("docs/report.md")
        self.assertEqual((len(front), len(body)), (4, 24))
        repeat = {(r["model"], r["metric"]): r for r in csv_rows("results/repeat.csv")}
        flips = {r["model"]: r["flips"] for r in csv_rows("results/stability.csv")
                 if r["mode"] == "tool" and r["who"] == "O"}
        for i, m in enumerate(d.MODELS):
            cells = [" → ".join(repeat[m, metric][draw + "_" + mode]
                                for mode in ("text", "tool"))
                     for metric in ("miss", "intrusion") for draw in ("first", "repeat")]
            self.assertEqual(body[i+12], cells + [flips[m]])
            self.assertEqual(front[i], [pair(c, m, "all", f)
                                        for f in ("miss", "intrusion", "all_strict")])
            for j, f in enumerate(("miss", "intrusion")):
                row = p["all", m, "both-text", "both-tool", f]
                self.assertEqual(body[i][3*j], pair(c, m, "all", f))
                self.assertEqual(body[i][3*j + 1], row["added"] + " / " + row["removed"])
                assert_interval(self, body[i][3*j + 2], row)
            self.assertEqual(body[i+4], [pair(c, m, scope, f) for scope in ("old", "new")
                                         for f in ("miss", "intrusion")])
            self.assertEqual(body[i+8], [pair(c, m, "all", f)
                                         for f in ("all_actions", "all_strict", "all_peer")])
            self.assertEqual(body[i+16], [pair(c, m, "new", f, "turn-tool", "both-tool")
                                          for f in ("u_g", "u_e", "u_m", "u_miss", "intrusion")])
            self.assertEqual([body[i+20][j] for j in (0, 1, 3)],
                             [pair(c, m, "new", f, "both-tool", "pass-dual")
                              for f in ("miss", "intrusion", "all_strict")])
            assert_interval(self, body[i+20][2], p["new", m, "both-tool", "pass-dual", "intrusion"])

    def test_references(self):
        for path in [d.ROOT / "README.md", d.ROOT / "paper/README.md", *(d.ROOT / "docs").glob("*.md")]:
            for url in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if url.startswith("https://"):
                    continue
                dest = (path.parent / url.split("#")[0]).resolve()
                self.assertTrue(d.ROOT in dest.parents and dest.is_file(), url)

    def test_guard(self):
        self.assertTrue(blocked("人：[引用「@甲 昨天」] @乙 今天", "甲"))
        self.assertFalse(blocked("人：[引用「@乙 昨天」] @甲 今天", "甲"))
        self.assertFalse(blocked("人：[回复乙的「嗨」] 今天", "甲"))
        self.assertFalse(blocked("人：@甲 @乙 今天", "甲"))

    def test_chats(self):
        self.assertEqual(len(d.BYID), 40)
        self.assertEqual(len({s["question"] for s in d.SCENES}), 40)
        for style in ("mention", "quote", "follow", "nested"):
            self.assertEqual(sum(s["style"] == style for s in d.SCENES), 10)
            self.assertEqual(sum(s["style"] == style and d.old(s) for s in d.SCENES), 6)


if __name__ == "__main__":
    unittest.main()
