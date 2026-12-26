import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import review


class TestReview(unittest.TestCase):
    def test_offline(self):
        form = review.make_form()
        self.assertIn("default-src 'none'", form)
        for word in ["__ITEMS__", "fetch(", "http://", "https://", "DeepSeek",
                     "MiniMax", "target", "labels.json", "both-text", "both-tool"]:
            self.assertNotIn(word, form)

    def test_question_set(self):
        table = review.tasks()
        self.assertEqual(Counter(x["kind"] for x in table.values()), {"turn": 32, "answer": 32})
        self.assertEqual(len({json.dumps(x, sort_keys=True) for x in table.values()}), 64)
        for t in table.values():
            fields = ("kind", "dialogue") if t["kind"] == "turn" else ("kind", "reply", "question", "context")
            self.assertEqual(set(t), set(fields))

    def test_answer_files(self):
        answers = {k: "G" if k.startswith("b-") else "不明确" for k in review.tasks()}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            path.write_text(json.dumps(answers), encoding="utf-8")
            self.assertEqual(review.load_export(path), answers)
            k = next(iter(answers))
            answers[k] = "invalid"
            path.write_text(json.dumps(answers), encoding="utf-8")
            with self.assertRaises(ValueError):
                review.load_export(path)
            del answers[k]
            path.write_text(json.dumps(answers), encoding="utf-8")
            with self.assertRaises(ValueError):
                review.load_export(path)


if __name__ == "__main__":
    unittest.main()
