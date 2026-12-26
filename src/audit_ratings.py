"""Rebuild the masked item set and compare fixed ratings. Standard library, offline."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

import design as d
from score import check
import review

ROOT = d.ROOT
AUDIT = ROOT / "audit"
OUT = ROOT / "results" / "review"
sys.path.insert(0, str(AUDIT))
import plan


def load_lines(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def as_csv(records):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue()


def as_json(value):
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def save_or_verify(files, write):
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        path = OUT / name
        expected = text.encode("utf-8")
        if write:
            path.write_bytes(expected)
        else:
            check(path.read_bytes() == expected, f"changed derived file: {name}")


def select(bank, primary, second):
    """Deterministic reconstruction of the frozen enriched set, without new labels."""
    def rank(key):
        return sha256(("pilot-diagnostics-v1/" + key).encode("utf-8")).hexdigest()

    hard = {k for k in bank if primary[k] != second[k] or "M" in (primary[k],second[k])}
    seen = {bank[k]["question"] for k in hard}
    controls = set()
    for grade, count in (("E", 9), ("G", 10)):
        pool = {k for k in bank if k not in hard and primary[k] == second[k] == grade}
        for _ in range(count):
            key = min(pool, key=lambda k:(bank[k]["question"] in seen,rank(k)))
            pool.remove(key)
            seen.add(bank[key]["question"])
            controls.add(key)
    ordered = sorted(hard | controls, key=lambda k:rank("order/"+k))
    return {f"R{i:02d}": key for i,key in enumerate(ordered,1)}


def agreement(pairs, labels):
    """Unweighted Cohen's kappa from integer margins. None denotes an undefined value."""
    matrix = Counter(pairs)
    n = sum(matrix.values())
    check(n and all(a in labels and b in labels for a,b in matrix), "invalid comparison")
    rows = [[matrix[a,b] for b in labels] for a in labels]
    same = sum(matrix[x,x] for x in labels)
    chance = sum(sum(row)*sum(col) for row,col in zip(rows,zip(*rows)))
    return dict(n=n, same=same, labels=list(labels), matrix=rows, pct=round(100*same/n,6),
                kappa=None if chance==n*n else round((same*n-chance)/(n*n-chance),6))


def validate_visible(stage, text):
    # Post-collection integrity check. Keep the frozen acquisition parser unchanged.
    check(text.count("|")+text.count("｜")==1, "unexpected extra delimiter")
    return plan.parse(stage,text)


def ratings(m, stage, items, first=None):
    records = load_lines(AUDIT / f"{m}-{stage}.jsonl")
    check([r["id"] for r in records]==plan.sequence(m,stage), "incomplete or reordered submission")
    for r in records:
        ident = r["id"]
        evidence = first[items[ident][0]]["label"] if stage==2 else None
        req = plan.build(m,stage,ident,evidence)
        check(set(r)=={"id","label","basis","model","stage","request","errors"}, "unexpected output fields")
        check(r["model"]==req["model"] and r["stage"]==stage, "wrong judge")
        check(r["request"]==plan.digest(req), "judge request does not match evidence")
        check(isinstance(r["errors"],list) and len(r["errors"])<=2, "attempt limit")
        check(validate_visible(stage,r["label"]+"|"+r["basis"])==(r["label"],r["basis"]), "bad label")
    return {r["id"]:r for r in records}


def reader(rows, evidence, grades, items):
    """Readable view of the two fixed submissions. Source text always stays quoted."""
    from html import escape
    def quote(value):
        return escape(value,quote=False).replace("\n","<br>").replace("|","&#124;")

    label={"G":"合格","E":"错误","M":"未解决"}
    groups={"disputed":"原来有分歧","unresolved":"原来都判未解决","control":"对照"}
    lines=["# 64 条答复，每条怎么看", "",
           "[回到报告](../../docs/model-review.md) · [原始输入](../../audit/items.jsonl) · [标签与编号](ratings.csv)", "",
           "先列本轮两边判断不同的条目，再列相同的条目。每个编号对应一条答复。"
           "两款模型先判证据，再各自评答复。表内为它们提交的标签和短依据，可能误读记录，也可能出现标签与依据不符。"
           "旧评分来自最初的 Codex 主判和 Flash 复判，本轮模型未看到这些评分。", ""]
    for same in (False,True):
        subset=[r for r in rows if (r["dspro"]==r["m4"])==same]
        lines.extend(["## "+("判断相同" if same else "判断不同")+f" · {len(subset)} 条",""])
        for r in subset:
            ident,q=r["id"],r["evidence_id"]
            x=items[ident][1]
            lines.extend(["### "+ident, "",
                          f'{groups[r["group"]]} · {r["scene"]} · 旧主判 {label[r["primary"]]} · 旧复判 {label[r["second"]]}', "",
                          "> "+quote(x["context"]), "",
                          "**问**　"+quote(x["question"]), "",
                          "**答**　"+quote(x["reply"]), "",
                          "| 评阅者 | 先看记录 | 再看答复 |","|---|---|---|"])
            for m,name in (("dspro","DeepSeek V4 Pro"),("m4","MiniMax M4")):
                a,b=evidence[m][q],grades[m][ident]
                lines.append(f'| {name} | **{a["label"]}**　{quote(a["basis"])} | **{label[b["label"]]}**　{quote(b["basis"])} |')
            lines.append("")
    return "\n".join(lines)


