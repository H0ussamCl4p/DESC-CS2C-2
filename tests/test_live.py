import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

SRC = Path(__file__).resolve().parents[1] / "services" / "comparison-app" / "src"
sys.path.insert(0, str(SRC))

import live

EMPTY = {"WAZUH_URL": "", "WAZUH_INDEXER_URL": "", "WAZUH_INDEXER_USER": "", "WAZUH_INDEXER_PASSWORD": "", "KUBE_URL": ""}
ACCESS = EMPTY | {"WAZUH_INDEXER_URL": "https://wazuh.test", "WAZUH_INDEXER_PASSWORD": "motdepasse-test"}
SCRIPT = f"import sys\nsys.path.insert(0, {str(SRC)!r})\nimport twin\ntwin.show()"


def audit(rule="100102", verb="get", code="200", addresses=("192.0.2.1",)):
    return {"timestamp": "2026-12-28T10:00:02.000+0000", "rule": {"id": rule}, "data": {
        "auditID": "a", "verb": verb, "user": {"username": "system:serviceaccount:demo:lecteur"},
        "objectRef": {"resource": "secrets"}, "responseStatus": {"code": code}, "sourceIPs": list(addresses),
        "requestReceivedTimestamp": "2026-12-28T10:00:01.000000Z"}}


def page(values):
    with patch("live.settings", return_value=values):
        return AppTest.from_string(SCRIPT).run(timeout=30)


def text(app):
    return " ".join(str(block.proto) for block in app.get("html"))


class LiveTest(unittest.TestCase):
    def test_a_normal_read_is_not_an_alert(self):
        event = live.simplify("1", audit())
        self.assertFalse(event["alert"])
        self.assertTrue(event["secret"])
        self.assertEqual(event["text"], "lecteur lit un Secret")
        self.assertEqual(event["delay"], 1)

    def test_only_the_five_detection_rules_are_alerts(self):
        for rule in ("100101", "100103", "100104", "100105", "100107"):
            self.assertTrue(live.simplify("1", audit(rule))["alert"])
        for rule in ("100100", "100102", "100106"):
            self.assertFalse(live.simplify("1", audit(rule))["alert"])

    def test_a_refused_read_does_not_open_the_secret(self):
        event = live.simplify("1", audit("100106", code="403"))
        self.assertTrue(event["refused"])
        self.assertFalse(event["secret"])

    def test_addresses_never_leave_python(self):
        event = live.simplify("1", audit(addresses=("192.0.2.1", "198.51.100.7")))
        self.assertTrue(event["remote"])
        self.assertNotIn("192.0.2.1", str(event))

    def test_predictions_and_other_logs(self):
        source = {"timestamp": "2026-12-28T10:00:02.000+0000", "data": {"source_app": "k8s-ml", "decision": "alert"}}
        self.assertEqual(live.simplify("1", source)["kind"], "prediction")
        self.assertIsNone(live.simplify("1", {"timestamp": "x", "data": {}}))

    def test_replay_is_the_recorded_test(self):
        data = live.replay(SRC / "replay.json")
        self.assertEqual((data["stats"]["total"], data["stats"]["alerts"]), (31, 4))

    def test_page_without_access_replays(self):
        app = page(EMPTY)
        self.assertFalse(app.exception)
        self.assertIn("Rejeu d", text(app))

    def test_page_says_when_wazuh_is_down(self):
        with patch("live.requests.post", side_effect=requests.ConnectionError):
            app = page(ACCESS)
        self.assertFalse(app.exception)
        self.assertIn("Wazuh ne répond pas", text(app))
        self.assertNotIn("motdepasse-test", text(app))

    def test_pandoc_opens_on_the_3d_page(self):
        app = AppTest.from_file(str(SRC / "app.py")).run(timeout=30)
        app.session_state["chat_open"] = True
        import assistant
        self.assertIn("twin", assistant.SUGGESTED)
        self.assertFalse(app.run(timeout=30).exception)


if __name__ == "__main__":
    unittest.main()
