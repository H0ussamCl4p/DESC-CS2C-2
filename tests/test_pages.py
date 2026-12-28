import sys
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "services" / "comparison-app"
SRC, DEMO = APP / "src", APP / "demo"
sys.path.insert(0, str(SRC))

import comparison

SCRIPT = f"""
import sys
sys.path.insert(0, {str(SRC)!r})
import alerts, compare, comparison, model, thresholds
windows, limits = comparison.load({str(DEMO)!r})
"""


def run(call):
    return AppTest.from_string(SCRIPT + call).run(timeout=30)


def text(app):
    return " ".join(str(block.proto) for block in app.get("html"))


class PagesTest(unittest.TestCase):
    def test_home_opens(self):
        app = AppTest.from_file(str(SRC / "app.py")).run(timeout=30)
        self.assertFalse(app.exception)
        self.assertIn("Alertes par minute", text(app))

    def test_comparison_opens(self):
        app = run("compare.show(windows)")
        self.assertFalse(app.exception)
        self.assertIn("Attaques détectées", text(app))

    def test_alerts_filters(self):
        app = run(f"alerts.show(windows, comparison.load_evidence({str(DEMO)!r}))")
        self.assertFalse(app.exception)
        self.assertIn("8 sur 24", text(app))
        app.button(key="show_more").click().run(timeout=30)
        self.assertIn("16 sur 24", text(app))
        app.selectbox(key="show_outcome").select("Attaques perdues").run(timeout=30)
        self.assertIn("2 sur 2", text(app))
        app.selectbox(key="show_zone").select("Suspect").run(timeout=30)
        self.assertIn("Aucune fenêtre", text(app))

    def test_alerts_open_without_evidence(self):
        app = run("alerts.show(windows, {})")
        self.assertFalse(app.exception)
        self.assertNotIn("Journal du compte", text(app))

    def test_thresholds_move_and_reset(self):
        app = run("thresholds.show(windows, limits)")
        self.assertFalse(app.exception)
        self.assertIn("<dd>34</dd>", text(app))
        app.slider(key="high_slider").set_value(0.5).run(timeout=30)
        self.assertEqual(app.number_input(key="high_box").value, 0.5)
        self.assertNotIn("<dd>34</dd>", text(app))
        app.slider(key="low_slider").set_value(0.8).run(timeout=30)
        self.assertIn("seuil unique", text(app))
        app.button(key="reset_limits").click().run(timeout=30)
        self.assertIn("<dd>34</dd>", text(app))
        self.assertEqual(app.slider(key="low_slider").value, 0.22)

    def test_model_opens_with_and_without_its_file(self):
        app = run(f"model.show(windows, limits, comparison.load_model({str(DEMO)!r}))")
        self.assertFalse(app.exception)
        self.assertIn("Random Forest", text(app))
        app = run("model.show(windows, limits, None)")
        self.assertFalse(app.exception)
        self.assertIn("model.json est absent", text(app))


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.windows, self.limits = comparison.load(DEMO)

    def test_frozen_limits_give_the_recorded_decisions(self):
        result = comparison.decide(self.windows, self.limits["low"], self.limits["high"])
        self.assertTrue((result["ml"] == self.windows["ml"]).all())
        self.assertTrue((result["zone"] == self.windows["zone"]).all())

    def test_crossed_limits_use_the_middle(self):
        rows = comparison.pd.DataFrame({"score": [0.59, 0.6, 0.61], "rules": [True, False, False]})
        result = comparison.decide(rows, 0.8, 0.4)
        self.assertEqual(list(result["ml"]), [False, True, True])
        self.assertNotIn("uncertain", list(result["zone"]))

    def test_outcomes(self):
        cases = {(True, False, True): "gain", (True, True, False): "loss", (False, True, False): "avoided", (False, False, True): "added", (True, True, True): "same"}
        for values, expected in cases.items():
            self.assertEqual(comparison.outcome(*values), expected)

    def test_demo_journal_matches_the_rules(self):
        evidence = comparison.load_evidence(DEMO)
        self.assertEqual(set(evidence), set(self.windows["window_id"]))
        for row in self.windows.itertuples():
            proof = evidence[row.window_id]
            events = [event for event in proof["events"] if event["resource"] == "secrets"]
            namespace = row.window_id.split(":")[0]
            expected = {
                "R1": any(event["verb"] == "list" for event in events),
                "R2": any(event["verb"] == "get" and event["namespace"] != namespace for event in events),
                "R3": sum(event["code"] == 403 for event in events) >= 6,
                "R4": sum(event["verb"] == "get" and event["code"] == 200 for event in events) >= 8,
            }
            self.assertEqual({rule for rule, hit in expected.items() if hit}, set(proof["rules"]))
            self.assertEqual(bool(proof["rules"]), row.rules)


if __name__ == "__main__":
    unittest.main()