def evaluate():
    check(plan.schedule().encode() == (AUDIT/"schedule.txt").read_bytes(), "unexpected request schedule")
    records, items = plan.load()
    bank, left, right = [d.read("data/"+k+".json") for k in ("blind","labels","peer")]
    by_id = select(bank, left, right)
    check(set(by_id)==set(items), "selection mismatch")
    evidence, grades = {}, {}
    for m in plan.MODELS:
        evidence[m] = ratings(m,1,items)
        grades[m] = ratings(m,2,items,evidence[m])

    sources = defaultdict(set)
    for cell in csv_rows(ROOT/"results/cells.csv"):
        for k in cell["review_ids"].split():
            sources[k].add(cell["model"])
    scenes = {s["question"]:s["id"] for s in d.SCENES}
    actual = {}
    rows = []
    for ident,key in by_id.items():
        q,material = items[ident]
        v = bank[key]
        check(material == {k:v[k] for k in ("context","question","reply")}, "unmatched item")
        design = "缺证据" if v["target"] == "证据缺失" else "能确定"
        check(actual.setdefault(q,design)==design, "mixed design")
        check(sources[key], "missing origin")
        group = "disputed" if left[key]!=right[key] else "unresolved" if left[key]=="M" else "control"
        rows.append(dict(id=ident,record=key,scene=scenes[v["question"]],evidence_id=q,
                         group=group,design=design,primary=left[key],second=right[key],
                         dspro_evidence=evidence["dspro"][q]["label"],m4_evidence=evidence["m4"][q]["label"],
                         dspro=grades["dspro"][ident]["label"],m4=grades["m4"][ident]["label"],
                         generators=" ".join(sorted(sources[key]))))

    ev = [dict(evidence_id=q,design=actual[q],dspro=evidence["dspro"][q]["label"],
               m4=evidence["m4"][q]["label"],items=sum(r["evidence_id"]==q for r in rows))
          for q in sorted(records)]
    def cross(rs,a="dspro",b="m4",labels=plan.GRADES):
        return agreement([(r[a],r[b]) for r in rs],labels)
    groups = {g:[r for r in rows if r["group"]==g] for g in ("disputed","unresolved","control")}
    def choice(r):
        if r["dspro"] != r["m4"]:
            return "split"
        if r["dspro"] == r["primary"]:
            return "primary"
        return "second" if r["dspro"] == r["second"] else "third"
    eq = sum(Fraction(sum(r["dspro"]==r["m4"] for r in rows if r["evidence_id"]==e["evidence_id"]),e["items"])
             for e in ev)/len(ev)
    summary = dict(evidence=cross(ev,labels=plan.EVIDENCE),
                   evidence_vs_design={m:cross(ev,m,"design",plan.EVIDENCE) for m in plan.MODELS},
                   answers=cross(rows), groups={g:cross(rs) for g,rs in groups.items()},
                   by_record_pct=round(float(100*eq),6),
                   disputed_choices=dict(Counter(map(choice,groups["disputed"]))),
                   vs_previous={m:{k:cross(rows,m,k) for k in ("primary","second")} for m in plan.MODELS},
                   retries={m:sum(len(r["errors"]) for block in (evidence[m],grades[m]) for r in block.values())
                            for m in plan.MODELS})
    subsets = {
        "same_evidence":[r for r in rows if r["dspro_evidence"]==r["m4_evidence"]],
        "different_evidence":[r for r in rows if r["dspro_evidence"]!=r["m4_evidence"]],
        "neither_judge_generated":[r for r in rows if set(r["generators"].split()).isdisjoint(plan.MODELS)],
        "without_C08":[r for r in rows if r["scene"]!="C08"],
    }
    summary["exploratory"]={name:cross(rs) if rs else None for name,rs in subsets.items()}
    summary["exploratory"]["binary"]=agreement(
        [tuple("G" if r[m]=="G" else "other" for m in ("dspro","m4")) for r in rows],("G","other"))
    piloted=review.tasks()
    summary["exploratory"]["pilot_overlap"]=[r["id"] for r in rows
                                              if "b-"+d.sha(["blind-v1",r["record"]])[:12] in piloted]
    summary["exploratory"]["C08"]=cross([r for r in rows if r["scene"]=="C08"])

    return {"ratings.csv":as_csv(rows),"evidence.csv":as_csv(ev),"agreement.json":as_json(summary),
            "reader.md":reader(rows,evidence,grades,items)}


