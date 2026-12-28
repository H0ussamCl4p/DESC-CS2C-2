import json
from pathlib import Path

import pandas as pd

ATTACKS = {
    "A1": ("Vol en masse", "Le compte liste tous les Secrets d'un coup"),
    "A2": ("Repérage, puis vol ciblé", "Le compte teste ses droits, puis lit un Secret précis"),
    "A3": ("Vol dans plusieurs espaces", "Le compte lit les Secrets d'autres applications"),
    "A4": ("Vol lent, attaque nouvelle", "Le compte lit un Secret à la fois pour rester discret"),
}

NORMAL = {
    "L1": "Lecture de ses Secrets habituels",
    "L2": "Déploiement d'une application",
    "L3": "Sauvegarde",
    "L4": "Changement de mots de passe",
    "L5": "Erreur de configuration",
}
ACTIVITIES = {**{code: name for code, (name, note) in ATTACKS.items()}, **NORMAL}


def load(folder):
    folder = Path(folder)
    labels = pd.read_csv(folder / "labels.csv")
    lines = (folder / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    predictions = pd.DataFrame(json.loads(line) for line in lines if line.strip())
    thresholds = json.loads((folder / "thresholds.json").read_text(encoding="utf-8"))
    for name, table in (("labels.csv", labels), ("predictions.jsonl", predictions)):
        if table["window_id"].duplicated().any():
            raise ValueError(f"{name} contient une fenêtre en double.")
    if set(labels["window_id"]) != set(predictions["window_id"]):
        raise ValueError("labels.csv et predictions.jsonl ne contiennent pas les mêmes fenêtres.")
    windows = labels.merge(predictions, on="window_id")
    windows["attack"] = windows["label"] == 1
    windows["rules"] = windows["baseline_hit"].str.lower() == "true"
    windows["ml"] = windows["decision"] == "alert"
    return windows, thresholds


def load_evidence(folder):
    path = Path(folder) / "evidence.jsonl"
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return {row["window_id"]: row for row in rows}


def load_model(folder):
    path = Path(folder) / "model.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def known(windows):
    return windows[windows["scenario_id"] != "A4"]


def outcome(attack, rules, ml):
    if rules == ml:
        return "same"
    if attack:
        return "gain" if ml else "loss"
    return "added" if ml else "avoided"


def decide(windows, low, high):
    crossed = low > high
    if crossed:
        low = high = round((low + high) / 2, 4)
    score = windows["score"]
    suspicious = score >= high if crossed else score > high
    uncertain = ~suspicious & (score >= low) & (not crossed)
    result = windows.copy()
    result["ml"] = suspicious | (uncertain & windows["rules"])
    result["zone"] = "benign"
    result.loc[uncertain, "zone"] = "uncertain"
    result.loc[suspicious, "zone"] = "suspicious"
    return result


def count_at(windows, low, high):
    result = compare(decide(windows, low, high))
    ml = result["ml"]
    return {
        "alerts": ml["detected"] + (ml["false_alerts"] or 0),
        "false_alerts": ml["false_alerts"] or 0,
        "missed": ml["missed"],
        "review": result["review"],
    }


def ratio(part, total):
    return part / total if total else None


def measure(windows, configuration):
    attack, alert = windows["attack"], windows[configuration]
    detected = int((attack & alert).sum())
    has_benign = bool((~attack).any())
    false_alerts = int((~attack & alert).sum()) if has_benign else None
    return {
        "detected": detected,
        "missed": int((attack & ~alert).sum()),
        "false_alerts": false_alerts,
        "precision": ratio(detected, detected + false_alerts) if has_benign else None,
        "recall": ratio(detected, int(attack.sum())),
    }


def compare(windows):
    return {
        "windows": len(windows),
        "attacks": int(windows["attack"].sum()),
        "rules": measure(windows, "rules"),
        "ml": measure(windows, "ml"),
        "review": int((windows["zone"] == "uncertain").sum()),
    }


def by_scenario(windows):
    rows = []
    for code, (name, note) in ATTACKS.items():
        group = windows[windows["scenario_id"] == code]
        if len(group):
            rows.append((name, note, len(group), int(group["rules"].sum()), int(group["ml"].sum())))
    return rows


def model_errors(windows):
    benign, attack = windows[~windows["attack"]], windows[windows["attack"]]
    return {
        "benign_as_suspicious": ratio(int((benign["zone"] == "suspicious").sum()), len(benign)),
        "attack_as_benign": ratio(int((attack["zone"] == "benign").sum()), len(attack)),
    }


def gap(difference, one, many):
    if difference == 0:
        article = "d'" if many[0] in "aeiou" else "de "
        return f"autant {article}{many}"
    size = abs(difference)
    return f"{size} {many if size > 1 else one} de {'plus' if difference > 0 else 'moins'}"


def summary(result):
    rules, ml = result["rules"], result["ml"]
    parts = [gap(ml["detected"] - rules["detected"], "attaque détectée", "attaques détectées")]
    if ml["false_alerts"] is not None:
        parts.append(gap(ml["false_alerts"] - rules["false_alerts"], "fausse alerte", "fausses alertes"))
    return f"Avec le ML : {' et '.join(parts)}."
