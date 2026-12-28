import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "jobs" / "ml-pipeline"))
sys.path.insert(0, str(ROOT / "libs" / "common"))
import make_labels  # noqa: E402
from extract import parse_time  # noqa: E402

START = parse_time("2026-12-28T12:00:00Z")
PLAN = {"run": "abc123", "start": "2026-12-28T12:00:00Z", "end": "2026-12-28T12:20:00Z",
        "test_start": "2026-12-28T12:16:00Z",
        "split": {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2},
        "accounts": ["shop:cart-sa"]}


def iso(seconds):
    return (START + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def call(audit_id, seconds, scenario="L1"):
    return {"audit_id": audit_id, "timestamp": iso(seconds), "namespace": "shop", "account": "cart-sa",
            "scenario_id": scenario, "malicious": scenario.startswith("A")}


def event(audit_id, seconds, account="shop:cart-sa"):
    return {"auditID": audit_id, "requestReceivedTimestamp": iso(seconds),
            "user": {"username": f"system:serviceaccount:{account}"}}


class MakeLabelsTest(unittest.TestCase):
    def run_script(self, calls, events, features=None):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "plan.json").write_text(json.dumps(PLAN), encoding="utf-8")
            for file, rows in (("execution_log.jsonl", calls), ("events.jsonl", events)):
                (folder / file).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            arguments = [name, "--events", str(folder / "events.jsonl"), "--output", str(folder / "out")]
            if features is not None:
                (folder / "features.csv").write_text("window_id\n" + "\n".join(features) + "\n", encoding="utf-8")
                arguments += ["--features", str(folder / "features.csv")]
            self.errors, self.printed = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(self.printed), contextlib.redirect_stderr(self.errors):
                make_labels.main(arguments)
            result = {}
            for path in (folder / "out").glob("*.csv"):
                with open(path, encoding="utf-8", newline="") as file:
                    result[path.stem] = list(csv.DictReader(file))
            return result

    def test_attack_wins_and_time_comes_from_the_event(self):
        # a2 est envoyé à 12:00:59.9 mais reçu à 12:01:00.1 : il appartient à la minute suivante.
        calls = [call("a1", 10), call("a2", 59.9, "A2"), call("a3", 70), call("a4", 80, "A1")]
        events = [event("a1", 10), event("a2", 60.1), event("a3", 70), event("a4", 80)]
        rows = self.run_script(calls, events)["labels"]
        self.assertEqual([(r["window_id"], r["label"], r["scenario_id"]) for r in rows],
                         [("shop:cart-sa:2026-12-28T12:00:00Z", "0", "L1"),
                          ("shop:cart-sa:2026-12-28T12:01:00Z", "1", "A2")])

    def test_split_and_hidden_test_labels(self):
        minutes = [0, 9, 10, 12, 13, 15, 16, 19]
        calls = [call(f"c{m}", m * 60 + 5, "A4" if m == 19 else "L1") for m in minutes]
        result = self.run_script(calls, [event(f"c{m}", m * 60 + 5) for m in minutes])
        self.assertEqual([row["part"] for row in result["split"]],
                         ["train", "train", "validation_a", "validation_a",
                          "validation_b", "validation_b", "test", "test"])
        self.assertEqual(len(result["labels"]), 6)
        self.assertEqual([row["label"] for row in result["labels_test"]], ["0", "1"])
        self.assertNotIn("A4", self.printed.getvalue())

    def test_problems_are_reported(self):
        calls = [call("a", 5), call("absent", 65)]
        events = [event("a", 5), event("inconnu", 130), event("autre", 5, "desc-essai:x")]
        rows = self.run_script(calls, events, ["shop:cart-sa:2026-12-28T12:02:00Z"])["labels"]
        self.assertEqual(len(rows), 1)
        text = self.errors.getvalue()
        for expected in ("1 appel(s) du journal absent", "1 événement(s) sans étiquette", "2 fenêtre(s) différente"):
            self.assertIn(expected, text)


if __name__ == "__main__":
    unittest.main()
