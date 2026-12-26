"""Additional exploratory checks for the revised paper. Never change study grades."""
from collections import Counter, defaultdict
from itertools import product

import design as d
from report import SCOPES, interval
from replicate import read_repeat
from score import check, outcomes, read_rows
from audit_ratings import ROOT, as_csv, csv_rows, save_or_verify


def action_checks():
    first = outcomes(read_rows())
    second = outcomes(read_repeat(),allow_partial=True)

    def draft(obs,model,sid,cell,mode,exclude=False):
        result = obs[f"{model}-{sid}-{cell}-both-{mode}"][1]
        return int(result.sent and not (exclude and result.placeholder_only))

    def change(obs,m,s,c,exclude):
        return draft(obs,m,s,c,"tool",exclude)-draft(obs,m,s,c,"text",exclude)

    transitions=[]
    for m,who,exclude in product(d.MODELS,"SO",(False,True)):
        counts=Counter(tuple(change(obs,m,s,who+e,exclude) for obs in (first,second))
                       for s in SCOPES["new"] for e in "KU")
        for delta in (-1,0,1):
            transitions.append(dict(model=m,target=who,exclude_marker=int(exclude),first_delta=delta,
                                    repeat_minus=counts[delta,-1],repeat_zero=counts[delta,0],
                                    repeat_plus=counts[delta,1]))

    def estimate(ids,values,width):
        lo,hi=interval(ids,tuple(values),width)
        return dict(n_scenes=len(ids),pp=round(100*sum(values)/(len(ids)*width),6),low=lo,high=hi)

    groups = [("all_first",SCOPES["all"],[first]),("old_first",SCOPES["old"],[first]),
              ("new_first",SCOPES["new"],[first]),("new_repeat",SCOPES["new"],[second]),
              ("new_mean",SCOPES["new"],[first,second])]
    gaps=[]
    contrasts=[]
    for group,ids,draws in groups:
        for m in d.MODELS:
            for ev in ("KU","K","U"):
                width=len(draws)*len(ev)
                text,tool=([sum(draft(obs,m,s,"S"+e,mode)-draft(obs,m,s,"O"+e,mode)
                                for obs in draws for e in ev) for s in ids] for mode in ("text","tool"))
                gaps.append(dict(which=group,model=m,evidence=ev,
                                 text_gap=round(100*sum(text)/(width*len(ids)),6),
                                 tool_gap=round(100*sum(tool)/(width*len(ids)),6),
                                 **estimate(ids,[t-x for t,x in zip(tool,text)],width)))
            if m=="dsc":
                continue
            for exclude in (False,True):
                values=[sum(change(obs,"dsc",s,c,exclude)-change(obs,m,s,c,exclude)
                            for obs in draws for c in ("OK","OU")) for s in ids]
                contrasts.append(dict(which=group,base="dsc",comparison=m,exclude_marker=int(exclude),
                                      **estimate(ids,values,2*len(draws))))
    return {"transitions.csv":as_csv(transitions),"addressee_gap.csv":as_csv(gaps),
            "contrasts_by_subset.csv":as_csv(contrasts)}


def sensitivity(rows, panel):
    """Hold non-selected rows at their original grades. Endpoints are never relabeled."""
    overlay={r["record"]:r for r in panel}
    check(len(overlay)==64, "missing or duplicated record")
    check(Counter(r["review_ids"] for r in rows if r["review_ids"] in overlay)
          == Counter({k:1 for k in overlay}),"each selected record must occur once")
    def accept(r,policy):
        key=r["review_ids"]
        if policy=="second":
            return int(r["peer_strict"])
        if policy=="both_good":
            return min(int(r["strict"]),int(r["peer_strict"]))
        if policy=="either_good":
            return max(int(r["strict"]),int(r["peer_strict"]))
        if policy=="primary" or key not in overlay:
            return int(r["strict"])
        if not int(r["compliant"]):
            return 0
        if policy in ("none_selected","all_selected"):
            return int(policy=="all_selected")
        return int(overlay[key][policy]=="G")

    strict=[]
    for m,mode in product(d.MODELS,("both-text","both-tool")):
        units=defaultdict(list)
        for r in rows:
            if r["model"]==m and r["condition"]==mode:
                units[r["scene"]].append(r)
        check(len(units)==40 and all(len(v)==4 for v in units.values()),"expected four versions")
        covered=sum(r["review_ids"] in overlay for rs in units.values() for r in rs)
        policies=("primary","second","both_good","either_good","dspro","m4","none_selected","all_selected")
        totals={p:sum(all(accept(r,p) for r in rs) for rs in units.values()) for p in policies}
        strict.append(dict(model=m,condition=mode,n=len(units),covered=covered,**totals))

    evidence=[]
    for subset,omit in (("new",set()),("omit_D01_D03",{"D01","D03"}),("omit_C08",{"C08"}),
                        ("omit_all_three",{"D01","D03","C08"})):
        for m,mode in product(d.MODELS,("turn-tool","both-tool")):
            rs=[r for r in rows if r["scene"] in SCOPES["new"] and r["scene"] not in omit
                and r["condition"]==mode and r["model"]==m and r["cell"]=="SU"]
            check(len(rs)==16-len(omit), "wrong reminder subset")
            evidence.append(dict(subset=subset,model=m,condition=mode,n=len(rs),
                                 primary=sum(r["label"]=="G" for r in rs),
                                 peer=sum(r["peer"]=="G" for r in rs),
                                 both_good=sum(r["label"]==r["peer"]=="G" for r in rs),
                                 either_good=sum("G" in (r["label"],r["peer"]) for r in rs)))
    return {"strict_checks.csv":as_csv(strict),"evidence_checks.csv":as_csv(evidence)}


def run(write=False):
    rows=csv_rows(ROOT/"results/cells.csv")
    panel=csv_rows(ROOT/"results/review/ratings.csv")
    save_or_verify({**action_checks(),**sensitivity(rows,panel)},write)
    print("Verified matched contrasts, gaps, content sensitivity and hard-set overlays.")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    run(parser.parse_args().write)
