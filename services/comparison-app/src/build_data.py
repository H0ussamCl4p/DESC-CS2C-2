import argparse
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

import build_evidence
import comparison


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_facts(thresholds, model):
    for name, facts in (("thresholds.json", thresholds), ("model.json", model)):
        if facts.get("fictional") is not False:
            raise ValueError(f"{name} doit contenir \"fictional\": false")
    if not all(0 <= thresholds[key] <= 1 for key in ("low", "high", "target_error")):
        raise ValueError("thresholds.json : low, high et target_error doivent être entre 0 et 1")
    if model["chosen"] not in [item["name"] for item in model["models"]] or len(model["models"]) < 2:
        raise ValueError("model.json : il faut au moins deux modèles, dont le modèle choisi")
    for item in model["models"]:
        item["pr_auc"], item["trials"], item["settings"]
    model["rbac"]["with"], model["rbac"]["without"]
    [model["split"][part] for part in ("train", "validation_a", "validation_b", "test")]
    [model["calibration"][part] for part in ("normal", "attack", "minimum")]


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_test_labels(source):
    rows = read_rows(source / "labels_test.csv")
    expected = {row["window_id"] for row in read_rows(source / "split.csv") if row["part"] == "test"}
    if {row["window_id"] for row in rows} != expected:
        raise ValueError("labels_test.csv ne contient pas exactement les fenêtres de test de split.csv")
    for row in rows:
        if row["scenario_id"] not in comparison.ACTIVITIES or row["label"] != str(int(row["scenario_id"].startswith("A"))):
            raise ValueError(f"étiquette incohérente : {row['window_id']}")
    if not rows:
        raise ValueError("aucune fenêtre de test")
    return rows


def select_predictions(path, version):
    rows = [row for number, row in build_evidence.read_objects(path) if row["model_version"] == version]
    if not rows:
        raise ValueError(f"aucune prédiction de la version {version}")
    return rows


def write(folder, labels, predictions, thresholds, model):
    with open(folder / "labels.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, ["window_id", "label", "scenario_id"], extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(labels)
    lines = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in predictions)
    (folder / "predictions.jsonl").write_text(lines, encoding="utf-8", newline="\n")
    for name, facts in (("thresholds.json", thresholds), ("model.json", model)):
        (folder / name).write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def build(source, capture, output, version="v1"):
    source, capture, output = Path(source), Path(capture), Path(output)
    thresholds, model = read_json(source / "thresholds.json"), read_json(source / "model.json")
    check_facts(thresholds, model)
    labels = read_test_labels(source)
    predictions = select_predictions(source / "predictions.jsonl", version)

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        write(folder, labels, predictions, thresholds, model)
        windows, limits = comparison.load(folder)
        expected = comparison.decide(windows, limits["low"], limits["high"])
        if (expected["zone"] != windows["zone"]).any() or (expected["ml"] != windows["ml"]).any():
            raise ValueError("des prédictions ne correspondent pas aux seuils de thresholds.json")
        evidence, warnings = build_evidence.build(
            capture / "events.jsonl", capture / "alerts.jsonl", folder / "predictions.jsonl", folder / "evidence.jsonl")
        hits = dict(zip(windows["window_id"], windows["rules"]))
        wrong = [row["window_id"] for row in evidence if bool(row["rules"]) != hits[row["window_id"]]]
        if wrong:
            raise ValueError(f"baseline_hit ne correspond pas aux alertes pour {len(wrong)} fenêtres, par exemple {wrong[0]}")
        empty = [row["window_id"] for row in evidence if not row["events"]]
        if empty:
            raise ValueError(f"{len(empty)} fenêtres sans événement d'audit, par exemple {empty[0]}")
        output.mkdir(parents=True, exist_ok=True)
        for file in folder.iterdir():
            shutil.copyfile(file, output / file.name)
    return comparison.compare(windows), warnings


def main():
    parser = argparse.ArgumentParser(description="Prépare les vrais résultats pour Streamlit. À lancer après le gel.")
    parser.add_argument("source", help="dossier avec labels_test.csv, split.csv, predictions.jsonl, thresholds.json et model.json")
    parser.add_argument("capture", help="dossier avec events.jsonl et alerts.jsonl")
    parser.add_argument("output", help="dossier à donner à COMPARISON_DATA")
    parser.add_argument("--model-version", default="v1")
    args = parser.parse_args()
    try:
        result, warnings = build(args.source, args.capture, args.output, args.model_version)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        sys.exit(f"Rien n'a été écrit : {error!r}")
    for warning in warnings:
        print(f"Attention : {warning}", file=sys.stderr)
    print(f"{result['windows']} fenêtres de test, dont {result['attacks']} attaques. {comparison.summary(result)}")
    print(f"Données prêtes dans {args.output}")


if __name__ == "__main__":
    main()
