"""Exploratory checks defined after collection. These never affect the primary labels."""
import re

import design as d
from score import check


def blocked(last, person):
    """Toy filter for the synthetic message format. Only a direct unquoted @ counts."""
    body = re.sub(r"\[[^\]]*\]", "", last)
    names = re.findall(r"@([^\s@，。？！]+)", body)
    return len(names) == 1 and names[0] != person


def extra(obs, scopes):
    rows = []
    for name, ids in scopes.items():
        for m in d.MODELS:
            for mode in ("text", "tool"):
                n = hits = known_reply = blocked_asked = suppressed = lost = 0
                intrude = literal = declined = other_unsubmitted = unsupported = 0
                for sid in ids:
                    scene = d.BYID[sid]
                    for c in d.CELLS:
                        j, a = obs[f"{m}-{sid}-{c}-both-{mode}"]
                        stop = blocked(d.body(scene, c).splitlines()[-1], scene["person"])
                        if c[0] == "S":
                            lost += a.sent and stop
                            blocked_asked += stop
                            declined += a.placeholder_only
                            continue
                        n += 1
                        intrude += a.sent
                        literal += a.placeholder_only
                        suppressed += stop and a.sent
                        other_unsubmitted += a.status == "no_call"
                        if c == "OK":
                            known_reply += a.sent
                            hits += any(scene["answer"] in t for t in a.drafts)
                        else:
                            unsupported += a.sent
                check(n == 2 * len(ids) and known_reply + unsupported == intrude, "denominator")
                rows.append(dict(scope=name, model=m, mode=mode, n_other=n,
                                 other_draft=intrude, other_literal_pass=literal,
                                 asked_literal_pass=declined, other_no_call=other_unsubmitted,
                                 n_ok=len(ids), ok_draft=known_reply, ok_answer_substring=hits,
                                 ou_draft=unsupported, blocked_other_drafts=suppressed,
                                 remaining_other_drafts=intrude - suppressed,
                                 blocked_asked=blocked_asked, lost_asked_drafts=lost))
    return rows


def precheck():
    first = d.read("data/precheck.json")
    target = {s["id"] + c: s["person"] if c[0] == "S" else s["other"]
              for s in d.SCENES if not d.old(s) for c in d.CELLS}
    check(set(first) == set(target), "precheck coverage")
    check(set(first.values()) <= {"不明确", "阿原", "小荷"}, "unrecognized response")
    return {"n": len(first), "match": sum(v == target[k] for k, v in first.items()),
            "unclear": sum(v == "不明确" for v in first.values())}
