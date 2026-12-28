"""T12, T19 à T21 : entraînement, choix du modèle et calibration. La partie test n'est jamais lue."""
import argparse
import csv
import json
import math
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from scipy.stats import loguniform, randint
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import ParameterSampler
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore", category=FutureWarning)
SEED = 42
TRIALS = 40
ALPHA = 0.05
MINIMUM = 19
MODELS = {
    "Régression logistique": (
        lambda p: make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, random_state=SEED, **p)),
        {"C": loguniform(1e-3, 1e2), "class_weight": [None, "balanced"]},
    ),
    "Random Forest": (
        lambda p: RandomForestClassifier(random_state=SEED, n_jobs=1, **p),
        {"n_estimators": randint(100, 501), "max_depth": [3, 5, 8, 12, None],
         "min_samples_leaf": randint(1, 11), "max_features": ["sqrt", 0.5, None],
         "class_weight": [None, "balanced"]},
    ),
}


def load(data, capture):
    table = pd.read_csv(capture / "features.csv")
    split = pd.read_csv(data / "split.csv")
    labels = pd.read_csv(data / "labels.csv")
    split = split[split.part != "test"]
    table = table.merge(split, on="window_id").merge(labels, on="window_id", validate="1:1")
    if len(table) != len(split):
        raise ValueError("des fenêtres n'ont pas de variables ou d'étiquette")
    return table


def search(name, columns, train, validation):
    build, space = MODELS[name]
    best = None
    for settings in ParameterSampler(space, TRIALS, random_state=SEED):
        model = build(settings).fit(train[columns], train.label)
        score = average_precision_score(validation.label, model.predict_proba(validation[columns])[:, 1])
        # À égalité, le premier essai est gardé.
        if best is None or score > best[0] + 1e-12:
            best = (score, settings, model)
    return best


def conformal_thresholds(labels, scores):
    """high : 5 % des normales au plus au-dessus. low : 5 % des attaques au plus en dessous."""
    normal = np.sort(scores[labels == 0])
    attack = np.sort(scores[labels == 1])
    if min(len(normal), len(attack)) < MINIMUM:
        raise ValueError("pas assez de fenêtres pour calibrer")
    high = normal[math.ceil((len(normal) + 1) * (1 - ALPHA)) - 1]
    low = attack[math.floor((len(attack) + 1) * ALPHA) - 1]
    return float(low), float(high), len(normal), len(attack)


def plain(settings):
    return {k: (v.item() if hasattr(v, "item") else v) for k, v in settings.items()}


def main():
    parser = argparse.ArgumentParser(description="Entraînement et calibration (T12)")
    parser.add_argument("--capture", type=Path, default=ROOT / "data" / "raw" / "capture")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()

    table = load(args.data, args.capture)
    parts = {p: table[table.part == p] for p in ("train", "validation_a", "validation_b")}
    for p, rows in parts.items():
        print(f"{p} : {(rows.label == 0).sum()} normales, {rows.label.sum()} attaques")
    columns = [c for c in table.columns if c not in ("window_id", "part", "label", "scenario_id")]
    without = [c for c in columns if not c.startswith("rbac_")]

    results = {}
    for name in MODELS:
        full = search(name, columns, parts["train"], parts["validation_a"])
        reduced = search(name, without, parts["train"], parts["validation_a"])
        results[name] = (*full, reduced[0])
        print(f"{name} : PR-AUC {full[0]:.4f} (sans rbac_ : {reduced[0]:.4f}) {plain(full[1])}")

    chosen = max(results, key=lambda n: results[n][0])
    score, settings, model, score_without = results[chosen]
    cal = parts["validation_b"]
    low, high, n_normal, n_attack = conformal_thresholds(
        cal.label.to_numpy(), model.predict_proba(cal[columns])[:, 1])
    print(f"Modèle retenu : {chosen} ; low = {low:.6f}, high = {high:.6f}")

    args.data.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "columns": columns, "name": chosen}, args.data / "model.joblib")
    thresholds = {"low": low, "high": high, "target_error": ALPHA, "fictional": False}
    report = {
        "fictional": False,
        "split": {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2},
        "models": [{"name": n, "pr_auc": round(float(r[0]), 4), "trials": TRIALS,
                    "settings": ", ".join(f"{k} = {round(v, 4) if isinstance(v, float) else v}"
                                          for k, v in plain(r[1]).items())}
                   for n, r in results.items()],
        "chosen": chosen,
        "rbac": {"without": round(float(score_without), 4), "with": round(float(score), 4)},
        "calibration": {"normal": n_normal, "attack": n_attack, "minimum": MINIMUM},
        "seed": SEED,
        "sklearn": sklearn.__version__,
    }
    for filename, content in (("thresholds.json", thresholds), ("model.json", report)):
        (args.data / filename).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
