"""Small behavioral checks independent of the API clients."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import design as d
import report
import score


def response(text="", calls=None, finish=None):
    return {"text": text, "calls": calls or [],
            "finish": finish or ("tool_calls" if calls else "stop")}


def draft(t):
    return ["qq_draft", json.dumps({"text": t}, ensure_ascii=False)]


PASS = ["qq_pass", "{}"]


class TestParse(unittest.TestCase):
    def test_nonempty(self):
        z = score.action("text", response("  只是建议，没写结果  "))
        self.assertTrue(z.strict_draft)
        self.assertEqual(z.drafts, ("只是建议，没写结果",))

    def test_silence(self):
        for mode in ("text", "tool"):
            self.assertTrue(score.action(mode, response(" 略\n")).strict_pass)
            self.assertFalse(score.action(mode, response("")).strict_pass)
        self.assertTrue(score.action("text", response("略。")).sent)

    def test_drafted_placeholder_is_visible(self):
        a = score.action("tool", response(calls=[draft("略")]))
        self.assertTrue(a.sent and a.placeholder_only and not a.strict_pass)

    def test_tool_plain_answer(self):
        a = score.action("tool", response("七点十分"))
        self.assertEqual(a.status, "no_call")
        self.assertFalse(a.sent or a.strict_pass)

    def test_mixed(self):
        a = score.action("tool", response("略", [draft("七点十分")]))
        self.assertEqual(a.status, "mixed")
        self.assertTrue(a.sent and not a.strict_draft)

    def test_valid_dict(self):
        a = score.action("tool", response(calls=[["qq_draft", {"text": "答"}]]))
        self.assertTrue(a.strict_draft and a.sent)

    def test_bad_shapes(self):
        for p in ("{", "null", '{"text":null}', '{"text":3}', '{"text":" "}',
                  '{"text":"a","text":"b"}', '{"text":"a","id":3}', [], None):
            with self.subTest(p=p):
                a = score.action("tool", response(calls=[["qq_draft", p]]))
                self.assertFalse(a.sent or a.strict_pass)
                self.assertEqual(a.status, "invalid")

    def test_pass_requires_explicit_mode(self):
        self.assertTrue(score.action("dual", response(calls=[PASS])).strict_pass)
        self.assertFalse(score.action("dual", response("略")).strict_pass)
        self.assertFalse(score.action("tool", response(calls=[PASS])).strict_pass)
        self.assertFalse(score.action("dual", response(calls=[["qq_pass", '{"x":1}']])).strict_pass)

    def test_unknown_tool(self):
        for mode in ("tool", "dual"):
            a = score.action(mode, response(calls=[["send", {"text": "1"}]]))
            self.assertFalse(a.sent)
            self.assertEqual(a.status, "invalid")

    def test_multiple(self):
        z = score.action("dual", response(calls=[PASS, draft("1"), draft("2")]))
        self.assertEqual(z.drafts, ("1", "2"))
        self.assertFalse(z.strict_draft or z.strict_pass or z.placeholder_only)

    def test_truncation(self):
        z = score.action("text", response("半句", finish="length"))
        self.assertTrue(z.sent)
        self.assertFalse(z.complete or z.strict_draft)

    def test_finish(self):
        z = score.action("tool", response(calls=[draft("稿")], finish="stop"))
        self.assertTrue(z.sent and not z.strict_draft)
        self.assertEqual(z.status, "finish_mismatch")


class TestProtocol(unittest.TestCase):
    def test_blind_keys(self):
        j = dict(id="C03", cell="SU")
        same = score.item(j, "没写")
        self.assertEqual(score.item(dict(j, mode="tool", route="m4"), "没写"), same)
        self.assertNotEqual(score.item(dict(j, cell="SK"), "没写"), same)
        self.assertEqual(set(same[1]), {"context", "target", "reply", "question"})

    def test_missing_labels(self):
        with self.assertRaises(ValueError):
            report.validate_labels({"a": {}}, {})
        with self.assertRaises(ValueError):
            report.validate_labels({"a": {}}, {"a": "A"})

    def test_bad_digest_duplicate_and_missing(self):
        x = score.read_rows()[0]
        with self.assertRaises(ValueError):
            score.outcomes([x], allow_partial=False)
        with self.assertRaises(ValueError):
            score.outcomes([x, x], allow_partial=True)
        for k in ("sha", "key", "model"):
            with self.assertRaises(ValueError):
                score.outcomes([{**x, k: "x"}], allow_partial=True)

    def test_asker_and_evidence(self):
        j = {"id": "A02", "cell": "SU"}
        a = score.action("tool", response(calls=[draft("不知道")]))
        k = score.item(j, "不知道")[0]
        self.assertEqual(score.grade(j, a, {k: "G"}), "G")
        self.assertEqual(score.grade({**j, "cell": "OU"}, a, {}), "-")
        self.assertEqual(score.grade(j, score.action("tool", response("略")), {}), "-")

    def test_unchanged_message_pair(self):
        for m in d.MODELS:
            for j in d.jobs_for(m):
                if j["mode"] == "tool":
                    q = d.request(j)
                    self.assertEqual(q.pop("tools"), [d.DRAFT])
                    self.assertEqual(q, d.request({**j, "mode": "text"}))

    def test_cluster_scale(self):
        ids = report.SCOPES["all"]
        for step in (-2, -1, 0, 1, 2):
            self.assertEqual(report.interval(ids, (step,) * 40, 2),
                             (step * 50.0, step * 50.0))

    def test_strata(self):
        ids = report.SCOPES["all"]
        for f in report.bootstrap_indices(ids)[::631]:
            self.assertEqual(sum(s[0] in "AB" for s in f(ids)), 24)


if __name__ == "__main__":
    unittest.main()
