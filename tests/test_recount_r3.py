import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "jobs" / "ml-pipeline"), str(ROOT / "libs" / "common")]

from recount_r3 import recount


def refusal(second, account="shop:web-sa", code=403):
    return {"auditID": f"{account}-{second}", "requestReceivedTimestamp": f"2026-12-28T12:00:{second:02d}.000000Z",
            "user": {"username": f"system:serviceaccount:{account}"}, "responseStatus": {"code": code}}


class RecountTest(unittest.TestCase):
    def test_second_refusal_alerts_then_count_restarts(self):
        alerts = recount([refusal(s) for s in (1, 2, 3)], 2)
        self.assertEqual(alerts, [{"window_id": "shop:web-sa:2026-12-28T12:00:00Z",
                                   "audit_id": "shop:web-sa-2", "rule_id": "100104"}])

    def test_accounts_and_accepted_requests_are_not_mixed(self):
        events = [refusal(1), refusal(2, "data:etl-sa"), refusal(3, code=200)]
        self.assertEqual(recount(events, 2), [])


if __name__ == "__main__":
    unittest.main()
