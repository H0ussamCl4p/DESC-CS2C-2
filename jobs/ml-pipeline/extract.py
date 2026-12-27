"""T7 : extrait les journaux d'audit Kubernetes (Wazuh ou fichier) vers events.jsonl."""
import argparse
import gzip
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "libs" / "common"))
from wazuh_client import WazuhIndexer  # noqa: E402

PREFIX = "system:serviceaccount:"


def parse_time(text):
    """'2026-12-28T01:15:00Z' -> date en UTC."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError(f"heure sans fuseau (ajoutez Z) : {text}")
    return moment.astimezone(timezone.utc)


def is_audit(event):
    return isinstance(event, dict) and "auditID" in event and "user" in event


def to_audit_event(document):
    """Retrouve l'événement d'audit d'origine dans un document Wazuh."""
    full_log = document.get("full_log", "")
    start = full_log.find("{")
    if start >= 0:
        try:
            event = json.loads(full_log[start:])
            if is_audit(event):
                return event
        except json.JSONDecodeError:
            pass
    data = document.get("data", {})
    return data if is_audit(data) else None


def read_wazuh(client, index, start, end, margin):
    # Filtre large sur l'heure d'arrivée dans Wazuh ; le filtre exact se fait ensuite.
    query = {"bool": {"filter": [
        {"exists": {"field": "data.auditID"}},
        {"range": {"timestamp": {
            "gte": (start - margin).isoformat(),
            "lt": (end + margin).isoformat(),
        }}},
    ]}}
    for document in client.search(index, query):
        event = to_audit_event(document)
        if event:
            yield event


def read_file(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as file:
        for line in file:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if is_audit(event):
                yield event


def select(events, start, end, namespace=None, account=None, verb=None,
           resource=None, all_users=False):
    """Période [début, fin[, filtres, sans doublon, trié par heure."""
    kept = {}
    for event in events:
        if event.get("stage") != "ResponseComplete":
            continue
        received = event.get("requestReceivedTimestamp")
        if not received or not start <= parse_time(received) < end:
            continue
        username = (event.get("user") or {}).get("username", "")
        is_account = username.startswith(PREFIX)
        if not all_users and not is_account:
            continue
        parts = username.removeprefix(PREFIX).split(":", 1) if is_account else []
        if namespace and (not parts or parts[0] != namespace):
            continue
        if account and (len(parts) < 2 or parts[1] != account):
            continue
        if verb and event.get("verb") != verb:
            continue
        if resource and (event.get("objectRef") or {}).get("resource") != resource:
            continue
        kept[event["auditID"]] = event
    return sorted(kept.values(), key=lambda e: (e["requestReceivedTimestamp"], e["auditID"]))


def read_alerts(client, start, end, margin, rule_ids):
    """Alertes des règles de référence R1 à R4 (pour baseline_hit)."""
    query = {"bool": {"filter": [
        {"terms": {"rule.id": rule_ids}},
        {"range": {"timestamp": {
            "gte": (start - margin).isoformat(),
            "lt": (end + margin).isoformat(),
        }}},
    ]}}
    alerts = []
    unreadable = 0
    for document in client.search("wazuh-alerts-*", query):
        event = to_audit_event(document)
        try:
            received = event["requestReceivedTimestamp"]
            username = event["user"]["username"]
            moment = parse_time(received)
        except (AttributeError, KeyError, TypeError, ValueError):
            unreadable += 1
            continue
        if not username.startswith(PREFIX) or not start <= moment < end:
            continue
        alerts.append({
            "window_id": f"{username.removeprefix(PREFIX)}:{received[:16]}:00Z",
            "audit_id": event["auditID"],
            "rule_id": document["rule"]["id"],
        })
    if unreadable:
        print(f"ATTENTION : {unreadable} alerte(s) illisible(s) ignorée(s). "
              "baseline_hit peut être faux.", file=sys.stderr)
    return alerts


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Extraction des journaux d'audit")
    parser.add_argument("--start", required=True, help="début inclus, ex. 2026-12-27T18:00:00Z")
    parser.add_argument("--end", required=True, help="fin exclue")
    parser.add_argument("--output", default=ROOT / "data" / "raw" / "events.jsonl")
    parser.add_argument("--from-file", help="lire un journal local au lieu de Wazuh")
    parser.add_argument("--index", default="wazuh-archives-*")
    parser.add_argument("--margin", type=int, default=15, help="retard toléré, en minutes")
    parser.add_argument("--namespace", help="namespace du compte de service")
    parser.add_argument("--account", help="nom du compte de service")
    parser.add_argument("--verb")
    parser.add_argument("--resource")
    parser.add_argument("--all-users", action="store_true")
    parser.add_argument("--rules", nargs="+", help="identifiants Wazuh des règles R1 à R4")
    parser.add_argument("--alerts-output", default=ROOT / "data" / "raw" / "alerts.jsonl")
    args = parser.parse_args(argv)

    start, end = parse_time(args.start), parse_time(args.end)
    if start >= end:
        parser.error("--start doit précéder --end")
    if args.rules and args.from_file:
        parser.error("--rules lit les alertes dans Wazuh : retirez --from-file")
    margin = timedelta(minutes=args.margin)

    try:
        client = None if args.from_file else WazuhIndexer()
        source = (read_file(args.from_file) if args.from_file
                  else read_wazuh(client, args.index, start, end, margin))
        events = select(source, start, end, args.namespace, args.account,
                        args.verb, args.resource, args.all_users)
        if not events:
            print("Aucun événement trouvé : rien n'a été écrit. "
                  "Vérifiez la période (en UTC) et les filtres.", file=sys.stderr)
            return 1
        write_jsonl(args.output, events)
        print(f"{len(events)} événements écrits dans {args.output}")
        print(f"Du {events[0]['requestReceivedTimestamp']} "
              f"au {events[-1]['requestReceivedTimestamp']}")
        if args.rules:
            alerts = read_alerts(client, start, end, margin, args.rules)
            write_jsonl(args.alerts_output, alerts)
            print(f"{len(alerts)} alertes de référence écrites dans {args.alerts_output}")
    except requests.RequestException as error:
        print(f"Erreur Wazuh : {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
