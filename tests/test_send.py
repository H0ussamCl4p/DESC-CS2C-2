import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "detector" / "src"))

import send

HEADER = "window_id,score,baseline_hit\n"
WINDOW = "shop:cart-sa:2026-12-28T01:{:02d}:00Z"


class SendTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.scores = self.folder / "scores.csv"
        self.limits = self.folder / "thresholds.json"
        self.output = self.folder / "out" / "predictions.jsonl"
        self.limits.write_text('{"low": 0.2, "high": 0.7}', encoding="utf-8")

    def write(self, *rows):
        lines = "".join(f"{WINDOW.format(i)},{score},{hit}\n" for i, (score, hit) in enumerate(rows))
        self.scores.write_text(HEADER + lines, encoding="utf-8")

    def run_send(self, version="v1"):
        return send.send(self.scores, self.limits, self.output, version)

    def lines(self):
        return [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]

    def test_decisions(self):
        self.write((0.9, "false"), (0.7, "true"), (0.7, "false"), (0.2, "true"), (0.19, "true"))
        self.run_send()
        result = [(event["zone"], event["decision"]) for event in self.lines()]
        self.assertEqual(result, [
            ("suspicious", "alert"), ("uncertain", "alert"), ("uncertain", "no_alert"),
            ("uncertain", "alert"), ("benign", "no_alert"),
        ])

    def test_crossed_thresholds_use_the_middle(self):
        self.assertEqual([send.find_zone(score, 0.8, 0.4) for score in (0.59, 0.6)], ["benign", "suspicious"])

    def test_same_fields_as_the_shared_format(self):
        self.write((0.9, "false"))
        self.run_send()
        example = (ROOT / "contracts" / "examples" / "predictions.jsonl").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(list(self.lines()[0]), list(json.loads(example)))

    def test_second_run_adds_only_new_windows(self):
        self.write((0.9, "false"))
        self.run_send()
        before = self.output.read_bytes()
        self.write((0.9, "false"), (0.1, "false"))
        events, skipped = self.run_send()
        self.assertEqual((len(events), skipped), (1, 1))
        self.assertTrue(self.output.read_bytes().startswith(before))
        self.assertEqual(len(self.run_send("v2")[0]), 2)

    def test_bad_input_writes_nothing(self):
        good = f"{WINDOW.format(0)},0.9,true\n"
        bad = {
            "score nan": good + f"{WINDOW.format(1)},nan,true\n",
            "score trop grand": good + f"{WINDOW.format(1)},1.2,true\n",
            "score vide": good + f"{WINDOW.format(1)},,true\n",
            "ligne incomplète": good + f"{WINDOW.format(1)}\n",
            "baseline": good + f"{WINDOW.format(1)},0.5,True\n",
            "fenêtre": good + "shop:cart-sa:2026-12-28T01:15:30Z,0.5,true\n",
            "double": good + good,
        }
        for name, content in bad.items():
            with self.subTest(name):
                self.scores.write_text(HEADER + content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.run_send()
                self.assertFalse(self.output.exists())

    def test_incomplete_output_is_not_extended(self):
        self.write((0.9, "false"))
        self.output.parent.mkdir()
        self.output.write_text('{"window_id":', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.run_send()
        self.assertEqual(self.output.read_text(encoding="utf-8"), '{"window_id":')


if __name__ == "__main__":
    unittest.main()
