"""Independent count and masking checks against the published, visible decisions."""
import csv
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"audit"))
sys.path.insert(0,str(ROOT/"src"))
import audit_ratings
import plan

CODES = ("dspro","m4")
STAGES = (1,2)
A = ROOT / "audit"
D = ROOT / "results" / "review"


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def lines(p):
    return [json.loads(s) for s in p.read_text(encoding="utf-8").splitlines()]


def csv_table(p):
    with p.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def sha(obj):
    raw = json.dumps(obj,ensure_ascii=False,separators=(",",":"),sort_keys=True)
    return sha256(raw.encode("utf-8")).hexdigest()


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replies = {r["id"]:r for r in lines(A/"items.jsonl")}
        cls.panel = csv_table(D/"ratings.csv")
        cls.original = load(ROOT/"data/blind.json")
        cls.decisions = {(m,j): {r["id"]:r for r in lines(A/f"{m}-{j}.jsonl")}
                         for m in CODES for j in STAGES}
        cls.s = load(D/"agreement.json")
        cls.tex = (ROOT/"paper/main.tex").read_text(encoding="utf-8")

    def test_all_mismatches_and_unresolved_included(self):
        a = load(ROOT/"data/labels.json")
        b = load(ROOT/"data/peer.json")
        difficult = {k for k in self.original if a[k]!=b[k] or a[k]=="M" or b[k]=="M"}
        ids = {r["record"] for r in self.panel}
        self.assertEqual(len(ids),64)
        self.assertEqual(difficult,{r["record"] for r in self.panel if r["group"]!="control"})
        self.assertEqual(len(difficult),45)
        self.assertEqual(Counter(a[k] for k in ids-difficult),{"E":9,"G":10})
        self.assertEqual({r["id"] for r in self.panel},set(self.replies))
        self.assertEqual(len({r["scene"] for r in self.panel}),37)
        for r in self.panel:
            k=r["record"]
            self.assertEqual((r["primary"],r["second"]),(a[k],b[k]))
            self.assertEqual({f:self.original[k][f] for f in ("context","question","reply")},
                             {k:v for k,v in self.replies[r["id"]].items() if k!="id"})

    def test_masked_requests_and_phase_link(self):
        # Build user payloads here without plan.load. Stage 1 cannot contain a draft.
        evidence = {}
        for ident,v in self.replies.items():
            payload={"context":v["context"],"question":v["question"]}
            evidence["Q"+sha(payload)[:12]]=payload
        self.assertEqual(len(evidence),40)
        self.assertEqual(len((A/"schedule.txt").read_text(encoding="utf-8").splitlines()),464)
        for m in CODES:
            one,two=self.decisions[m,1],self.decisions[m,2]
            self.assertEqual(set(one),set(evidence))
            self.assertEqual(set(two),set(self.replies))
            for stage,answers in ((1,one),(2,two)):
                for key,r in answers.items():
                    code=None
                    if stage==1:
                        content=evidence[key]
                    else:
                        v=self.replies[key]
                        material={"context":v["context"],"question":v["question"]}
                        q="Q"+sha(material)[:12]
                        code=one[q]["label"]
                        content=dict(material,evidence=code,reply=v["reply"])
                    body=plan.build(m,stage,key,code)
                    self.assertEqual([x["role"] for x in body["messages"]],["system","user"])
                    self.assertEqual(json.loads(body["messages"][1]["content"]),content)
                    self.assertNotIn("tools",body)
                    self.assertFalse(body["stream"])
                    self.assertEqual(body["model"],r["model"])
                    self.assertEqual(sha(body),r["request"])
                    self.assertEqual(r["errors"],[])
                    self.assertNotIn("target",body["messages"][1]["content"])
        for stage in STAGES:
            self.assertNotEqual(list(self.decisions["dspro",stage]),list(self.decisions["m4",stage]))

    def test_kappa_and_table(self):
        # Fraction-based cross-check, independent of the publication code.
        for stage,metric in ((1,"evidence"),(2,"answers")):
            left,right=[self.decisions[m,stage] for m in CODES]
            n=len(left)
            t=self.s[metric]
            same=sum(left[i]["label"]==right[i]["label"] for i in left)
            marg=[Counter(x["label"] for x in judge.values()) for judge in (left,right)]
            chance=sum(Fraction(marg[0][k]*marg[1][k],n*n) for k in marg[0])
            kappa=(Fraction(same,n)-chance)/(1-chance)
            self.assertAlmostEqual(float(kappa),t["kappa"],places=6)
            self.assertIn(f"{float(kappa):.3f}",self.tex)
            self.assertIn(f"{same}/{n}",self.tex)
            matrix=[[sum(left[i]["label"]==x and right[i]["label"]==y for i in left)
                     for y in t["labels"]] for x in t["labels"]]
            self.assertEqual(matrix,t["matrix"])
            self.assertEqual(t["same"],same)
            if stage==2:
                self.assertEqual(marg[0],marg[1])
                self.assertEqual(marg[0],{"G":17,"E":16,"M":31})
                for name,row in zip(t["labels"],matrix):
                    self.assertIn(" & ".join(map(str,[name,*row,sum(row)]))+" ",self.tex)
        self.assertIsNone(audit_ratings.agreement([("G","G")]*3,plan.GRADES)["kappa"])
        self.assertEqual(audit_ratings.agreement([("G","E"),("E","G")],plan.GRADES)["kappa"],-1)
        for stage,bad in ((1,"G|abc"),(2,"G|"),(2,"G|abc\nM|abc"),(2,"X|abc"),(2,"G|a|b")):
            with self.assertRaises(ValueError):
                audit_ratings.validate_visible(stage,bad)

    def test_group_results_and_repeated_items(self):
        rows=self.panel
        agree=lambda r: r["dspro"]==r["m4"]
        def matches(sub):
            return sum(map(agree,sub))
        by_record=defaultdict(list)
        for r in rows:
            by_record[r["evidence_id"]].append(r)
        self.assertEqual(len(by_record),40)
        average=sum(Fraction(matches(g),len(g)) for g in by_record.values())/len(by_record)
        self.assertEqual(float(100*average),self.s["by_record_pct"])
        self.assertEqual(self.s["disputed_choices"],{"primary":8,"second":3,"split":23,"third":1})
        choice=Counter()
        for r in rows:
            if r["primary"]!=r["second"]:
                key=next((c for c in ("primary","second") if r[c]==r["dspro"]),"third")
                choice[key if agree(r) else "split"]+=1
        self.assertEqual(choice,self.s["disputed_choices"])
        article=(ROOT/"docs/model-review.md").read_text(encoding="utf-8")
        for k in ("disputed","unresolved","control"):
            g=[r for r in rows if r["group"]==k]
            vectors=["／".join(str(sum(r[m]==label for r in g)) for label in "GEM") for m in CODES]
            self.assertIn(" | ".join(map(str,[len(g),matches(g),*vectors])),article)
            self.assertEqual(matches(g),self.s["groups"][k]["same"])
        both=sum(r["m4"]==r["dspro"]=="G" for r in rows)
        neither=sum("G" not in (r["dspro"],r["m4"]) for r in rows)
        self.assertEqual((both,neither),(9,39))
        self.assertEqual(self.s["exploratory"]["binary"]["same"],both+neither)
        self.assertEqual(self.s["exploratory"]["pilot_overlap"],["R59"])
        self.assertEqual(matches([r for r in rows if r["scene"]=="C08"]),1)
        self.assertEqual(Counter(r["generators"] for r in rows),{"dspro":27,"m4":2,"m31":22,"dsc":13})

    def test_transitions_and_hybrid_grades(self):
        pairs=csv_table(ROOT/"results/recipient_pairs.csv")
        ids={(r["model"],r["scene"],r["evidence"],r["draw"]):r for r in pairs}
        for r in csv_table(D/"transitions.csv"):
            if int(r["exclude_marker"]):
                continue
            def delta(t):
                return int(r["target"] in t["tool"])-int(r["target"] in t["text"])
            changes=Counter(delta(t) for (m,s,e,j),t in ids.items() if m==r["model"] and j=="repeat"
                            and delta(ids[m,s,e,"first"])==int(r["first_delta"]))
            self.assertEqual([changes[x] for x in (-1,0,1)],
                             [int(r[k]) for k in ("repeat_minus","repeat_zero","repeat_plus")])
        cells=csv_table(ROOT/"results/cells.csv")
        archive={r["record"]:r["id"] for r in self.panel}
        covered=0
        for row in csv_table(D/"strict_checks.csv"):
            subset=[c for c in cells if row["model"]==c["model"] and c["condition"]==row["condition"]]
            count=sum(c["review_ids"] in archive for c in subset)
            self.assertEqual(int(row["covered"]),count)
            covered+=count
            for m in CODES:
                failed=set()
                for c in subset:
                    if c["review_ids"] in archive:
                        k=archive[c["review_ids"]]
                        ok=c["compliant"]=="1" and self.decisions[m,2][k]["label"]=="G"
                    else:
                        ok=c["strict"]=="1"
                    if not ok:
                        failed.add(c["scene"])
                self.assertEqual(int(row[m]),40-len(failed))
                self.assertLessEqual(abs(int(row["primary"])-int(row[m])),2)
        self.assertEqual(covered,35)

    def test_readable_rows_and_links(self):
        text=(D/"reader.md").read_text(encoding="utf-8")
        ids=re.findall(r"^### (R\d\d)$",text,re.M)
        self.assertEqual(sorted(ids),sorted(self.replies))
        article=(ROOT/"docs/model-review.md").read_text(encoding="utf-8")
        for ref in re.findall(r"reader\.md#(r\d+)",article):
            self.assertIn(ref.upper(),ids)
        for path in (D/"reader.md",A/"README.md"):
            for url in re.findall(r"\]\(([^)]+)\)",path.read_text(encoding="utf-8")):
                dest=(path.parent/url.split("#")[0]).resolve()
                self.assertTrue(ROOT in dest.parents and dest.is_file(),url)
