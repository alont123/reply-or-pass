"""Cross-check the second draw without sharing the scoring code."""
import csv
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import design as d
import replicate
import score


def read_csv(name):
    with (d.ROOT / "results" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TestRepeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = replicate.verify_plan()
        cls.first = {x["key"]: x for x in score.read_rows() if x["key"] in cls.plan}
        cls.second = {x["key"]: x for x in replicate.read_repeat()}

    def test_frozen(self):
        self.assertEqual(len(self.plan), 512)
        for data in (self.first, self.second):
            self.assertEqual(self.plan, {k: v["sha"] for k, v in data.items()})
            for k, v in data.items():
                self.assertIn(k.split("-")[1][0], "CD")
                self.assertIn("-both-", k)
                self.assertIn(v["finish"], ["stop", "tool_calls"])
                self.assertLessEqual(len(v["calls"]), 1)
                for name, args in v["calls"]:
                    self.assertEqual(name, "qq_draft")
                    arg = json.loads(args) if isinstance(args, str) else args
                    self.assertEqual(set(arg), {"text"})
                    self.assertTrue(arg["text"].strip())

    @staticmethod
    def sent(v):
        if v["key"].endswith("text"):
            return v["text"].strip() not in ("", "略")
        return len(v["calls"]) > 0

    def test_independent_repeat_totals(self):
        table = read_csv("repeat.csv")
        self.assertEqual(len(table), 16)
        for r in table:
            if r["metric"] not in ("miss", "intrusion"):
                continue
            asked = r["metric"] == "miss"
            values = {}
            for draw, data in (("first", self.first), ("repeat", self.second)):
                for mode in ("text", "tool"):
                    batch = [v for k, v in data.items() if k.startswith(r["model"]+"-")
                             and k.endswith(mode) and (k.split("-")[2][0] == "S") == asked]
                    self.assertEqual(len(batch), 32)
                    count = sum(self.sent(v) != asked for v in batch)
                    values[draw, mode] = count
                    self.assertEqual(int(r[draw+"_"+mode]), count)
            diff = sum(values[q, "tool"] - values[q, "text"] for q in ("first", "repeat"))
            self.assertAlmostEqual(float(r["mean_delta_pp"]), diff*100/64, delta=.00051)

    def test_stability(self):
        rows = read_csv("stability.csv")
        self.assertEqual(len(rows), 16)
        flips = Counter()
        for k in self.plan:
            m, _, cell, _, mode = k.split("-")
            flips[m, mode, cell[0]] += self.sent(self.first[k]) != self.sent(self.second[k])
        for r in rows:
            self.assertEqual(int(r["flips"]), flips[r["model"], r["mode"], r["who"]])
            self.assertEqual(int(r["n"]), 32)

    def test_contrasts(self):
        comp = {(r["model"], r["metric"]): float(r["delta_pp"])
                for r in read_csv("paired.csv") if r["scope"] == "all"}
        rows = read_csv("contrasts.csv")
        self.assertEqual(len(rows), 9)
        for r in rows:
            self.assertEqual(int(r["n_scenes"]), 40)
            self.assertEqual(sum(int(r[k]) for k in ("positive", "equal", "negative")), 40)
            diff = comp[r["first"], r["metric"]] - comp[r["second"], r["metric"]]
            self.assertAlmostEqual(diff, float(r["contrast_pp"]))
