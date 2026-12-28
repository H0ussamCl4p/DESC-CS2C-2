import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

import requests

RULES = {
    "100101": "Liste des Secrets",
    "100107": "Liste des Secrets refusée",
    "100103": "Secret d'un autre espace",
    "100104": "2 refus en 1 minute",
    "100105": "10 lectures en 1 minute",
}
VERBS = {"get": "lit", "list": "liste", "watch": "surveille", "create": "crée", "delete": "supprime",
         "patch": "modifie", "update": "modifie"}
RECENT = timedelta(minutes=5)
RESOURCES = {"secrets": "un Secret", "pods": "un pod", "configmaps": "une configuration"}
FIELDS = ["timestamp", "rule.id", "data.auditID", "data.verb", "data.user.username", "data.objectRef.resource",
          "data.responseStatus.code", "data.requestReceivedTimestamp", "data.sourceIPs", "data.source_app",
          "data.window_id", "data.decision"]


def settings():
    names = ("WAZUH_URL", "WAZUH_INDEXER_URL", "WAZUH_INDEXER_USER", "WAZUH_INDEXER_PASSWORD", "KUBE_URL")
    values = {}
    for folder in Path(__file__).resolve().parents:
        file = folder / ".env"
        if file.is_file():
            lines = file.read_text(encoding="utf-8-sig").splitlines()
            values = dict(line.strip().split("=", 1) for line in lines if "=" in line)
            break
    return {name: os.environ.get(name) or values.get(name, "") for name in names}


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def simplify(identifier, source):
    data = source.get("data", {})
    if data.get("source_app") == "k8s-ml":
        alert = data.get("decision") == "alert"
        return {"id": identifier, "time": source["timestamp"], "kind": "prediction", "alert": alert,
                "text": f"Prédiction pour {data.get('window_id', 'une fenêtre')}",
                "rule": "alerte" if alert else "pas d'alerte"}
    if "auditID" not in data:
        return None
    account = data.get("user", {}).get("username", "inconnu").rsplit(":", 1)[-1]
    verb = data.get("verb", "")
    code = str(data.get("responseStatus", {}).get("code", ""))
    rule = RULES.get(source.get("rule", {}).get("id"))
    resource = data.get("objectRef", {}).get("resource", "")
    target = "les Secrets" if verb == "list" and resource == "secrets" else RESOURCES.get(resource, resource or "une adresse")
    delay = (moment(source["timestamp"]) - moment(data["requestReceivedTimestamp"])).total_seconds()
    return {
        "id": identifier, "time": source["timestamp"], "kind": "request", "alert": bool(rule), "rule": rule,
        "text": f"{account} {VERBS.get(verb, verb)} {target}",
        "secret": resource == "secrets" and code == "200",
        "refused": code == "403", "remote": len(data.get("sourceIPs", [])) > 1, "delay": max(delay, 0),
    }


def summarize(events, total, recent, alerts, predictions):
    delays = [event["delay"] for event in events if event["kind"] == "request"]
    return {"total": total, "recent": recent, "alerts": alerts, "predictions": predictions,
            "delay": round(median(delays), 1) if delays else None}


def reachable(url):
    try:
        return requests.get(url, timeout=4).ok
    except requests.RequestException:
        return False


def read(values, now=None):
    since = ((now or datetime.now(timezone.utc)) - RECENT).isoformat()
    window = {"range": {"timestamp": {"gte": since}}}
    body = {
        "size": 60, "track_total_hits": True, "sort": [{"timestamp": "desc"}], "_source": FIELDS,
        "aggs": {
            "recent": {"filter": window, "aggs": {"alerts": {"filter": {"terms": {"rule.id": list(RULES)}}}}},
            "predictions": {"filter": {"term": {"data.source_app": "k8s-ml"}}},
        },
    }
    answer = requests.post(
        f"{values['WAZUH_INDEXER_URL']}/wazuh-archives-*/_search", json=body, timeout=8,
        auth=(values["WAZUH_INDEXER_USER"], values["WAZUH_INDEXER_PASSWORD"]),
    )
    answer.raise_for_status()
    found = answer.json()
    events = [simplify(hit["_id"], hit["_source"]) for hit in reversed(found["hits"]["hits"])]
    events = [event for event in events if event]
    groups = found["aggregations"]
    return {
        "mode": "live", "events": events,
        "stats": summarize(events, found["hits"]["total"]["value"], groups["recent"]["doc_count"],
                           groups["recent"]["alerts"]["doc_count"], groups["predictions"]["doc_count"]),
        "online": {"wazuh": True, "dashboard": reachable(f"{values['WAZUH_URL']}/app/login"),
                   "cluster": reachable(f"{values['KUBE_URL']}/readyz")},
    }


def replay(file):
    events = json.loads(Path(file).read_text(encoding="utf-8"))
    alerts = sum(event["alert"] for event in events)
    return {"mode": "replay", "events": events, "online": {},
            "stats": summarize(events, len(events), len(events), alerts, 0)}
