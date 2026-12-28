import csv
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "services" / "detector" / "src"), str(ROOT / "services" / "comparison-app" / "src")]

import build_data
import comparison
import send

DEMO = ROOT / "services" / "comparison-app" / "demo"
ROWS = [(10, 0, "L1", 0.1, "false"), (15, 1, "A1", 0.9, "true"), (16, 0, "L3", 0.4, "true"), (17, 1, "A4", 0.8, "false")]


def window(minute):
    return f"shop:cart-sa:2026-12-28T13:{minute:02d}:00Z"


class BuildDataTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.output = self.folder / "app"
        self.model = {**json.loads((DEMO / "model.json").read_text(encoding="utf-8")), "fictional": False}
        self.limits = {"fictional": False, "low": 0.2, "high": 0.7, "target_error": 0.05}
        self.rows = list(ROWS[1:])
        self.sent = ROWS[1:]
        self.hits = [15, 16]

    def lines(self, name, rows):
        (self.folder / name).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def build(self):
        now = datetime(2026, 12, 28, 14, 0, tzinfo=timezone.utc)
        with open(self.folder / "labels_test.csv", "w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([("window_id", "label", "scenario_id"), *((window(m), y, s) for m, y, s, *_ in self.rows)])
        with open(self.folder / "split.csv", "w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([("window_id", "part"), *((window(m), "test" if m >= 15 else "validation_b") for m, *_ in ROWS)])
        self.lines("thresholds.json", [self.limits])
        self.lines("model.json", [self.model])
        self.lines("predictions.jsonl", [send.build_event(window(m), p, hit, (0.2, 0.7), v, now)
                                         for v in ("v1", "essai") for m, y, s, p, hit in self.sent])
        self.lines("events.jsonl", [{
            "auditID": f"id-{m}", "stage": "ResponseComplete", "verb": "get",
            "requestReceivedTimestamp": f"2026-12-28T13:{m:02d}:05.000000Z",
            "user": {"username": "system:serviceaccount:shop:cart-sa"},
            "objectRef": {"resource": "secrets", "namespace": "shop", "name": "db"}, "responseStatus": {"code": 200},
        } for m, *_ in ROWS])
        self.lines("alerts.jsonl", [{"window_id": window(m), "audit_id": f"id-{m}", "rule_id": "100101"} for m in self.hits])
        return build_data.build(self.folder, self.folder, self.output)

    def refuse(self):
        with self.assertRaises((ValueError, KeyError)):
            self.build()
        self.assertFalse(self.output.exists())

    def test_keeps_only_the_test_part_and_one_version(self):
        result, warnings = self.build()
        self.assertEqual((result["windows"], result["attacks"]), (3, 2))
        self.assertEqual((result["rules"]["detected"], result["ml"]["detected"]), (1, 2))
        windows, limits = comparison.load(self.output)
        self.assertEqual(set(windows["window_id"]), {window(15), window(16), window(17)})
        self.assertIs(limits["fictional"], False)
        self.assertEqual(comparison.load_evidence(self.output)[window(15)]["rules"], ["R1"])

    def test_missing_test_window_is_refused(self):
        self.sent = ROWS[1:3]
        self.refuse()

    def test_missing_or_extra_label_is_refused(self):
        self.rows = ROWS[1:3]
        self.refuse()
        self.rows = ROWS
        self.refuse()

    def test_window_before_the_test_is_refused(self):
        self.sent = ROWS
        self.refuse()

    def test_fictional_or_undeclared_files_are_refused(self):
        self.limits["fictional"] = True
        self.refuse()
        self.limits["fictional"] = False
        del self.model["fictional"]
        self.refuse()

    def test_other_thresholds_are_refused(self):
        self.limits["high"] = 0.85
        self.refuse()

    def test_baseline_that_contradicts_alerts_is_refused(self):
        self.hits = [15]
        self.refuse()

    def test_label_that_contradicts_scenario_is_refused(self):
        self.rows[1] = (16, 1, "L3", 0.4, "true")
        self.refuse()


if __name__ == "__main__":
    unittest.main()
