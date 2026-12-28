"""T18 : recompte les alertes R3 pour un autre X, car la capture a tourné avec X = 5.

Comme Wazuh, le compteur repart de zéro après chaque alerte.
"""
import json
import sys
from collections import defaultdict, deque

from extract import PREFIX, parse_time


def recount(events, limit):
    recent, alerts = defaultdict(deque), []
    for event in sorted(events, key=lambda e: e["requestReceivedTimestamp"]):
        if event.get("responseStatus", {}).get("code") != 403:
            continue
        account = event["user"]["username"].removeprefix(PREFIX)
        now = parse_time(event["requestReceivedTimestamp"])
        times = recent[account]
        times.append(now)
        while (now - times[0]).total_seconds() >= 60:
            times.popleft()
        if len(times) >= limit:
            alerts.append({"window_id": f"{account}:{now:%Y-%m-%dT%H:%M}:00Z",
                           "audit_id": event["auditID"], "rule_id": "100104"})
            times.clear()
    return alerts


def main():
    events_path, alerts_path, limit, output = sys.argv[1:]
    with open(events_path, encoding="utf-8") as file:
        alerts = recount((json.loads(line) for line in file), int(limit))
    with open(alerts_path, encoding="utf-8") as file:
        kept = [a for a in map(json.loads, file) if a["rule_id"] != "100104"]
    with open(output, "w", encoding="utf-8", newline="\n") as file:
        file.writelines(json.dumps(alert, ensure_ascii=False) + "\n" for alert in kept + alerts)


if __name__ == "__main__":
    main()
