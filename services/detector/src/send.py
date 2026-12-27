import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

WINDOW_ID = re.compile(r"[a-z0-9-]+:[a-z0-9.-]+:\d{4}-\d\d-\d\dT\d\d:\d\d:00Z")
COLUMNS = {"window_id", "score", "baseline_hit"}


def read_thresholds(path):
    limits = json.loads(Path(path).read_text(encoding="utf-8"))
    low, high = float(limits["low"]), float(limits["high"])
    if not (0 <= low <= 1 and 0 <= high <= 1):
        raise ValueError("les seuils doivent être entre 0 et 1")
    return low, high


def read_scores(path):
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        missing = COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"colonnes absentes : {', '.join(sorted(missing))}")
        rows = []
        seen = set()
        for line, row in enumerate(reader, start=2):
            window_id = row["window_id"] or ""
            if not WINDOW_ID.fullmatch(window_id):
                raise ValueError(f"ligne {line} : window_id invalide")
            if window_id in seen:
                raise ValueError(f"ligne {line} : fenêtre en double, {window_id}")
            seen.add(window_id)
            try:
                score = float(row["score"])
            except (TypeError, ValueError):
                raise ValueError(f"ligne {line} : score invalide") from None
            if not 0 <= score <= 1:
                raise ValueError(f"ligne {line} : le score doit être entre 0 et 1")
            if row["baseline_hit"] not in ("true", "false"):
                raise ValueError(f"ligne {line} : baseline_hit doit valoir true ou false")
            rows.append((window_id, score, row["baseline_hit"]))
    return rows


def find_zone(score, low, high):
    if low > high:
        middle = round((low + high) / 2, 4)
        return "suspicious" if score >= middle else "benign"
    if score > high:
        return "suspicious"
    return "uncertain" if score >= low else "benign"


def decide(zone, baseline_hit):
    if zone == "uncertain":
        return "alert" if baseline_hit == "true" else "no_alert"
    return "alert" if zone == "suspicious" else "no_alert"


def build_event(window_id, score, baseline_hit, limits, model_version, now):
    zone = find_zone(score, *limits)
    return {
        "source_app": "k8s-ml",
        "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_id": window_id,
        "score": score,
        "zone": zone,
        "baseline_hit": baseline_hit,
        "decision": decide(zone, baseline_hit),
        "model_version": model_version,
    }


def already_sent(path):
    if not path.exists():
        return set()
    content = path.read_text(encoding="utf-8")
    if content and not content.endswith("\n"):
        raise ValueError(f"la dernière ligne de {path} est incomplète")
    events = (json.loads(line) for line in content.splitlines() if line)
    return {(event["window_id"], event["model_version"]) for event in events}


def send(scores, thresholds, output, model_version, now=None):
    now = now or datetime.now(timezone.utc)
    output = Path(output)
    limits = read_thresholds(thresholds)
    rows = read_scores(scores)
    sent = already_sent(output)
    events = [
        build_event(*row, limits, model_version, now)
        for row in rows
        if (row[0], model_version) not in sent
    ]
    if events:
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "a", encoding="utf-8", newline="\n") as file:
            file.write("".join(json.dumps(event, separators=(",", ":")) + "\n" for event in events))
            file.flush()
            os.fsync(file.fileno())
    return events, len(rows) - len(events)


def main():
    parser = argparse.ArgumentParser(description="Envoie les prédictions vers Wazuh.")
    parser.add_argument("scores", help="CSV : window_id, score, baseline_hit")
    parser.add_argument("thresholds", help="JSON : low et high")
    parser.add_argument("output", help="fichier lu par Wazuh")
    parser.add_argument("--model-version", default="v1")
    args = parser.parse_args()
    try:
        events, skipped = send(args.scores, args.thresholds, args.output, args.model_version)
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Rien n'a été envoyé : {error}")
    alerts = sum(event["decision"] == "alert" for event in events)
    print(f"{len(events)} prédictions écrites, dont {alerts} alertes. {skipped} déjà envoyées.")


if __name__ == "__main__":
    main()
