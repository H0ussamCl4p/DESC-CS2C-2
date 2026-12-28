"""T17 : étiquettes et découpage, à partir du journal des scénarios et des événements extraits."""
import argparse
import csv
import json
import sys
from pathlib import Path

from check_capture import MIN_CALIBRATION, PARTS, build_windows, load_plan, part_of, read_log, show_time
from extract import PREFIX, parse_time

ROOT = Path(__file__).resolve().parents[2]


def read_events(path, accounts, start, end):
    """Heure de réception de chaque événement des comptes de la capture : {audit_id: heure}."""
    times = {}
    with open(path, encoding="utf-8") as file:
        for line in file:
            event = json.loads(line)
            account = event["user"]["username"].removeprefix(PREFIX)
            received = parse_time(event["requestReceivedTimestamp"])
            if account in accounts and start <= received < end:
                times[event["auditID"]] = received
    return times


def make_rows(calls, times, bounds):
    """Une ligne par fenêtre : identifiant, étiquette, scénario et part."""
    # Un appel absent des événements n'est pas dans les variables : il ne doit pas créer d'étiquette.
    known = [call for call in calls if call["audit_id"] in times]
    found = {audit_id: [(received, received)] for audit_id, received in times.items()}
    rows = []
    for (account, minute), window in build_windows(known, found).items():
        rows.append({"window_id": f"{account}:{show_time(minute)}", "label": int(window["attack"]),
                     "scenario_id": window["scenario"], "part": part_of(minute, bounds)})
    return sorted(rows, key=lambda row: (row["window_id"][-20:], row["window_id"]))


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Étiquettes et découpage (T17)")
    parser.add_argument("folder", type=Path, help="dossier de la capture, ex. data/raw/capture")
    parser.add_argument("--events", type=Path, default=ROOT / "data" / "raw" / "events.jsonl")
    parser.add_argument("--features", type=Path, help="vérifier que features.csv a les mêmes fenêtres")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args(argv)

    try:
        plan = load_plan(args.folder / "plan.json")
        accounts = set(json.loads((args.folder / "plan.json").read_text(encoding="utf-8"))["accounts"])
        calls, invalid, truncated = read_log(args.folder / "execution_log.jsonl")
        times = read_events(args.events, accounts, plan["start"], plan["end"])
        features = None
        if args.features:
            with open(args.features, encoding="utf-8", newline="") as file:
                features = {row["window_id"] for row in csv.DictReader(file)}
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Fichier illisible : {error!r}", file=sys.stderr)
        return 1

    rows = make_rows(calls, times, plan["bounds"])
    logged = {call["audit_id"] for call in calls}
    problems = []
    if not rows:
        print("Aucun appel du journal n'est dans les événements : vérifiez la période extraite.", file=sys.stderr)
        return 1
    if invalid or truncated:
        problems.append(f"journal abîmé : {invalid} ligne(s) invalide(s), dernière ligne coupée : {truncated}")
    if logged - times.keys():
        problems.append(f"{len(logged - times.keys())} appel(s) du journal absent(s) des événements")
    if times.keys() - logged:
        problems.append(f"{len(times.keys() - logged)} événement(s) sans étiquette : un autre programme a utilisé ces comptes")
    if features is not None and features != {row["window_id"] for row in rows}:
        difference = features ^ {row["window_id"] for row in rows}
        problems.append(f"{len(difference)} fenêtre(s) différente(s) entre features.csv et les étiquettes")

    visible = [row for row in rows if row["part"] != "test"]
    hidden = [row for row in rows if row["part"] == "test"]
    columns = ["window_id", "label", "scenario_id"]
    write_csv(args.output / "labels.csv", columns, visible)
    write_csv(args.output / "labels_test.csv", columns, hidden)
    write_csv(args.output / "split.csv", ["window_id", "part"], rows)

    for part in PARTS[:3]:
        labels = [row["label"] for row in visible if row["part"] == part]
        print(f"{part} : {len(labels)} fenêtres, dont {sum(labels)} attaques")
        if part == "validation_b" and min(sum(labels), len(labels) - sum(labels)) < MIN_CALIBRATION:
            problems.append(f"validation_b a moins de {MIN_CALIBRATION} fenêtres d'une classe")
    print(f"test : {len(hidden)} fenêtres (étiquettes masquées jusqu'au gel)")
    print(f"Fichiers écrits dans {args.output}")
    print("labels_test.csv : fichier privé. Ne pas l'envoyer avant le tag freeze-v1.")
    for problem in problems:
        print(f"PROBLÈME : {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