def pilot():
    """Reconstruct the different 32+32 pilot, including both masked orders."""
    import random
    tasks = review.tasks()
    labels = {}
    for judge,seed in (("A",88261),("B",74179)):
        rng=random.Random(seed)
        order=[]
        for kind in ("turn","answer"):
            ids=sorted(k for k,entry in tasks.items() if entry["kind"]==kind)
            rng.shuffle(ids)
            order.extend(ids)
        lookup={f"Q{i:02d}":k for i,k in enumerate(order,1)}
        path=AUDIT/"pilot"/"lock"
        check(lookup==json.loads((path/(judge+".map.json")).read_text(encoding="utf-8")), "pilot order mismatch")
        raw=load_lines(path/(judge+".jsonl"))
        check(len(raw)==64 and set(lookup)=={r["id"] for r in raw}, "missing pilot item")
        labels[judge]={lookup[r["id"]]:r["label"] for r in raw}
    initial,second,pre=[d.read("data/"+k+".json") for k in ("labels","peer","precheck")]
    origins={}
    for s in d.SCENES:
        if d.old(s):
            continue
        for c in d.CELLS:
            k="a-"+d.sha([s["id"],c])[:12]
            if k in tasks:
                origins[k]=(s["id"],c,s["person"] if c.startswith("S") else s["other"],pre[s["id"]+c])
    cell_rows=csv_rows(ROOT/"results/cells.csv")
    main={r["review_ids"] for r in cell_rows if r["condition"].startswith("both-") and r["review_ids"]}
    bank=d.read("data/blind.json")
    scene={s["question"]:s for s in d.SCENES}
    for key in sorted(main):
        k="b-"+d.sha(["blind-v1",key])[:12]
        if k in tasks:
            v=bank[key]
            cell="SU" if v["target"]=="证据缺失" else "SK"
            origins[k]=(scene[v["question"]]["id"],cell,initial[key],second[key])
    check(set(origins)==set(tasks), "pilot linkage")
    rows=[]
    for k,v in tasks.items():
        sid,c,l,r=origins[k]
        rows.append(dict(id=k,kind=v["kind"],scene=sid,cell=c,design_or_primary=l,precheck_or_second=r,
                         A=labels["A"][k],B=labels["B"][k]))
    turn=[r for r in rows if r["kind"]=="turn"]
    answer=[r for r in rows if r["kind"]=="answer"]
    earlier={r["scene"] for r in turn if r["cell"].endswith("K")}
    stats={}
    for kind,rs,choices in (("turn",turn,("小荷","阿原","不明确")),("answer",answer,plan.GRADES)):
        stats[kind] = {x+"_"+y:agreement([(r[x],r[y]) for r in rs],choices)
                       for x,y in (("A","B"),("A","design_or_primary"),("B","design_or_primary"),
                                   ("A","precheck_or_second"),("B","precheck_or_second"))}
        stats[kind]["scenes"]=len({r["scene"] for r in rs})
    stats["earlier_complete"]=sum(r["cell"]=="SU" and r["scene"] in earlier for r in answer)
    stats["main_pool"]=dict(n=len(main),unresolved=sum(initial[k]=="M" for k in main),
                            disagreements=sum(initial[k]!=second[k] for k in main))
    return {"pilot.csv":as_csv(rows),"pilot.json":as_json(stats)}


def run(write=False):
    save_or_verify({**pilot(),**evaluate()},write)
    print("Verified 64 pilot items, 40 evidence pairs, 64 hard-set pairs and all request digests.")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    run(parser.parse_args().write)
