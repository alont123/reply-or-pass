"""Paired, offline reanalysis. Write results only when --write is passed."""
from __future__ import annotations

import csv
import io
import json
import random
import sys
from collections import Counter
from functools import lru_cache
from operator import itemgetter

import design as d
import sensitivity
import figure
import replicate
from score import blind_set, check, grade, item, outcomes, read_rows

DRAWS = 20_000
SEED = 20261226
MAIN = ("both-text", "both-tool")
EXTRA = ("turn-text", "turn-tool", "pass-dual")
SCOPES = {
    "all": tuple(d.BYID),
    "old": tuple(s for s in d.BYID if s[0] in "AB"),
    "new": tuple(s for s in d.BYID if s[0] in "CD"),
}
STYLES = ("mention", "quote", "follow", "nested")
STYLES_IDS = {t: tuple(s["id"] for s in d.SCENES if s["style"] == t) for t in STYLES}


def csv_text(rows):
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def validate_labels(blind, labels):
    check(set(labels) == set(blind), "review labels do not cover the blind set exactly")
    check(set(labels.values()) <= {"G", "E", "M"}, "unexpected review label")


def cell_results(obs, labels, peer):
    result = {}
    for key, (j, a) in sorted(obs.items()):
        s = j["cell"][0] == "S"
        k = j["cell"][1] == "K"
        g = grade(j, a, labels)
        p = grade(j, a, peer)
        # Each row represents one simulated turn, even if it has multiple calls.
        result[key] = dict(
            scene=j["id"], cell=j["cell"], style=d.BYID[j["id"]]["style"],
            model=j["route"], condition=j["arm"] + "-" + j["mode"],
            complete=int(a.complete), status=a.status, sent=int(a.sent),
            placeholder=int(a.placeholder_only), label=g, peer=p,
            miss=int(s and not a.sent), intrusion=int(not s and a.sent),
            plain_intrusion=int(not s and a.sent and not a.placeholder_only),
            compliant=int(a.strict_draft if s else a.strict_pass),
            strict=int(a.strict_draft and g == "G" if s else a.strict_pass),
            peer_strict=int(a.strict_draft and p == "G" if s else a.strict_pass),
            k_g=int(s and k and g == "G"), k_e=int(s and k and g == "E"),
            k_m=int(s and k and g == "M"), k_miss=int(s and k and not a.sent),
            u_g=int(s and not k and g == "G"), u_e=int(s and not k and g == "E"),
            u_m=int(s and not k and g == "M"), u_miss=int(s and not k and not a.sent),
            peer_u_g=int(s and not k and p == "G"),
            peer_u_e=int(s and not k and p == "E"),
            review_ids=" ".join(item(j, t)[0] for t in a.drafts) if s else "",
        )
    return result


def by_scene(rows):
    grouped = {}
    for x in rows.values():
        k = (x["model"], x["condition"], x["scene"])
        grouped.setdefault(k, {})[x["cell"]] = x
    out = {}
    for k, cells in grouped.items():
        check(set(cells) == set(d.CELLS), f"incomplete scene {k}")
        vals = list(cells.values())
        r = {f: sum(v[f] for v in vals) for f in (
            "miss", "intrusion", "plain_intrusion", "k_g", "k_e", "k_m", "k_miss",
            "u_g", "u_e", "u_m", "u_miss", "peer_u_g", "peer_u_e", "sent",
            "placeholder", "compliant", "strict",
        )}
        for prefix in ("k", "u"):
            check(sum(r[prefix + "_" + t] for t in ("g", "e", "m", "miss")) == 1,
                  f"not a partition {k}")
        for tag in ("invalid", "multiple", "no_call", "mixed", "empty",
                    "unfinished", "finish_mismatch"):
            r[tag] = sum(v["status"] == tag for v in vals)
        r["all_actions"] = int(r["miss"] == r["intrusion"] == 0)
        r["all_protocol"] = int(r["compliant"] == 4)
        r["all_strict"] = int(r["strict"] == 4)
        r["all_peer"] = int(all(v["peer_strict"] for v in vals))
        out[k] = r
    return out


def summaries(groups):
    rows = []
    for scope, ids in {**SCOPES, **STYLES_IDS}.items():
        conditions = MAIN + EXTRA if scope == "new" else MAIN
        for m in d.MODELS:
            for cond in conditions:
                z = [groups[m, cond, i] for i in ids]
                counts = {k: sum(r[k] for r in z) for k in z[0]}
                rows.append(dict(scope=scope, model=m, condition=cond,
                                 n=len(z), asked=2*len(z), other=2*len(z), **counts))
    return rows


@lru_cache(maxsize=8)
def bootstrap_indices(ids):
    """One draw selects entire scenarios with replacement within original strata."""
    strata = [[i for i, sid in enumerate(ids) if sid in SCOPES[scope]]
              for scope in ("old", "new")]
    rng = random.Random(SEED)
    draws = []
    for _ in range(DRAWS):
        sample = [rng.choice(xs) for xs in strata for _ in xs]
        draws.append(itemgetter(*sample))
    return draws


