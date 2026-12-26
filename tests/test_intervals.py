"""Recompute the paired action intervals from the raw files without the analysis modules."""
import csv
import json
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def raw(path):
    with (ROOT / path).open(encoding="utf-8") as stream:
        return {r["key"]: r for r in map(json.loads, stream) if "-both-" in r["key"]}


def results(name):
    with (ROOT / "results" / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def has_draft(row, ignore_marker):
    if row["key"].endswith("-text"):
        return row["text"].strip() not in ("", "略")
    # Other tests independently check that every tool call in these arms is
    # a single valid qq_draft call. This audit only needs its visible body.
    if not row["calls"]:
        return False
    (_, arg), = row["calls"]
    obj = json.loads(arg) if isinstance(arg, str) else arg
    return not ignore_marker or obj["text"].strip() != "略"


def scene_score(rows, model, sid, mode, metric):
    drafts = {c: has_draft(rows[f"{model}-{sid}-{c}-both-{mode}"], metric == "plain_intrusion")
              for c in ("SK", "SU", "OK", "OU")}
    if metric == "miss":
        return 2 - drafts["SK"] - drafts["SU"]
    if metric == "all_actions":
        return int(all(value == cell.startswith("S") for cell, value in drafts.items()))
    if metric in ("intrusion", "plain_intrusion"):
        return drafts["OK"] + drafts["OU"]
    raise ValueError(metric)


def change(rows, model, sid, metric):
    return (scene_score(rows, model, sid, "tool", metric)
            - scene_score(rows, model, sid, "text", metric))


class IntervalCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = raw("data/responses.jsonl")
        cls.second = raw("replication/responses.jsonl")
        cls.new = sorted({k.split("-")[1] for k in cls.second})
        cls.old = sorted({k.split("-")[1] for k in cls.first} - set(cls.new))

    def audit(self, repeated):
        self.assertEqual((len(self.old), len(self.new)), (24, 16))
        if repeated:
            ids = self.new
            checks = results("repeat.csv")
            self.assertEqual(len(checks), 16)
        else:
            ids = self.old + self.new
            checks = [r for r in results("paired.csv") if r["scope"] == "all"
                      and r["metric"] in ("miss", "intrusion", "plain_intrusion", "all_actions")]
            checks.extend(results("contrasts.csv"))
            self.assertEqual(len(checks), 25)

        datasets = []
        for row in checks:
            model = row.get("model", row.get("first"))
            metric = row["metric"]
            diffs = [change(self.first, model, sid, metric) for sid in ids]
            field = "delta_pp"
            if repeated:
                diffs = [a + change(self.second, model, sid, metric) for a, sid in zip(diffs, ids)]
                field = "mean_delta_pp"
            elif "second" in row:
                diffs = [a - change(self.first, row["second"], sid, metric)
                         for a, sid in zip(diffs, ids)]
                field = "contrast_pp"
            width = len(ids) * (1 if metric == "all_actions" else 2) * (2 if repeated else 1)
            self.assertAlmostEqual(100 * sum(diffs) / width, float(row[field]), delta=.00051)
            datasets.append((width, diffs, []))

        rng = random.Random(20261226)
        for _ in range(20_000):
            indices = ([] if repeated else [rng.randrange(24) for _ in range(24)])
            start = 0 if repeated else 24
            indices.extend(rng.randrange(start, start + 16) for _ in range(16))
            for _, diffs, draw in datasets:
                draw.append(sum(diffs[i] for i in indices))
        for row, (width, _, draw) in zip(checks, datasets):
            draw.sort()
            with self.subTest(metric=row["metric"], model=row.get("model", row.get("second"))):
                for field, index in (("low_pp", 499), ("high_pp", 19499)):
                    self.assertAlmostEqual(100 * draw[index] / width, float(row[field]), delta=.00051)

    def test_main_and_between_configuration_intervals(self):
        self.audit(False)

    def test_repeated_intervals(self):
        self.audit(True)
