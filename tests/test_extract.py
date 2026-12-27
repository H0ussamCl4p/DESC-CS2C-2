import contextlib
import io
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "jobs" / "ml-pipeline"))
sys.path.insert(0, str(ROOT / "libs" / "common"))
import extract  # noqa: E402
import rbac_snapshot  # noqa: E402


def event(audit_id, time, account="shop:cart-sa", stage="ResponseComplete"):
    return {"auditID": audit_id, "stage": stage, "verb": "get",
            "user": {"username": f"system:serviceaccount:{account}"},
            "objectRef": {"resource": "secrets", "namespace": "shop"},
            "requestReceivedTimestamp": time}


START = extract.parse_time("2026-12-28T01:00:00Z")
END = extract.parse_time("2026-12-28T02:00:00Z")


class ExtractTest(unittest.TestCase):
    def test_period_stage_and_duplicates(self):
        inside = event("a", "2026-12-28T01:00:00.000000Z")
        events = [inside, inside,
                  event("b", "2026-12-28T02:00:00.000000Z"),
                  event("c", "2026-12-28T01:05:00.000000Z", stage="RequestReceived")]
        self.assertEqual([e["auditID"] for e in extract.select(events, START, END)], ["a"])

    def test_account_filter(self):
        events = [event("a", "2026-12-28T01:01:00Z"),
                  event("b", "2026-12-28T01:02:00Z", account="ops:backup-sa")]
        kept = extract.select(events, START, END, namespace="ops")
        self.assertEqual([e["auditID"] for e in kept], ["b"])

    def test_both_wazuh_formats(self):
        original = event("a", "2026-12-28T01:01:00Z")
        self.assertEqual(extract.to_audit_event({"full_log": json.dumps(original)}), original)
        self.assertEqual(extract.to_audit_event({"data": original}), original)
        self.assertIsNone(extract.to_audit_event({"full_log": "autre journal"}))

    def test_pagination(self):
        class Response:
            def __init__(self, hits):
                self.hits = hits

            def raise_for_status(self):
                pass

            def json(self):
                return {"_scroll_id": "x", "hits": {"hits": self.hits}}

        class Session:
            pages = [[{"_source": {"data": event("a", "2026-12-28T01:01:00Z")}}],
                     [{"_source": {"data": event("b", "2026-12-28T01:02:00Z")}}], []]

            def post(self, *args, **kwargs):
                return Response(self.pages.pop(0))

        client = extract.WazuhIndexer(session=Session())
        found = list(extract.read_wazuh(client, "i", START, END, timedelta(minutes=1)))
        self.assertEqual([e["auditID"] for e in found], ["a", "b"])

    def test_unreadable_alerts_are_reported(self):
        good = {"data": event("a", "2026-12-28T01:01:00Z"), "rule": {"id": "100101"}}
        bad = {"full_log": "illisible", "rule": {"id": "100101"}}

        class Client:
            def search(self, index, query):
                return [good, bad]

        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            alerts = extract.read_alerts(Client(), START, END, timedelta(minutes=1), ["100101"])
        self.assertEqual(len(alerts), 1)
        self.assertIn("1 alerte(s) illisible(s)", output.getvalue())

    def test_rbac(self):
        accounts = [{"metadata": {"namespace": "shop", "name": "cart-sa"}}]
        roles = [{"kind": "Role", "metadata": {"namespace": "shop", "name": "r"},
                  "rules": [{"apiGroups": [""], "resources": ["secrets"], "verbs": ["get"]}]}]
        bindings = [{"kind": "RoleBinding", "metadata": {"namespace": "shop", "name": "b"},
                     "roleRef": {"kind": "Role", "name": "r"},
                     "subjects": [{"kind": "ServiceAccount", "name": "cart-sa"}]}]
        self.assertEqual(rbac_snapshot.compute_rights(accounts, roles, bindings),
                         {"shop:cart-sa": [{"verb": "get", "namespace": "shop"}]})


if __name__ == "__main__":
    unittest.main()
