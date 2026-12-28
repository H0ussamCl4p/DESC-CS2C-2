import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "infra"), str(ROOT / "libs" / "common")]

import aws
import send
from wazuh_client import WazuhIndexer

REMOTE = "desc/data/processed/predictions.jsonl"
FIELDS = {"source_app", "timestamp", "window_id", "score", "zone", "baseline_hit", "decision", "model_version"}
WAIT = 60


def read_predictions(text):
    events = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        event = json.loads(line)
        if set(event) != FIELDS or event["source_app"] != "k8s-ml":
            raise ValueError(f"ligne {number} : champs différents du format 4")
        if not send.WINDOW_ID.fullmatch(event["window_id"]) or not 0 <= event["score"] <= 1:
            raise ValueError(f"ligne {number} : window_id ou score invalide")
        if event["zone"] not in ("suspicious", "uncertain", "benign") or event["baseline_hit"] not in ("true", "false"):
            raise ValueError(f"ligne {number} : zone ou baseline_hit invalide")
        if event["decision"] != send.decide(event["zone"], event["baseline_hit"]):
            raise ValueError(f"ligne {number} : la décision ne correspond pas à la zone")
        events.append(event)
    return events


def key(event):
    return event["window_id"], event["model_version"]


def select_new(events, present):
    known = {key(event) for event in present}
    new = []
    for event in events:
        if key(event) not in known:
            known.add(key(event))
            new.append(event)
    return new


def run_remote(server, command, content=None):
    result = subprocess.run([*aws.ssh_command(server), command], input=content, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip())
    return result.stdout.decode("utf-8")


def count_archived(client, events):
    wanted = {key(event) for event in events}
    query = {"bool": {"filter": [
        {"term": {"data.source_app": "k8s-ml"}},
        {"terms": {"data.model_version": sorted({version for window, version in wanted})}},
    ]}}
    found = {(row["data"]["window_id"], row["data"]["model_version"]) for row in client.search("wazuh-archives-*", query)}
    return len(wanted & found)


def publish(path):
    events = read_predictions(Path(path).read_text(encoding="utf-8"))
    if not events:
        raise ValueError("aucune prédiction dans le fichier")
    server = aws.find_server()
    if not server or server["State"]["Name"] != "running":
        raise RuntimeError("le serveur AWS n'est pas allumé")
    present = run_remote(server, f"cat {REMOTE}")
    if present and not present.endswith("\n"):
        raise ValueError("la dernière ligne du fichier du serveur est incomplète")
    new = select_new(events, read_predictions(present))
    if new:
        text = "".join(json.dumps(event, separators=(",", ":")) + "\n" for event in new)
        run_remote(server, f"cat >> {REMOTE}", text.encode())
    print(f"{len(new)} prédictions envoyées, {len(events) - len(new)} déjà présentes.")

    client = WazuhIndexer()
    limit = time.monotonic() + WAIT
    while (count := count_archived(client, events)) < len(events) and time.monotonic() < limit:
        time.sleep(2)
    print(f"{count} sur {len(events)} retrouvées dans Wazuh.")
    return count == len(events)


def main():
    parser = argparse.ArgumentParser(description="Envoie predictions.jsonl au serveur partagé et vérifie son arrivée dans Wazuh.")
    parser.add_argument("predictions", help="fichier écrit par send.py")
    args = parser.parse_args()
    try:
        complete = publish(args.predictions)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, aws.AwsError, requests.RequestException) as error:
        sys.exit(f"Envoi non terminé : {error}")
    if not complete:
        sys.exit("Il manque des prédictions dans Wazuh. Relancer la commande : rien ne sera envoyé deux fois.")


if __name__ == "__main__":
    main()
