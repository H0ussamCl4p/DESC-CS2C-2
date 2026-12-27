import argparse
import json
import re
import sys
from pathlib import Path

PREFIX = "system:serviceaccount:"
RULES = {"100101": "R1", "100103": "R2", "100104": "R3", "100105": "R4", "100107": "R1"}
TIME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}):[0-9]{2}(\.[0-9]+)?Z")
WINDOW_ID = re.compile(r"[a-z0-9-]+:[a-z0-9.-]+:[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z")


def find_window(event):
    if not isinstance(event["auditID"], str) or not event["auditID"]:
        raise ValueError("auditID invalide")
    account = event["user"]["username"].removeprefix(PREFIX)
    time = TIME.fullmatch(event["requestReceivedTimestamp"])
    window_id = f"{account}:{time[1]}:00Z" if time else ""
    if not WINDOW_ID.fullmatch(window_id):
        raise ValueError("compte ou heure invalide")
    return window_id


def read_objects(path):
    with open(path, encoding="utf-8-sig") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"{path}, ligne {number} : JSON illisible") from None
            if not isinstance(value, dict):
                raise ValueError(f"{path}, ligne {number} : objet JSON attendu")
            yield number, value


def read_predictions(path):
    predictions = {}
    for number, row in read_objects(path):
        window_id = row.get("window_id")
        if not isinstance(window_id, str) or not WINDOW_ID.fullmatch(window_id):
            raise ValueError(f"{path}, ligne {number} : window_id invalide")
        if window_id in predictions:
            raise ValueError(f"{path}, ligne {number} : fenêtre en double, {window_id}")
        if row.get("baseline_hit") not in ("true", "false"):
            raise ValueError(f'{path}, ligne {number} : baseline_hit doit valoir "true" ou "false"')
        predictions[window_id] = row["baseline_hit"] == "true"
    if not predictions:
        raise ValueError(f"{path} ne contient aucune prédiction")
    return predictions


def clean(event):
    ref = event.get("objectRef") or {}
    resource = ref.get("resource") or ""
    if ref.get("subresource"):
        resource += f"/{ref['subresource']}"
    return {
        "time": event["requestReceivedTimestamp"],
        "verb": event["verb"],
        "resource": resource,
        "namespace": ref.get("namespace") or "",
        "name": ref.get("name") or "",
        "code": int((event.get("responseStatus") or {}).get("code") or 0),
        "audit_id": event["auditID"],
    }


def read_events(path):
    windows, seen, unreadable = {}, set(), 0
    with open(path, encoding="utf-8") as file:
        for line in file:
            try:
                event = json.loads(line)
                if event["stage"] != "ResponseComplete" or not event["user"]["username"].startswith(PREFIX):
                    continue
                window_id, row = find_window(event), clean(event)
            except (ValueError, KeyError, TypeError, AttributeError):
                unreadable += 1
                continue
            if row["audit_id"] not in seen:
                seen.add(row["audit_id"])
                windows.setdefault(window_id, []).append(row)
    for rows in windows.values():
        rows.sort(key=lambda row: (row["time"].rstrip("Z"), row["audit_id"]))
    return windows, seen, unreadable


def read_alerts(path):
    alerts = []
    for number, alert in read_objects(path):
        try:
            alert = alert.get("_source", alert)
            rule = RULES.get(str(alert["rule"]["id"]))
            if rule is None:
                continue
            event = alert["data"]
            if not event["user"]["username"].startswith(PREFIX):
                raise ValueError
            alerts.append((find_window(event), rule, event["auditID"]))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ValueError(
                f"{path}, ligne {number} : alerte inutilisable, il faut rule.id, data.auditID, "
                "data.user.username et data.requestReceivedTimestamp"
            ) from None
    return alerts


def find_warnings(predictions, windows, seen, alerts, unreadable):
    rules = {window_id for window_id, rule, audit_id in alerts}
    checks = [
        ("fenêtres avec baseline_hit à true, mais aucune règle trouvée", [w for w, hit in predictions.items() if hit and w not in rules]),
        ("fenêtres avec baseline_hit à false, mais au moins une règle trouvée", [w for w, hit in predictions.items() if not hit and w in rules]),
        ("fenêtres prédites sans aucun événement", [w for w in predictions if w not in windows]),
        ("fenêtres avec une alerte, mais sans prédiction", sorted(rules - set(predictions))),
        ("requêtes en alerte absentes du journal d'audit", sorted({audit_id for w, rule, audit_id in alerts} - seen)),
    ]
    warnings = [f"{len(found)} {text}, par exemple {found[0]}" for text, found in checks if found]
    if unreadable:
        warnings.append(f"{unreadable} lignes illisibles ignorées dans le journal d'audit")
    return warnings


def build(events_path, alerts_path, predictions_path, output_path):
    output = Path(output_path)
    if output.resolve() in {Path(path).resolve() for path in (events_path, alerts_path, predictions_path)}:
        raise ValueError("le fichier de sortie est aussi un fichier d'entrée")
    predictions = read_predictions(predictions_path)
    alerts = read_alerts(alerts_path)
    windows, seen, unreadable = read_events(events_path)
    rules = {}
    for window_id, rule, audit_id in alerts:
        rules.setdefault(window_id, set()).add(rule)
    rows = [
        {"window_id": window_id, "rules": sorted(rules.get(window_id, ())), "events": windows.get(window_id, [])}
        for window_id in predictions
    ]
    text = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    return rows, find_warnings(predictions, windows, seen, alerts, unreadable)


def main():
    parser = argparse.ArgumentParser(description="Relie chaque prédiction aux règles Wazuh et au journal d'audit.")
    parser.add_argument("events", help="JSONL : événements d'audit Kubernetes d'origine")
    parser.add_argument("alerts", help="JSONL : alertes exportées de wazuh-alerts-*")
    parser.add_argument("predictions", help="JSONL : prédictions, format 4")
    parser.add_argument("output", help="fichier evidence.jsonl à écrire")
    args = parser.parse_args()
    try:
        rows, warnings = build(args.events, args.alerts, args.predictions, args.output)
    except (OSError, ValueError) as error:
        sys.exit(f"Rien n'a été écrit : {error}")
    for warning in warnings:
        print(f"Attention : {warning}", file=sys.stderr)
    with_rules = sum(bool(row["rules"]) for row in rows)
    print(f"{len(rows)} fenêtres écrites, dont {with_rules} avec au moins une règle.")


if __name__ == "__main__":
    main()
