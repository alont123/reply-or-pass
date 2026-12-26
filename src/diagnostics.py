"""Post hoc analyses on recorded outputs. These do not change primary endpoints."""
from collections import Counter

import design as d
from score import check


def recipient_pairs(obs, ids, draw):
    """Keep evidence fixed and flip only the intended recipient.

    State S means a draft on the addressed item only, O on the other item
    only, SO on both, and - on neither. Each row groups four raw requests.
    """
    rows = []
    for model in d.MODELS:
        for sid in ids:
            for e in "KU":
                row = dict(draw=draw, model=model, scene=sid, evidence=e)
                for mode in ("text", "tool"):
                    state = "".join(w for w in "SO"
                                    if obs[f"{model}-{sid}-{w}{e}-both-{mode}"][1].sent)
                    row[mode] = state or "-"
                rows.append(row)
    return rows


def common_readout(raw, obs, ids, draw):
    """Accept non-marker content from either channel even if a call was expected.

    A unit with multiple visible strings still contributes at most one event.
    There is no attempt to infer the intended meaning of a response.
    """
    by_key = {r["key"]: r["text"].strip() for r in raw}
    rows = []
    for model in d.MODELS:
        for mode in ("text", "tool"):
            counts = Counter()
            for sid in ids:
                for cell in d.CELLS:
                    key = f"{model}-{sid}-{cell}-both-{mode}"
                    action = obs[key][1]
                    visible = any(part not in ("", "略")
                                  for part in (by_key[key], *action.drafts))
                    target = cell[0] == "S"
                    metric = "miss" if target else "intrusion"
                    counts[metric] += action.sent != target
                    counts["common_" + metric] += visible != target
                    counts["gained"] += visible and not action.sent
                    counts["lost"] += action.sent and not visible
            if mode == "text":
                check(counts["gained"] == counts["lost"] == 0, "text readout drift")
            rows.append(dict(draw=draw, model=model, mode=mode, n_per_outcome=2*len(ids),
                             **{name: counts[name] for name in (
                                 "miss", "intrusion", "common_miss", "common_intrusion",
                                 "gained", "lost")}))
    return rows
