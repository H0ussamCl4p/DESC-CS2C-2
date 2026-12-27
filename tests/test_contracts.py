import csv
import json
import re
import unittest
from pathlib import Path

EXAMPLES = Path(__file__).parent.parent / "contracts" / "examples"
WINDOW_ID = re.compile(r"[a-z0-9-]+:[a-z0-9.-]+:\d{4}-\d\d-\d\dT\d\d:\d\d:00Z")
SCENARIOS = {"L1", "L2", "L3", "L4", "L5", "A1", "A2", "A3", "A4"}


def read_csv(name):
    with open(EXAMPLES / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_jsonl(name):
    with open(EXAMPLES / name, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


class ContractsTest(unittest.TestCase):
    def test_labels(self):
        for row in read_csv("labels.csv"):
            self.assertRegex(row["window_id"], WINDOW_ID)
            self.assertIn(row["scenario_id"], SCENARIOS)
            expected = "1" if row["scenario_id"].startswith("A") else "0"
            self.assertEqual(row["label"], expected)

    def test_features(self):
        for row in read_csv("features.csv"):
            self.assertRegex(row["window_id"], WINDOW_ID)
            ratio = int(row["n_403"]) / int(row["n_requests"])
            self.assertEqual(row["ratio_403"], f"{ratio:.4f}")

    def test_predictions(self):
        for event in read_jsonl("predictions.jsonl"):
            self.assertEqual(event["source_app"], "k8s-ml")
            self.assertRegex(event["window_id"], WINDOW_ID)
            self.assertTrue(0 <= event["score"] <= 1)
            self.assertIn(event["baseline_hit"], {"true", "false"})
            by_zone = {
                "suspicious": "alert",
                "uncertain": "alert" if event["baseline_hit"] == "true" else "no_alert",
                "benign": "no_alert",
            }
            self.assertEqual(event["decision"], by_zone[event["zone"]])

    def test_execution_log(self):
        for call in read_jsonl("execution_log.jsonl"):
            self.assertIn(call["scenario_id"], SCENARIOS)
            self.assertEqual(call["malicious"], call["scenario_id"].startswith("A"))


if __name__ == "__main__":
    unittest.main()
