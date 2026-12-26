"""Short-interval repeat and explicitly exploratory, paired diagnostics."""
from collections import Counter
import hashlib
import json
import sys

import design as d
import diagnostics
from score import check, outcomes, read_rows

sys.path.insert(0, str(d.ROOT / "replication"))
import draw

ROOT = d.ROOT / "replication"
ENDPOINTS = ("miss", "intrusion", "plain_intrusion", "all_actions")


def verify_plan():
    for line in (ROOT / "draw.sha256").read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ", 1)
        check(rel in {"plan.md", "draw.py", "manifest.jsonl"}, "unexpected draw entry")
        check(digest == hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), rel)
    manifest = (ROOT / "manifest.jsonl").read_text(encoding="utf-8")
    check(draw.manifest() == manifest, "ordered repeat requests differ from plan")
    return {r["key"]: r["sha"] for r in map(json.loads, manifest.splitlines())}


def read_repeat():
    return [json.loads(l) for l in (ROOT / "responses.jsonl").read_text(encoding="utf-8").splitlines()]


def cluster(obs, model, sid, mode, metric):
    cells = {c: obs[f"{model}-{sid}-{c}-both-{mode}"][1] for c in d.CELLS}
    if metric == "miss":
        return sum(not cells[c].sent for c in ("SK", "SU"))
    if metric == "intrusion":
        return sum(cells[c].sent for c in ("OK", "OU"))
    if metric == "plain_intrusion":
        return sum(cells[c].sent and not cells[c].placeholder_only for c in ("OK", "OU"))
    if metric == "all_actions":
        return int(all(a.sent == (c[0] == "S") for c, a in cells.items()))
    raise ValueError(metric)


def changes(obs, model, ids, metric):
    left, right = [[cluster(obs, model, sid, mode, metric) for sid in ids]
                   for mode in ("text", "tool")]
    return sum(left), sum(right), tuple(y - x for x, y in zip(left, right))


def repeat_results(a, b, ids, interval):
    rows = []
    for m in d.MODELS:
        for metric in ENDPOINTS:
            width = 1 if metric == "all_actions" else 2
            n = width * len(ids)
            x, y, first = changes(a, m, ids, metric)
            u, v, second = changes(b, m, ids, metric)
            combined = tuple(i + j for i, j in zip(first, second))
            low, high = interval(ids, combined, 2 * width)
            rows.append(dict(model=m, metric=metric, n_per_draw=n, first_text=x, first_tool=y,
                             repeat_text=u, repeat_tool=v, mean_delta_pp=round(sum(combined) * 50 / n, 3),
                             low_pp=low, high_pp=high))
    return rows


def stability(a, b, ids):
    rows = []
    for model in d.MODELS:
        for mode in ("text", "tool"):
            for who in "SO":
                pairs = Counter()
                for sid in ids:
                    for evidence in "KU":
                        k = f"{model}-{sid}-{who}{evidence}-both-{mode}"
                        pairs[a[k][1].sent, b[k][1].sent] += 1
                flips = pairs[False, True] + pairs[True, False]
                rows.append(dict(model=model, mode=mode, who=who, n=sum(pairs.values()),
                                 absent_both=pairs[False, False], gained=pairs[False, True],
                                 lost=pairs[True, False], present_both=pairs[True, True],
                                 flips=flips, flip_pct=round(flips * 100 / sum(pairs.values()), 3)))
    return rows


def contrasts(first, ids, interval):
    """Difference of within-scenario changes. No independence assumption across models."""
    rows = []
    for metric in ("miss", "intrusion", "plain_intrusion"):
        _, _, base = changes(first, "dsc", ids, metric)
        for other in ("dspro", "m31", "m4"):
            _, _, alternative = changes(first, other, ids, metric)
            values = tuple(x - y for x, y in zip(base, alternative))
            low, high = interval(ids, values, 2)
            rows.append(dict(first="dsc", second=other, metric=metric, n_scenes=len(ids),
                             contrast_pp=round(50 * sum(values) / len(ids), 3),
                             low_pp=low, high_pp=high, positive=sum(v > 0 for v in values),
                             equal=values.count(0), negative=sum(v < 0 for v in values)))
    return rows


def calculate(first, second, scopes, interval, render_csv):
    planned = verify_plan()
    check(len(planned) == 512, "expected 512 planned units")
    check({r["key"]: r["sha"] for r in second} == planned, "repeat request drift")
    check({r["key"]: r["sha"] for r in first if r["key"] in planned} == planned, "original drift")
    a, b = outcomes(first), outcomes(second, allow_partial=True)
    check(len(b) == 512, "repeat incomplete")
    check(all(v.complete for j, v in b.values()), "incomplete generations require a separate report")
    pairs, readout = [], []
    for phase, raw, obs, ids in (("first", first, a, scopes["all"]),
                                 ("repeat", second, b, scopes["new"])):
        pairs.extend(diagnostics.recipient_pairs(obs, ids, phase))
        readout.extend(diagnostics.common_readout(raw, obs, ids, phase))
    return {
        "recipient_pairs.csv": render_csv(pairs),
        "readout.csv": render_csv(readout),
        "repeat.csv": render_csv(repeat_results(a, b, scopes["new"], interval)),
        "stability.csv": render_csv(stability(a, b, scopes["new"])),
        "contrasts.csv": render_csv(contrasts(a, scopes["all"], interval)),
    }


if __name__ == "__main__":
    from report import SCOPES, csv_text, interval
    for name, content in calculate(read_rows(), read_repeat(), SCOPES, interval, csv_text).items():
        print(name)
        print(content, end="")
