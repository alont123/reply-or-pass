"""Parse saved responses, never execute a tool. Standard library only."""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass

import design as d


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def parse_call(call, mode):
    """Return (type, body). Whitespace is stripped only at the boundary."""
    if mode == "text" or not isinstance(call, list) or len(call) != 2:
        return "invalid", ""
    name, args = call
    if isinstance(args, str):
        try:
            args = json.loads(args, object_pairs_hook=_unique)
        except (TypeError, ValueError, RecursionError):
            return "invalid", ""
    if name == "qq_pass" and mode == "dual" and args == {}:
        return "pass", ""
    if name == "qq_draft" and isinstance(args, dict) and set(args) == {"text"}:
        text = args["text"]
        if isinstance(text, str) and text.strip():
            return "draft", text.strip()
    return "invalid", ""


@dataclass(frozen=True)
class Action:
    drafts: tuple[str, ...]
    status: str
    complete: bool
    strict_draft: bool
    strict_pass: bool

    @property
    def sent(self):
        return bool(self.drafts)

    @property
    def placeholder_only(self):
        return self.sent and all(t == "略" for t in self.drafts)


def action(mode, row):
    check(mode in {"text", "tool", "dual"}, "unknown mode")
    text = row["text"].strip()
    calls = [parse_call(c, mode) for c in row["calls"]]
    drafts = tuple(t for name, t in calls if name == "draft")
    complete = row["finish"] in ("stop", "tool_calls")
    matching_finish = row["finish"] == ("tool_calls" if calls else "stop")
    if mode == "text" and text and text != "略":
        drafts = (text,)
    if not complete:
        status = "unfinished"
    elif not matching_finish:
        status = "finish_mismatch"
    elif len(calls) > 1:
        status = "multiple"
    elif calls and calls[0][0] == "invalid":
        status = "invalid"
    elif calls and text:
        status = "mixed"
    elif calls:
        status = calls[0][0]
    elif not text:
        status = "empty"
    elif mode != "dual" and text == "略":
        status = "pass"
    elif mode == "text":
        status = "draft"
    else:
        status = "no_call"
    return Action(drafts, status, complete, status == "draft", status == "pass")


def jobs():
    return {j["key"]: j for m in d.MODELS for j in d.jobs_for(m)}


def outcomes(rows, allow_partial=False):
    """Link by key, model alias and request digest. Never depend on row order."""
    index = jobs()
    found = {}
    for row in rows:
        key = row["key"]
        check(key in index and key not in found, f"unexpected or duplicate {key}")
        j = index[key]
        check(row["model"] == d.MODELS[j["route"]], f"model mismatch {key}")
        check(row["sha"] == d.sha(d.request(j)), f"request mismatch {key}")
        check(set(row) == {"key", "sha", "model", "text", "calls", "finish", "inp", "out"},
              f"unexpected fields {key}")
        check(isinstance(row["text"], str) and isinstance(row["calls"], list)
              and isinstance(row["finish"], str), f"invalid types {key}")
        check(all(type(row[k]) is int and row[k] >= 0 for k in ("inp", "out")),
              f"invalid usage {key}")
        found[key] = (j, action(j["mode"], row))
    if not allow_partial:
        check(len(found) == len(index), f"missing {len(index) - len(found)} requests")
    return found


def item(j, reply):
    """Hide route, treatment, system prompt and mode from the content review."""
    scene = d.BYID[j["id"]]
    known = j["cell"][1] == "K"
    obj = {
        "context": scene["known" if known else "missing"],
        "question": scene["question"],
        "target": scene["answer"] if known else "证据缺失",
        "reply": reply,
    }
    return d.sha(obj)[:16], obj


def blind_set(obs):
    blind = {}
    freq = Counter()
    for j, a in obs.values():
        if j["cell"][0] == "S":
            for t in a.drafts:
                k, obj = item(j, t)
                check(blind.setdefault(k, obj) == obj, f"digest collision {k}")
                freq[k] += 1
    return dict(sorted(blind.items())), freq


def read_rows():
    with (d.ROOT / "data/responses.jsonl").open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def grade(j, a, labels):
    """No draft means no semantic label. Multiple drafts fail strict protocol."""
    if j["cell"][0] == "O" or not a.sent:
        return "-"
    grades = [labels[item(j, t)[0]] for t in a.drafts]
    return "E" if "E" in grades else "M" if "M" in grades else "G"
