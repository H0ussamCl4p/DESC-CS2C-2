import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "detector" / "src"))

import publish
import send


def event(minute, score=0.9, version="v1"):
    now = datetime(2026, 12, 28, 14, 0, tzinfo=timezone.utc)
    return send.build_event(f"shop:cart-sa:2026-12-28T13:{minute:02d}:00Z", score, "false", (0.2, 0.7), version, now)


def text(*events):
    return "".join(json.dumps(item) + "\n" for item in events)


class PublishTest(unittest.TestCase):
    def test_only_new_predictions_are_kept(self):
        first, second, other = event(1), event(2), event(1, version="v2")
        self.assertEqual(publish.select_new([first, second, second, other], [first]), [second, other])

    def test_invalid_lines_are_refused(self):
        for change in ({"decision": "no_alert"}, {"score": 2}, {"zone": "x"}, {"window_id": "x"}, {"extra": 1}):
            with self.subTest(change), self.assertRaises(ValueError):
                publish.read_predictions(text({**event(1), **change}))

    def run_publish(self, present, found):
        calls = []

        def remote(server, command, content=None):
            calls.append((command, content))
            return present if content is None else ""

        client = mock.Mock()
        client.search.return_value = [{"data": item} for item in found]
        path = mock.Mock()
        path.read_text.return_value = text(event(1), event(2))
        with mock.patch.object(publish, "Path", return_value=path), \
                mock.patch.object(publish.aws, "find_server", return_value={"State": {"Name": "running"}}), \
                mock.patch.object(publish, "run_remote", remote), \
                mock.patch.object(publish, "WazuhIndexer", return_value=client), \
                mock.patch.object(publish, "WAIT", 0), mock.patch("builtins.print"):
            return publish.publish("x"), calls

    def test_appends_then_checks_wazuh(self):
        complete, calls = self.run_publish(text(event(1)), [event(1), event(2)])
        self.assertTrue(complete)
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1][0].startswith("cat >> "))
        self.assertEqual(publish.read_predictions(calls[1][1].decode()), [event(2)])

    def test_nothing_sent_twice_and_missing_is_reported(self):
        complete, calls = self.run_publish(text(event(1), event(2)), [event(1)])
        self.assertFalse(complete)
        self.assertEqual(len(calls), 1)

    def test_incomplete_server_file_stops_everything(self):
        with self.assertRaises(ValueError):
            self.run_publish(text(event(1)).rstrip("\n"), [])


if __name__ == "__main__":
    unittest.main()
