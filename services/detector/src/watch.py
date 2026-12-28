import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "jobs" / "ml-pipeline"), str(ROOT / "libs" / "common")]

import extract
import features
import send
from wazuh_client import WazuhIndexer

RULES = ["100101", "100103", "100104", "100105", "100107"]
MINUTE = timedelta(minutes=1)
MARGIN = timedelta(minutes=15)
DELAY = timedelta(seconds=15)
VERSION = "v1-live"


class WazuhSource:
    def __init__(self):
        self.client = WazuhIndexer()

    def events(self, start, end):
        found = extract.read_wazuh(self.client, "wazuh-archives-*", start, end, MARGIN)
        return extract.select(found, start, end)

    def hits(self, start, end):
        return {alert["window_id"] for alert in extract.read_alerts(self.client, start, end, MARGIN, RULES)}


class Watcher:
    def __init__(self, source, model, limits, rbac, history_start, start):
        self.source = source
        self.model = model
        self.limits = limits
        self.rbac = rbac
        self.next = start
        self.history = self.read(history_start, start)

    def read(self, start, end):
        if start >= end:
            return []
        return [event for event in self.source.events(start, end)
                if event["user"]["username"].removeprefix(features.PREFIX) in self.rbac]

    def step(self, now):
        end = (now - DELAY).replace(second=0, microsecond=0)
        if end <= self.next:
            return []
        events = self.read(self.next, end)
        hits = self.source.hits(self.next, end) if events else set()
        history = self.history + events
        first = self.next.strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = [row for row in features.compute(history, self.rbac) if row[0][-20:] >= first] if events else []
        predictions = self.predict(rows, hits, now)
        self.history, self.next = history, end
        return predictions

    def predict(self, rows, hits, now):
        if not rows:
            return []
        table = pd.DataFrame(rows, columns=features.COLUMNS)
        scores = self.model["model"].predict_proba(table[self.model["columns"]].astype(float))[:, 1]
        return [send.build_event(window, float(score), "true" if window in hits else "false",
                                 self.limits, VERSION, now)
                for window, score in zip(table.window_id, scores)]


def save(path, predictions):
    sent = send.already_sent(path)
    new = [event for event in predictions if (event["window_id"], event["model_version"]) not in sent]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as file:
        file.writelines(json.dumps(event, separators=(",", ":")) + "\n" for event in new)
    return new


def publish_all(path):
    import publish
    try:
        return publish.publish(path)
    except (OSError, ValueError, RuntimeError, publish.aws.AwsError, requests.RequestException) as error:
        print(f"Envoi reporté à la minute suivante : {error}", file=sys.stderr)
        return False


def run(watcher, output, server):
    pending = False
    while True:
        try:
            predictions = watcher.step(datetime.now(timezone.utc))
        except requests.RequestException as error:
            print(f"Wazuh ne répond pas, nouvel essai dans une minute : {error}", file=sys.stderr)
            predictions = []
        for event in save(output, predictions):
            print(f"{event['window_id']}  score {event['score']:.2f}  {event['decision']}", flush=True)
            pending = True
        if server and pending:
            pending = not publish_all(output)
        after = datetime.now(timezone.utc) - DELAY
        time.sleep((MINUTE - timedelta(seconds=after.second, microseconds=after.microsecond)).total_seconds())


def main():
    data = ROOT / "data"
    parser = argparse.ArgumentParser(description="Donne un score à chaque minute terminée.")
    parser.add_argument("--model", type=Path, default=data / "processed" / "model.joblib")
    parser.add_argument("--thresholds", type=Path, default=data / "processed" / "thresholds.json")
    parser.add_argument("--rbac", type=Path, default=data / "raw" / "rbac.json")
    parser.add_argument("--output", type=Path, default=data / "processed" / "live.jsonl")
    parser.add_argument("--history", type=int, default=120, help="minutes lues avant le départ")
    parser.add_argument("--server", action="store_true", help="envoyer aussi au serveur partagé")
    args = parser.parse_args()
    start = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    try:
        watcher = Watcher(WazuhSource(), joblib.load(args.model), send.read_thresholds(args.thresholds),
                          json.loads(args.rbac.read_text(encoding="utf-8")),
                          start - timedelta(minutes=args.history), start)
        print(f"{len(watcher.history)} événements relus. Score chaque minute, Ctrl+C pour arrêter.", flush=True)
        run(watcher, args.output, args.server)
    except KeyboardInterrupt:
        print("Arrêt.")
    except (OSError, ValueError, KeyError, requests.RequestException) as error:
        sys.exit(f"Arrêt : {error}")


if __name__ == "__main__":
    main()
