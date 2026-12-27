import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ("services/comparison-app/src", "jobs/ml-pipeline", "libs/common"):
    sys.path.insert(0, str(ROOT / folder))

import alerts
import build_evidence
import comparison
import extract

WINDOW = "shop:cart-sa:2026-12-28T01:15:00Z"
NEXT = "shop:cart-sa:2026-12-28T01:16:00Z"


def event(audit_id, time="01:15:10.000000", verb="get", resource="secrets", namespace="shop", name="db", code=200, account="shop:cart-sa", **more):
    ref = {"resource": resource, "namespace": namespace, "name": name}
    return {
        "apiVersion": "audit.k8s.io/v1",
        "stage": "ResponseComplete",
        "auditID": audit_id,
        "verb": verb,
        "user": {"username": f"system:serviceaccount:{account}"},
        "objectRef": {key: value for key, value in ref.items() if value},
        "responseStatus": {"code": code},
        "requestReceivedTimestamp": f"2026-12-28T{time}Z",
        **more,
    }


def alert(rule, data):
    account = data["user"]["username"].removeprefix("system:serviceaccount:")
    return {"window_id": f"{account}:{data['requestReceivedTimestamp'][:16]}:00Z", "audit_id": data["auditID"], "rule_id": rule}


class FakeWazuh:
    def __init__(self, documents):
        self.documents = documents

    def search(self, index, query):
        return iter(self.documents)


def prediction(window_id=WINDOW, hit="false"):
    return {"window_id": window_id, "score": 0.5, "baseline_hit": hit}


def row(**changes):
    return {"time": "2026-12-28T01:15:10.000000Z", "verb": "get", "resource": "secrets", "namespace": "shop", "name": "db", "code": 200, **changes}


class BuildTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "evidence.jsonl"

    def write(self, name, rows):
        lines = (line if isinstance(line, str) else json.dumps(line) for line in rows)
        (self.folder / name).write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def build(self, events=(), found=(), predictions=(prediction(),)):
        self.write("events.jsonl", events)
        self.write("alerts.jsonl", found)
        self.write("predictions.jsonl", predictions)
        paths = [self.folder / name for name in ("events.jsonl", "alerts.jsonl", "predictions.jsonl")]
        self.warnings = build_evidence.build(*paths, self.output)[1]
        return comparison.load_evidence(self.folder)

    def test_hand_checked_example(self):
        listing = event("b", "01:15:20.000000", "list", namespace="", name="")
        events = [listing, event("a"), event("c", "01:15:30.000000", resource="pods", name="cart-1", code=403), event("d", account="web:front-sa")]
        self.build(events, [alert("100101", listing)], [prediction("web:front-sa:2026-12-28T01:15:00Z"), prediction(hit="true")])
        lines = [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(lines, [
            {"window_id": "web:front-sa:2026-12-28T01:15:00Z", "rules": [], "events": [row(audit_id="d")]},
            {"window_id": WINDOW, "rules": ["R1"], "events": [
                row(audit_id="a"),
                row(time="2026-12-28T01:15:20.000000Z", verb="list", namespace="", name="", audit_id="b"),
                row(time="2026-12-28T01:15:30.000000Z", resource="pods", name="cart-1", code=403, audit_id="c"),
            ]},
        ])
        self.assertEqual(self.warnings, [])

    def test_four_rules_sorted_and_unique(self):
        numbers = ["100105", "100104", "100103", "100101", "100101"]
        result = self.build([event("a")], [alert(number, event("a")) for number in numbers], [prediction(hit="true")])
        self.assertEqual(result[WINDOW]["rules"], ["R1", "R2", "R3", "R4"])

    def test_refused_list_is_r1(self):
        refused = event("a", verb="list", name="", code=403)
        result = self.build([refused], [alert("100107", refused)], [prediction(hit="true")])
        self.assertEqual(result[WINDOW]["rules"], ["R1"])

    def test_other_rules_are_ignored(self):
        found = [alert(number, event("a")) for number in ("100100", "100102", "100106", "100200")] + [alert("5501", event("a"))]
        self.assertEqual(self.build([event("a")], found)[WINDOW]["rules"], [])
        self.assertEqual(self.warnings, [])

    def test_alerts_written_by_the_real_extraction(self):
        late = event("a", "01:15:59.900000")
        refused = event("b", "01:16:01.000000", "list", name="", code="403")
        documents = [
            {"timestamp": "2026-12-28T01:16:03.000+0000", "rule": {"id": "100103"}, "full_log": json.dumps(late)},
            {"timestamp": "2026-12-28T01:16:04.000+0000", "rule": {"id": "100107"}, "data": refused},
        ]
        start, end = (extract.parse_time(f"2026-12-28T0{hour}:00:00Z") for hour in (1, 2))
        found = extract.read_alerts(FakeWazuh(documents), start, end, timedelta(minutes=15), list(build_evidence.RULES))
        result = self.build([late, refused], found, [prediction(hit="true"), prediction(NEXT, "true")])
        self.assertEqual((result[WINDOW]["rules"], result[NEXT]["rules"]), (["R2"], ["R1"]))
        self.assertEqual(self.warnings, [])

    def test_string_values(self):
        result = self.build([event("a", code="403")], [alert("100104", event("a", code="403"))], [prediction(hit="true")])
        self.assertEqual(result[WINDOW]["events"][0]["code"], 403)
        self.assertEqual(result[WINDOW]["rules"], ["R3"])

    def test_same_event_rules_as_the_features(self):
        started = {**event("b"), "stage": "ResponseStarted"}
        no_user = {key: value for key, value in event("c").items() if key != "user"}
        user = {**event("d"), "user": {"username": "minikube-user"}}
        result = self.build([event("a"), event("a", name="other"), started, user, "I1103 log", no_user])
        self.assertEqual([(item["audit_id"], item["name"]) for item in result[WINDOW]["events"]], [("a", "db")])
        self.assertEqual(self.warnings, ["2 lignes illisibles ignorées dans le journal d'audit"])

    def test_window_boundaries(self):
        last, first = event("a", "01:15:59.999999"), event("b", "01:16:00.000000")
        result = self.build([first, last], [alert("100101", last), alert("100103", first)], [prediction(hit="true"), prediction(NEXT, "true")])
        self.assertEqual([(item["audit_id"]) for item in result[WINDOW]["events"]], ["a"])
        self.assertEqual([(item["audit_id"]) for item in result[NEXT]["events"]], ["b"])
        self.assertEqual((result[WINDOW]["rules"], result[NEXT]["rules"]), (["R1"], ["R2"]))

    def test_contents_are_not_copied(self):
        secret = event("a", requestObject={"data": "TOPSECRET"}, responseObject={"data": "TOPSECRET"}, annotations={"x": "TOPSECRET"})
        self.build([secret], [alert("100101", secret)], [prediction(hit="true")])
        self.assertNotIn("TOPSECRET", self.output.read_text(encoding="utf-8"))

    def test_missing_values_and_subresource(self):
        command = event("a", verb="create", resource="pods", name="cart-1")
        command["objectRef"]["subresource"] = "exec"
        address = event("b", "01:15:11.000000")
        del address["objectRef"], address["responseStatus"]
        rows = self.build([command, address])[WINDOW]["events"]
        self.assertEqual(rows[0]["resource"], "pods/exec")
        self.assertEqual((rows[1]["resource"], rows[1]["namespace"], rows[1]["name"], rows[1]["code"]), ("", "", "", 0))

    def test_disagreements_are_reported_and_kept(self):
        found = [alert("100101", event("z", "01:16:10.000000")), alert("100101", event("y", "01:17:10.000000"))]
        result = self.build([event("a")], found, [prediction(hit="true"), prediction(NEXT)])
        self.assertEqual((result[WINDOW]["rules"], result[NEXT]["rules"]), ([], ["R1"]))
        self.assertEqual(self.warnings, [
            f"1 fenêtres avec baseline_hit à true, mais aucune règle trouvée, par exemple {WINDOW}",
            f"1 fenêtres avec baseline_hit à false, mais au moins une règle trouvée, par exemple {NEXT}",
            f"1 fenêtres prédites sans aucun événement, par exemple {NEXT}",
            "1 fenêtres avec une alerte, mais sans prédiction, par exemple shop:cart-sa:2026-12-28T01:17:00Z",
            "2 requêtes en alerte absentes du journal d'audit, par exemple y",
        ])

    def test_bad_input_writes_nothing(self):
        good, data = [prediction()], event("a")
        bad = {
            "alerte illisible": (["{"], good),
            "alerte sans règle": ([{**alert("100101", data), "rule_id": None}], good),
            "alerte sans audit_id": ([{**alert("100101", data), "audit_id": ""}], good),
            "alerte sans fenêtre": ([{"audit_id": "a", "rule_id": "100101"}], good),
            "alerte, fenêtre invalide": ([{**alert("100101", data), "window_id": "shop:cart-sa:hier"}], good),
            "alerte Wazuh complète": ([{"rule": {"id": "100101"}, "data": data}], good),
            "prédiction illisible": ([], ["{"]),
            "prédiction pas un objet": ([], ["[]"]),
            "fenêtre invalide": ([], [prediction("shop:cart-sa:2026-12-28T01:15:30Z")]),
            "fenêtre en double": ([], good + good),
            "baseline_hit invalide": ([], [prediction(hit=True)]),
            "aucune prédiction": ([], []),
        }
        for name, (found, predictions) in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.build([data], found, predictions)
            self.assertFalse(self.output.exists())

    def test_input_is_never_overwritten(self):
        self.build([event("a")])
        path = self.folder / "events.jsonl"
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            build_evidence.build(path, self.folder / "alerts.jsonl", self.folder / "predictions.jsonl", path)
        self.assertEqual(path.read_bytes(), before)

    def test_command_line(self):
        self.build([event("a")], [], [prediction(hit="true")])
        self.output.unlink()
        names = ["events.jsonl", "alerts.jsonl", "predictions.jsonl", "evidence.jsonl"]
        command = ["build_evidence.py", *(str(self.folder / name) for name in names)]
        errors, printed = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", command), contextlib.redirect_stderr(errors), contextlib.redirect_stdout(printed):
            build_evidence.main()
            self.assertIn("Attention : 1 fenêtres", errors.getvalue())
            self.assertIn("1 fenêtres écrites, dont 0", printed.getvalue())
            self.output.unlink()
            self.write("alerts.jsonl", ["{"])
            with self.assertRaises(SystemExit) as stop:
                build_evidence.main()
        self.assertTrue(str(stop.exception).startswith("Rien n'a été écrit"))
        self.assertFalse(self.output.exists())


class JournalTest(unittest.TestCase):
    def check(self, expected, result="accepté", **changes):
        text = alerts.describe(row(**changes))
        self.assertEqual(text, f"<li><time>01:15:10</time><span>{expected}</span><b>{result}</b></li>")

    def test_secrets_keep_their_wording(self):
        self.check("Lit shop/db")
        self.check("Liste les Secrets de l&#x27;espace shop", verb="list", name="")
        self.check("Liste les Secrets de tout le cluster", verb="list", name="", namespace="")
        self.check("Vérifie ses droits", verb="create", resource="selfsubjectrulesreviews", name="", namespace="", code=201)

    def test_other_resources(self):
        self.check("Liste les ConfigMaps de l&#x27;espace shop", verb="list", resource="configmaps", name="")
        self.check("Supprime le pod shop/cart-1", verb="delete", resource="pods", name="cart-1")
        self.check("Crée un pod dans l&#x27;espace shop", verb="create", resource="pods", name="", code=201)
        self.check("Lit l&#x27;espace shop", resource="namespaces", name="shop")
        self.check("Lit le nœud minikube", resource="nodes", namespace="", name="minikube")

    def test_unknown_values(self):
        self.check("Liste les ressources widgets de tout le cluster", verb="list", resource="widgets", namespace="", name="")
        self.check("Crée la ressource pods/exec shop/cart-1", "code 101", verb="create", resource="pods/exec", name="cart-1", code=101)
        self.check("Action approve sur le pod shop/a", verb="approve", resource="pods", name="a")
        self.check("Lit une adresse de l&#x27;API", resource="", namespace="", name="")

    def test_results(self):
        for code, result in ((201, "accepté"), (403, "refusé"), (404, "introuvable"), (500, "code 500"), (0, "sans code")):
            self.check("Lit shop/db", result, code=code)

    def test_everything_is_escaped(self):
        bad = "<script>"
        for change in ({"verb": bad}, {"resource": bad}, {"namespace": bad}, {"name": bad}, {"time": "2026-12-28T<script>"}):
            self.assertNotIn(bad, alerts.describe(row(**change)))

    def test_long_journal(self):
        pods = [row(resource="pods", name=f"pod-{i}") for i in range(30)]
        events = [*pods, row(name="late"), row(resource="pods", name="refused", code=403)]
        text = alerts.journal(events)
        self.assertEqual(text.count("<li>"), 20)
        self.assertIn("12 autres requêtes non affichées", text)
        self.assertLess(text.index("pod-17"), text.index("shop/late"))
        self.assertLess(text.index("shop/late"), text.index("refused"))
        self.assertNotIn("pod-18", text)

    def test_short_journal_has_no_extra_line(self):
        self.assertNotIn("non affichée", alerts.journal([row()] * 20))
        self.assertIn("1 autre requête non affichée.", alerts.journal([row()] * 21))


if __name__ == "__main__":
    unittest.main()
