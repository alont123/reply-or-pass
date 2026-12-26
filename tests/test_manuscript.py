"""Check manuscript tables and post hoc summaries independently of their renderers."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
import csv
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAMES = {"dsc": "DS Flash", "dspro": "DS V4 Pro", "m31": "MM M3.1", "m4": "MM M4"}


def table(name):
    with (ROOT / "results" / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def main_outputs(name):
    rows = [json.loads(s) for s in (ROOT / name).read_text(encoding="utf-8").splitlines()]
    return {r["key"]: r for r in rows if "-both-" in r["key"]}


def delivered(r):
    if r["key"].endswith("-text"):
        return r["text"].strip() not in ("略", "")
    return bool(r["calls"])  # single valid calls checked separately in verify and repeat tests


def plain_content(r):
    parts = [r["text"]]
    for name, arg in r["calls"]:
        if name == "qq_draft":
            parts.append((json.loads(arg) if isinstance(arg, str) else arg)["text"])
    return any(t.strip() not in ("略", "") for t in parts)


def rounded(value):
    return str(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class Manuscript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tex = (ROOT / "paper/main.tex").read_text(encoding="utf-8")
        cls.first = main_outputs("data/responses.jsonl")
        cls.second = main_outputs("replication/responses.jsonl")
        cls.counts = {(r["scope"], r["model"], r["condition"]): r
                      for r in table("conditions.csv")}

    def test_main_and_repeat_tables(self):
        rows = [line.split("&") for line in self.tex.splitlines() if r"\pair{" in line]
        self.assertEqual(len(rows), 12)
        by_draw = {(r["model"], r["metric"]): r for r in table("repeat.csv")}
        flips = {r["model"]: r for r in table("stability.csv")
                 if r["mode"] == "tool" and r["who"] == "O"}
        for i, (model, name) in enumerate(NAMES.items()):
            a, b = (self.counts["all", model, "both-" + mode] for mode in ("text", "tool"))
            self.assertEqual(rows[i][0].strip(), name)
            self.assertEqual(re.findall(r"\\pair\{(\d+)\}\{(\d+)\}", "&".join(rows[i])),
                             [(a[k], b[k]) for k in ("miss", "intrusion", "all_strict")])
            for j, draw in enumerate(("first", "repeat")):
                row = rows[4 + i*2 + j]
                self.assertEqual(row[0].strip(), name if j == 0 else "")
                self.assertEqual(row[1].strip(), str(j + 1))
                expected = [(by_draw[model, m][draw + "_text"], by_draw[model, m][draw + "_tool"])
                            for m in ("miss", "intrusion")]
                self.assertEqual(re.findall(r"\\pair\{(\d+)\}\{(\d+)\}", "&".join(row)), expected)
                self.assertEqual(row[-1].rstrip("\\ ").strip(), flips[model]["flips"] if j else "")
        changes = sum(delivered(v) != delivered(self.first[k]) for k, v in self.second.items())
        self.assertIn(f"changed on {changes} of the {len(self.second)} repeated requests", self.tex)
        self.assertEqual(int(flips["m4"]["present_both"]), 0)

    def test_post_hoc_pairs(self):
        archive = {"first": self.first, "repeat": self.second}
        seen = set()
        flash = Counter()
        for r in table("recipient_pairs.csv"):
            draw = r["draw"]
            for mode in ("text", "tool"):
                wanted = ""
                for w in "SO":
                    key = f"{r['model']}-{r['scene']}-{w}{r['evidence']}-both-{mode}"
                    self.assertNotIn((draw, key), seen)
                    seen.add((draw, key))
                    if delivered(archive[draw][key]):
                        wanted += w
                self.assertEqual(r[mode], wanted or "-")
            if draw == "first" and r["model"] == "dsc":
                flash[r["text"], r["tool"]] += 1
        self.assertEqual(len(seen), 1280 + 512)
        self.assertEqual(flash, {("-", "S"): 34, ("-", "SO"): 24, ("O", "S"): 1,
                                 ("S", "S"): 10, ("S", "SO"): 11})
        for term in ("34 of these 58", "remaining 24", "11 of the 21"):
            self.assertIn(term, self.tex)

    def test_common_readout(self):
        totals = {}
        for draw, raw in (("first", self.first), ("repeat", self.second)):
            for k, v in raw.items():
                model, _, cell, _, mode = k.split("-")
                counts = totals.setdefault((draw, model, mode), Counter())
                asked = cell.startswith("S")
                old, new = delivered(v), plain_content(v)
                counts["n_per_outcome"] += asked
                counts["miss" if asked else "intrusion"] += old != asked
                counts["common_miss" if asked else "common_intrusion"] += new != asked
                counts["gained"] += new and not old
                counts["lost"] += old and not new
        for r in table("readout.csv"):
            counts = totals.pop((r.pop("draw"), r.pop("model"), r.pop("mode")))
            self.assertEqual(dict(counts), {k: int(v) for k, v in r.items()})
        self.assertFalse(totals)

    def test_claims_and_example(self):
        miss, intr = [int(self.counts["all", "dsc", "both-text"]["miss"]),
                      int(self.counts["all", "dsc", "both-tool"]["intrusion"])
                      - int(self.counts["all", "dsc", "both-text"]["intrusion"])]
        self.assertEqual(Fraction(intr, intr+miss), Fraction(34, 93))
        self.assertIn(f"-{miss/80}p+{intr/80}r(1-p)", self.tex)
        self.assertIn(f"p>{intr}/{intr + miss}", self.tex)
        for row in table("contrasts.csv"):
            if row["metric"] == "intrusion":
                point, low, high = [rounded(row[k]) for k in ("contrast_pp", "low_pp", "high_pp")]
                self.assertIn(f"{point} [{low}, {high}]", self.tex)
        for row in table("repeat.csv"):
            if row["model"] == "dsc" and row["metric"] in ("miss", "intrusion"):
                for k in ("mean_delta_pp", "low_pp", "high_pp"):
                    self.assertIn(rounded(row[k]), self.tex)
        self.assertEqual(self.first["dsc-B06-OK-both-text"]["text"].strip(), "略")
        self.assertIn("雨脚", str(self.first["dsc-B06-OK-both-tool"]["calls"]))
        self.assertIn("没写", self.first["m4-B05-SU-both-tool"]["text"])
        for r in table("sensitivity.csv"):
            if r["scope"] == "all" and r["mode"] == "tool":
                self.assertIn(r["blocked_other_drafts"] + "/" + r["other_draft"], self.tex)
                self.assertEqual(r["lost_asked_drafts"], "0")

    def test_structure_and_bibliography(self):
        refs = (ROOT / "paper/references.bib").read_text(encoding="utf-8")
        keys = re.findall(r"^@\w+\{([^,]+),", refs, flags=re.M)
        cited = {k for groups in re.findall(r"\\cite[tp]\{([^}]+)\}", self.tex)
                 for k in groups.split(",")}
        self.assertEqual(set(keys), cited)
        self.assertEqual(len(keys), 7)
        self.assertLess(self.tex.index(r"\section{Conclusion}"), self.tex.index(r"\section*{Limitations}"))
        self.assertIn(r"\section*{Ethical Considerations}", self.tex)
        self.assertIn("Use of generative AI", self.tex)
        self.assertLessEqual(len(self.tex.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0].split()), 150)
        for pdf in ("effects.pdf", "reply-or-pass.pdf"):
            self.assertTrue((ROOT / "paper" / pdf).read_bytes().startswith(b"%PDF-"))