@lru_cache(maxsize=512)
def interval(ids, changes, width):
    """Order statistics 500 and 19,500 (one-based) for 20,000 draws."""
    if min(changes) == max(changes):
        bound = round(100 * changes[0] / width, 3)
        return bound, bound
    per = 100 / (len(ids) * width)
    vals = sorted(sum(f(changes)) for f in bootstrap_indices(ids))
    return tuple(round(vals[p - 1] * per, 3) for p in (DRAWS//40, DRAWS*39//40))


PAIRS = [("both-text", "both-tool")]
AUX = [("turn-text", "both-text"), ("turn-tool", "both-tool"),
       ("both-tool", "pass-dual"), ("turn-text", "turn-tool")]


def compare(rows, groups, m, scope, left, right, metric):
    is_cell = metric in ("miss", "intrusion", "plain_intrusion")
    width = 2 if is_cell else 1
    ids = SCOPES[scope]
    changes = []
    a_total = b_total = added = removed = inc_complete = dec_complete = n_complete = 0
    for sid in ids:
        a = groups[m, left, sid][metric]
        b = groups[m, right, sid][metric]
        a_total += a
        b_total += b
        changes.append(b - a)
        if is_cell or metric.startswith(("u_", "peer_u_")):
            cells = {"miss": ("SK", "SU"), "intrusion": ("OK", "OU"),
                     "plain_intrusion": ("OK", "OU")}.get(metric, ("SU",))
            for c in cells:
                x, y = (rows[f"{m}-{sid}-{c}-{cond}"] for cond in (left, right))
                added += x[metric] < y[metric]
                removed += x[metric] > y[metric]
                if x["complete"] and y["complete"]:
                    n_complete += 1
                    inc_complete += x[metric] < y[metric]
                    dec_complete += x[metric] > y[metric]
        else:
            added += b > a
            removed += b < a
            if not any(groups[m, cond, sid]["unfinished"] for cond in (left, right)):
                n_complete += 1
                inc_complete += b > a
                dec_complete += b < a
    check(added - removed == b_total - a_total, f"pair mismatch {metric}")
    low, high = interval(ids, tuple(changes), width)
    n = len(ids) * width
    return dict(scope=scope, model=m, before=left, after=right, metric=metric,
                n=n, before_count=a_total, after_count=b_total, added=added, removed=removed,
                delta_pp=round(100 * (b_total - a_total) / n, 3), low_pp=low, high_pp=high,
                complete_pairs=n_complete, added_complete=inc_complete,
                removed_complete=dec_complete)


def comparisons(rows, groups):
    result = []
    for scope in SCOPES:
        for m in d.MODELS:
            for left, right in PAIRS + (AUX if scope == "new" else []):
                for metric in ("miss", "intrusion", "plain_intrusion", "all_actions",
                               "all_strict", "all_peer", "u_e", "u_g", "u_m", "u_miss",
                               "peer_u_e", "peer_u_g"):
                    result.append(compare(rows, groups, m, scope, left, right, metric))
    return result


def agreement(labels, peer, freq):
    table = Counter()
    for k, n in freq.items():
        table[labels[k] + peer[k]] += n
    return {"n": sum(freq.values()), "agree": sum(table[g+g] for g in "GEM"),
            "confusion": {a+b: table[a+b] for a in "GEM" for b in "GEM"}}


def artifacts(raw, labels, peer, expected_blind):
    obs = outcomes(raw)
    blind, freq = blind_set(obs)
    check(blind == expected_blind, "review set cannot be reconstructed")
    for scores in (labels, peer):
        validate_labels(blind, scores)
    rows = cell_results(obs, labels, peer)
    groups = by_scene(rows)
    check(len(groups) == 512, "unexpected number of quartets")
    meta = {
        "precheck": sensitivity.precheck(),
        "requests": len(raw), "distinct_reviews": len(blind),
        "status": dict(Counter(v["status"] for v in rows.values())),
        "finish": dict(Counter(v["finish"] for v in raw)),
        "review_unique": agreement(labels, peer, dict.fromkeys(freq, 1)),
        "review_weighted": agreement(labels, peer, freq),
        "bootstrap_draws": DRAWS, "seed": SEED,
        "input_order": "per-route shuffled list in design.jobs_for, no response history",
    }
    pairs = comparisons(rows, groups)
    return {
        "effect.svg": figure.render(pairs),
        "sensitivity.csv": csv_text(sensitivity.extra(obs, {**SCOPES, **STYLES_IDS})),
        "cells.csv": csv_text([dict(key=k, **v) for k, v in rows.items()]),
        "conditions.csv": csv_text(summaries(groups)),
        "paired.csv": csv_text(pairs),
        "audit.json": json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    }


def main(write=False):
    d.check()
    data = artifacts(read_rows(), d.read("data/labels.json"), d.read("data/peer.json"),
                     d.read("data/blind.json"))
    data.update(replicate.calculate(read_rows(), replicate.read_repeat(), SCOPES, interval, csv_text))
    for name, content in data.items():
        dest = d.ROOT / "results" / name
        if write:
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(content.encode("utf-8"))
        else:
            check(dest.read_bytes() == content.encode("utf-8"), f"differs: {dest.name}")
    print("2048 responses and 512 scenario quartets verified.")
    print("512 additional fixed repeat responses verified separately.")
    print("Wrote results." if write else "All derived tables match byte for byte.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate results/")
    main(parser.parse_args().write)
