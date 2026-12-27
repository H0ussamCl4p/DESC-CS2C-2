import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "services" / "comparison-app"
sys.path.insert(0, str(APP / "src"))

import comparison


def window(attack, rules, ml, zone="benign"):
    return {"attack": attack, "rules": rules, "ml": ml, "zone": zone}


class ComparisonTest(unittest.TestCase):
    def test_hand_counted_example(self):
        rows = [
            window(True, True, True, "suspicious"),
            window(True, False, True, "suspicious"),
            window(True, True, False),
            window(False, True, False),
            window(False, True, True, "uncertain"),
            window(False, False, False),
        ]
        result = comparison.compare(comparison.pd.DataFrame(rows))
        self.assertEqual(result["rules"], {"detected": 2, "missed": 1, "false_alerts": 2, "precision": 0.5, "recall": 2 / 3})
        self.assertEqual(result["ml"], {"detected": 2, "missed": 1, "false_alerts": 1, "precision": 2 / 3, "recall": 2 / 3})
        self.assertEqual(result["review"], 1)
        self.assertEqual(comparison.summary(result), "Avec le ML : autant d'attaques détectées et 1 fausse alerte de moins.")

    def test_summary_reports_a_loss(self):
        rows = [window(True, True, False), window(True, True, False), window(False, False, True)]
        result = comparison.compare(comparison.pd.DataFrame(rows))
        self.assertEqual(comparison.summary(result), "Avec le ML : 2 attaques détectées de moins et 1 fausse alerte de plus.")

    def test_attacks_only_has_no_precision(self):
        result = comparison.compare(comparison.pd.DataFrame([window(True, False, False)]))
        self.assertIsNone(result["ml"]["precision"])
        self.assertIsNone(result["ml"]["false_alerts"])
        self.assertEqual(result["ml"]["recall"], 0)

    def test_demo_follows_the_contract(self):
        windows, thresholds = comparison.load(APP / "demo")
        self.assertTrue(thresholds["fictional"])
        for row in windows.itertuples():
            zone = "suspicious" if row.score > thresholds["high"] else "benign" if row.score < thresholds["low"] else "uncertain"
            self.assertEqual(row.zone, zone)
            self.assertEqual(row.ml, zone == "suspicious" or (zone == "uncertain" and row.rules))

    def test_different_windows_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("labels.csv", "predictions.jsonl", "thresholds.json"):
                text = (APP / "demo" / name).read_text(encoding="utf-8")
                if name == "labels.csv":
                    text = "\n".join(text.splitlines()[:-1]) + "\n"
                Path(folder, name).write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                comparison.load(folder)


if __name__ == "__main__":
    unittest.main()
