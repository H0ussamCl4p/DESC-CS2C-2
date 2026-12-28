"""Écrit scores.csv (window_id, score, baseline_hit) pour les fenêtres d'une période [start, end[."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description="Scores du modèle gelé (T22, T24)")
    for name in ("features", "alerts", "model", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--start", required=True, help="ex. 2026-12-28T13:15:00Z")
    parser.add_argument("--end", required=True)
    args = parser.parse_args()

    saved = joblib.load(args.model)
    table = pd.read_csv(args.features)
    minute = table.window_id.str[-20:]
    table = table[(minute >= args.start) & (minute < args.end)]
    with open(args.alerts, encoding="utf-8") as file:
        hits = {json.loads(line)["window_id"] for line in file if line.strip()}
    pd.DataFrame({
        "window_id": table.window_id,
        "score": saved["model"].predict_proba(table[saved["columns"]])[:, 1],
        "baseline_hit": ["true" if w in hits else "false" for w in table.window_id],
    }).to_csv(args.output, index=False)
    print(f"{len(table)} scores écrits dans {args.output}")


if __name__ == "__main__":
    main()
