import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "jobs" / "ml-pipeline"))
sys.path.insert(0, str(ROOT / "libs" / "common"))
import check_capture  # noqa: E402
from extract import parse_time  # noqa: E402

START = parse_time("2026-12-28T12:00:00Z")
AFTER = START + timedelta(hours=2)
PLAN = {"run": "abc123", "start": "2026-12-28T12:00:00Z", "end": "2026-12-28T12:20:00Z",
        "test_start": "2026-12-28T12:16:00Z",
        "split": {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2},
        "accounts": ["shop:cart-sa"]}


def iso(seconds):
    return (START + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def call(audit_id, seconds, scenario="L1", malicious=False, account="cart-sa"):
    return {"audit_id": audit_id, "timestamp": iso(seconds), "namespace": "shop",
            "account": account, "scenario_id": scenario, "malicious": malicious}


def document(audit_id, seconds, delay=2, stage="ResponseComplete"):
    return {"timestamp": iso(seconds + delay).replace("Z", "+0000"),
            "data": {"auditID": audit_id, "stage": stage, "user": {"username": "x"},
                     "requestReceivedTimestamp": iso(seconds)}}


class FakeClient:
    def __init__(self, documents):
        self.documents = documents

    def search(self, index, query):
        wanted = query["bool"]["filter"][0]["terms"]["data.auditID"]
        return [d for d in self.documents if d["data"]["auditID"] in wanted]


class DownClient:
    def search(self, index, query):
        raise requests.ConnectionError("injoignable")


def full_capture():
    """Un appel par minute pendant 20 minutes : attaque L1/A1 en alternance, A4 dans le test."""
    calls = []
    for minute in range(20):
        attack = minute % 2 == 1
        scenario = ("A4" if minute >= 16 else "A1") if attack else "L1"
        calls.append(call(f"id{minute}", minute * 60 + 30, scenario, attack))
    return calls


class CheckCaptureTest(unittest.TestCase):
    def run_check(self, calls, client=None, now=AFTER, tail="", plan=PLAN):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            text = "".join(json.dumps(c) + "\n" for c in calls) + tail
            (folder / "execution_log.jsonl").write_text(text, encoding="utf-8")
            if client is None:
                client = FakeClient([document(c["audit_id"], self.seconds(c)) for c in calls])
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                code = check_capture.main([str(folder), "--json", str(folder / "r.json")],
                                          client, now)
            path = folder / "r.json"
            raw = path.read_text(encoding="utf-8") if path.exists() else "null"
        return code, output.getvalue(), json.loads(raw)

    @staticmethod
    def seconds(row):
        return (parse_time(row["timestamp"]) - START).total_seconds()

    def test_parts_counted_by_hand(self):
        _, _, report = self.run_check(full_capture())
        parts = report["parts"]
        self.assertEqual(parts["train"], {"windows": 10, "benign": 5, "attack": 5,
                                          "scenarios": {"A1": 5, "L1": 5}})
        self.assertEqual((parts["validation_a"]["benign"], parts["validation_a"]["attack"]), (2, 1))
        self.assertEqual((parts["validation_b"]["benign"], parts["validation_b"]["attack"]), (1, 2))
        self.assertEqual(report["ids_found"], 20)
        self.assertEqual(report["holes"], [])

    def test_test_labels_stay_hidden(self):
        _, output, report = self.run_check(full_capture())
        self.assertEqual(report["parts"]["test"], {"windows": 4})
        self.assertIn("test : 4 (étiquettes et scénarios masqués jusqu'au gel)", output)
        self.assertNotIn("A4", output + json.dumps(report))
        relabelled = [dict(c, malicious=False, scenario_id="L5") if i >= 16 else c
                      for i, c in enumerate(full_capture())]
        self.assertEqual(self.run_check(relabelled)[1], output)

    def test_finished_without_enough_calibration_windows(self):
        code, output, _ = self.run_check(full_capture())
        self.assertEqual(code, 1)
        self.assertIn("validation_b n'a pas 19 fenêtres de chaque classe", output)
        self.assertNotIn("CAPTURE CORRECTE", output)

    def test_finished_and_correct(self):
        calls = [call(f"{m}-{n}", m * 60 + 10, "A1" if n < 7 else "L1", n < 7, f"sa{n}")
                 for m in range(20) for n in range(14)]
        code, output, report = self.run_check(calls)
        self.assertEqual(report["calibration"]["observed"], {"benign": 21, "attack": 21})
        self.assertEqual(code, 0)
        self.assertTrue(output.endswith("CAPTURE CORRECTE\n"))

    def test_running_estimate_and_recent_calls(self):
        now = START + timedelta(minutes=5)
        code, output, report = self.run_check(full_capture()[:5], now=now)
        self.assertEqual(report["calls_too_recent"], 1)
        self.assertEqual(report["ids_checked"], 4)
        self.assertEqual((report["elapsed_minutes"], report["remaining_minutes"]), (5, 15))
        self.assertEqual(report["calibration"]["estimate"], {"benign": 1.5, "attack": 1.5})
        self.assertIn("ESTIMATION", output)
        self.assertIn("À surveiller", output)
        self.assertEqual(code, 0)

    def test_incomplete_last_line(self):
        now = START + timedelta(minutes=5)
        code, output, report = self.run_check(full_capture()[:5], now=now, tail='{"audit_id": "x')
        self.assertEqual((code, report["invalid_lines"]), (0, 0))
        self.assertIn("Dernière ligne du journal incomplète, ignorée", output)
        _, _, report = self.run_check(full_capture(), tail='{"audit_id": "x')
        self.assertTrue(any("coupée" in problem for problem in report["problems"]))

    def test_invalid_line_is_a_problem(self):
        calls = full_capture()
        calls[0]["malicious"] = "false"
        _, _, report = self.run_check(calls)
        self.assertEqual(report["invalid_lines"], 1)
        self.assertIn("1 ligne(s) invalide(s) dans le journal", report["problems"])

    def test_missing_event_and_duplicates(self):
        documents = [document(f"id{m}", m * 60 + 30) for m in range(20) if m != 3]
        documents += [document("id4", 270, delay=9),
                      document("id5", 330, stage="RequestReceived")]
        code, output, report = self.run_check(full_capture(), FakeClient(documents))
        self.assertEqual(report["missing_examples"], ["id3"])
        self.assertEqual(report["duplicates"], 1)
        self.assertEqual(report["calls_with_log_time"], 1)
        self.assertEqual(report["parts"]["train"]["windows"], 10)
        self.assertEqual(code, 1)
        self.assertIn("     id3\n", output)

    def test_hole(self):
        calls = [c for c in full_capture() if c["audit_id"] != "id7"]
        code, output, report = self.run_check(calls)
        self.assertEqual(report["holes"], ["2026-12-28T12:07:00Z"])
        self.assertEqual(code, 1)
        self.assertIn("1 minute(s) sans aucun appel", output)

    def test_alignment_uses_received_time(self):
        calls = [call("a", 59.9, "A1", True), call("b", 70)]
        documents = [document("a", 60.1), document("b", 70.1)]
        _, _, report = self.run_check(calls, FakeClient(documents))
        self.assertEqual((report["calls_in_other_minute"], report["calls_compared"]), (1, 2))
        self.assertEqual(report["parts"]["train"], {"windows": 1, "benign": 0, "attack": 1,
                                                    "scenarios": {"A1": 1}})

    def test_delay(self):
        documents = [document(f"id{m}", m * 60 + 30, delay=m + 1) for m in range(20)]
        _, _, report = self.run_check(full_capture(), FakeClient(documents))
        self.assertEqual(report["delay_median_seconds"], 10.5)
        self.assertEqual(report["delay_p95_seconds"], 19.05)

    def test_nothing_to_check(self):
        code, output, _ = self.run_check([])
        self.assertEqual(code, 1)
        self.assertIn("rien à vérifier", output)
        self.assertNotIn("CAPTURE CORRECTE", output)

    def test_wrong_test_start(self):
        plan = dict(PLAN, test_start="2026-12-28T12:15:00Z")
        _, _, report = self.run_check(full_capture(), plan=plan)
        self.assertIn("test_start ne correspond pas au découpage split du plan",
                      report["problems"])

    def test_rounded_test_start_is_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plan.json"
            path.write_text(json.dumps(dict(PLAN, end="2026-12-28T13:12:00Z",
                                            test_start="2026-12-28T12:58:00Z")), encoding="utf-8")
            plan = check_capture.load_plan(path)
        self.assertTrue(plan["consistent"])
        self.assertEqual(plan["bounds"]["validation_b"][1], plan["bounds"]["test"][0])

    def test_wazuh_unreachable(self):
        code, output, report = self.run_check(full_capture(), DownClient())
        self.assertEqual(code, 2)
        self.assertIsNone(report)
        self.assertNotIn("CAPTURE CORRECTE", output)


if __name__ == "__main__":
    unittest.main()
