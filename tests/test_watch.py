import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "detector" / "src"))

import watch

START = datetime(2026, 12, 28, 13, 0, tzinfo=timezone.utc)
RBAC = {"shop:cart-sa": [{"verb": "get", "namespace": "shop"}]}


def event(number, minute, second=0, ip="10.0.0.1", account="shop:cart-sa"):
    return {"auditID": f"id-{number}", "stage": "ResponseComplete", "verb": "get",
            "user": {"username": f"system:serviceaccount:{account}"}, "sourceIPs": [ip], "userAgent": "app",
            "objectRef": {"resource": "secrets", "namespace": "shop", "name": "key"},
            "responseStatus": {"code": 200},
            "requestReceivedTimestamp": f"2026-12-28T13:{minute:02d}:{second:02d}.000000Z"}


class Source:
    def __init__(self, events, hits=()):
        self.all, self.found = events, set(hits)

    def events(self, start, end):
        return watch.extract.select(self.all, start, end)

    def hits(self, start, end):
        return self.found


class NewAddressModel:
    def predict_proba(self, table):
        return watch.pd.DataFrame({0: 1 - table["new_ip"], 1: table["new_ip"]}).to_numpy()


def watcher(source, history=0, start=START):
    model = {"model": NewAddressModel(), "columns": ["new_ip"]}
    return watch.Watcher(source, model, (0.2, 0.7), RBAC, start - timedelta(minutes=history), start)


class WatchTest(unittest.TestCase):
    def test_waits_for_the_end_of_the_minute(self):
        item = watcher(Source([event(1, 0)]))
        self.assertEqual(item.step(START + timedelta(seconds=74)), [])
        self.assertEqual([p["window_id"] for p in item.step(START + timedelta(seconds=75))],
                         ["shop:cart-sa:2026-12-28T13:00:00Z"])
        self.assertEqual(item.step(START + timedelta(seconds=100)), [])

    def test_minute_by_minute_equals_all_at_once(self):
        events = [event(i, i // 3, i % 3, ip=f"10.0.0.{i % 4}") for i in range(30)]
        one = watcher(Source(events))
        steps = [p for m in range(1, 11) for p in one.step(START + timedelta(minutes=m, seconds=15))]
        whole = watcher(Source(events)).step(START + timedelta(minutes=10, seconds=15))
        self.assertEqual([(p["window_id"], p["score"]) for p in steps], [(p["window_id"], p["score"]) for p in whole])
        self.assertEqual(len(steps), 10)

    def test_history_is_known_before_the_start(self):
        source = Source([event(1, 0), event(2, 5)])
        later = START + timedelta(minutes=5)
        now = later + timedelta(seconds=75)
        self.assertEqual(watcher(source, start=later).step(now)[0]["decision"], "alert")
        self.assertEqual(watcher(source, history=5, start=later).step(now)[0]["decision"], "no_alert")

    def test_unknown_account_is_ignored(self):
        self.assertEqual(watcher(Source([event(1, 0, account="other:x")])).step(START + timedelta(minutes=2)), [])

    def test_minute_is_kept_when_wazuh_fails(self):
        source = Source([event(1, 0)], ["shop:cart-sa:2026-12-28T13:00:00Z"])
        item = watcher(source)
        with mock.patch.object(source, "hits", side_effect=requests.ConnectionError), \
                self.assertRaises(requests.ConnectionError):
            item.step(START + timedelta(seconds=75))
        result = item.step(START + timedelta(minutes=2, seconds=15))
        self.assertEqual([(p["baseline_hit"], p["model_version"]) for p in result], [("true", "v1-live")])

    def test_nothing_is_written_twice(self):
        predictions = watcher(Source([event(1, 0)])).step(START + timedelta(minutes=2))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new" / "live.jsonl"
            self.assertEqual(len(watch.save(path, predictions)), 1)
            self.assertEqual(watch.save(path, predictions), [])
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
