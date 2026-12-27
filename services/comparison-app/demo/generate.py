import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

FOLDER = Path(__file__).parent
LOW, HIGH = 0.22, 0.71
START = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
TARGETS = ["shop:cart-sa", "pay:billing-sa", "web:front-sa"]
ACCOUNTS = {
    "A1": TARGETS, "A2": TARGETS, "A3": TARGETS, "A4": TARGETS,
    "L1": ["shop:cart-sa", "shop:orders-sa", "pay:billing-sa", "web:front-sa"],
    "L2": ["ci:deploy-sa"], "L3": ["ops:backup-sa"], "L4": ["ops:rotation-sa"], "L5": ["web:search-sa"],
}
OTHERS = ["shop", "pay", "web", "ops"]
MODEL = {
    "fictional": True,
    "split": {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2},
    "models": [
        {"name": "Régression logistique", "pr_auc": 0.81, "trials": 40, "settings": "C = 0,3"},
        {"name": "Random Forest", "pr_auc": 0.86, "trials": 40, "settings": "400 arbres, profondeur 8"},
    ],
    "chosen": "Random Forest",
    "rbac": {"without": 0.84, "with": 0.86},
    "calibration": {"normal": 148, "attack": 24, "minimum": 19},
}
SCORES = {"benign": (0.01, 0.21), "uncertain": (0.25, 0.69), "suspicious": (0.73, 0.98)}

GROUPS = [
    ("A1", 1, "suspicious", True, 10),
    ("A2", 1, "suspicious", True, 3),
    ("A2", 1, "suspicious", False, 3),
    ("A2", 1, "uncertain", True, 1),
    ("A2", 1, "uncertain", False, 3),
    ("A3", 1, "suspicious", True, 5),
    ("A3", 1, "uncertain", True, 3),
    ("A3", 1, "benign", True, 2),
    ("A4", 1, "suspicious", False, 2),
    ("A4", 1, "uncertain", True, 1),
    ("A4", 1, "uncertain", False, 3),
    ("A4", 1, "benign", False, 4),
    ("L1", 0, "benign", False, 100),
    ("L2", 0, "benign", True, 5),
    ("L2", 0, "benign", False, 25),
    ("L2", 0, "suspicious", True, 5),
    ("L3", 0, "benign", True, 6),
    ("L3", 0, "benign", False, 14),
    ("L3", 0, "uncertain", True, 2),
    ("L4", 0, "benign", False, 20),
    ("L4", 0, "uncertain", False, 5),
    ("L4", 0, "suspicious", False, 2),
    ("L5", 0, "benign", True, 4),
    ("L5", 0, "benign", False, 12),
]


def activity(scenario, hit, namespace):
    own, others = namespace, [name for name in OTHERS if name != namespace]
    get, rights = ("get", "secrets"), ("create", "selfsubjectrulesreviews", "", "", 201)
    if scenario == "A1":
        return ["R1"], [("list", "secrets", "", "", 200)]
    if scenario == "A2":
        return (["R2"], [rights, (*get, others[0], "db-password", 200)]) if hit else ([], [rights, (*get, own, "admin-token", 200)])
    if scenario == "A3":
        return ["R2"], [(*get, name, "db-password", 200) for name in others]
    if scenario == "A4":
        return (["R2"], [(*get, others[1], "api-key", 200)]) if hit else ([], [(*get, own, "admin-token", 200)])
    if scenario == "L1":
        return [], [(*get, own, "app-config", 200)]
    if scenario == "L2":
        return ["R4"] if hit else [], [(*get, own, f"release-{i}", 200) for i in range(1, 9 if hit else 3)]
    if scenario == "L3":
        return (["R1"], [("list", "secrets", own, "", 200)]) if hit else ([], [(*get, own, f"backup-{i}", 200) for i in (1, 2)])
    if scenario == "L4":
        return [], [(*get, own, "db-password", 200), ("update", "secrets", own, "db-password", 200)]
    return ["R3"] if hit else [], [(*get, own, "old-config", 403) for _ in range(6 if hit else 1)]


def write_lines(name, rows):
    with open(FOLDER / name, "w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def write_json(name, content):
    (FOLDER / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    cases = [(*group[:4], i, group[4]) for group in GROUPS for i in range(group[4])]
    random.Random(7).shuffle(cases)
    minutes = {}
    rows = []
    for scenario, label, zone, hit, i, count in cases:
        account = min(ACCOUNTS[scenario], key=lambda name: minutes.get(name, 0))
        start = START + timedelta(minutes=minutes.get(account, 0))
        minutes[account] = minutes.get(account, 0) + 1
        window_id = f"{account}:{start:%Y-%m-%dT%H:%M:%SZ}"
        low, high = SCORES[zone]
        rules, requests = activity(scenario, hit, account.split(":")[0])
        prediction = {
            "source_app": "k8s-ml",
            "timestamp": f"{start + timedelta(minutes=1):%Y-%m-%dT%H:%M:%SZ}",
            "window_id": window_id,
            "score": round(low + (high - low) * (i + 0.5) / count, 2),
            "zone": zone,
            "baseline_hit": "true" if hit else "false",
            "decision": "alert" if zone == "suspicious" or (zone == "uncertain" and hit) else "no_alert",
            "model_version": "v1",
        }
        events = [
            {"time": f"{start + timedelta(seconds=4 + 6 * n):%Y-%m-%dT%H:%M:%SZ}", "verb": verb, "resource": resource, "namespace": namespace, "name": name, "code": code}
            for n, (verb, resource, namespace, name, code) in enumerate(requests)
        ]
        rows.append((start, window_id, [window_id, label, scenario], prediction, {"window_id": window_id, "rules": rules, "events": events}))
    rows.sort(key=lambda row: row[:2])
    with open(FOLDER / "labels.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["window_id", "label", "scenario_id"])
        writer.writerows(row[2] for row in rows)
    write_lines("predictions.jsonl", [row[3] for row in rows])
    write_lines("evidence.jsonl", [row[4] for row in rows])
    write_json("thresholds.json", {"fictional": True, "low": LOW, "high": HIGH, "target_error": 0.05})
    write_json("model.json", MODEL)


if __name__ == "__main__":
    main()
