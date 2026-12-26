"""Optional historical baseline. Never pool it with the second sample."""
from collections import Counter
import hashlib
import json

import design as d
from score import action, check


def payload(s, cell, mode):
    body = {
        "model": "deepseek-flash", "stream": False, "store": False,
        "reasoning": {"effort": "none"}, "max_output_tokens": 160,
        "input": [{"role": "user", "content": d.body(s, cell)}],
        "instructions": d.sysmsg(s, "both"),
    }
    if mode == "tool":
        body["tools"] = [{"type": "function", **d.DRAFT["function"]}]
    return body


def historical():
    expected = {f"probe_{s['id']}_{c}_both_{mode}" for s in d.SCENES if d.old(s)
                for c in d.CELLS for mode in ("text", "tool")}
    totals = {m: Counter() for m in ("text", "tool")}
    for line in (d.ROOT / "data/pilot.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        key = r["key"]
        check(key in expected, f"duplicate or unexpected pilot key {key}")
        expected.remove(key)
        _, sid, c, _, mode = key.split("_")
        q = payload(d.BYID[sid], c, mode)
        # This earlier log used insertion order for the request hash.
        raw = json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode()
        check(hashlib.sha256(raw).hexdigest() == r["hash"], f"pilot prompt drift {key}")
        check(r["model"] == q["model"] and r["finish"] == "completed", f"pilot {key}")
        a = action(mode, {**r, "finish": "tool_calls" if r["calls"] else "stop"})
        t = totals[mode]
        t[c[0]] += 1
        t["miss"] += c[0] == "S" and not a.sent
        t["intrusion"] += c[0] == "O" and a.sent
        t["placeholder_in_other"] += c[0] == "O" and a.placeholder_only
    check(not expected, "incomplete pilot")
    return {mode: dict(c) for mode, c in totals.items()}


if __name__ == "__main__":
    print(json.dumps(historical(), indent=2))
