import argparse
import csv
import json
import sys

COLUMNS = [
    "window_id", "n_requests", "n_secret_reads", "n_secret_lists",
    "n_distinct_secrets", "n_distinct_namespaces", "n_403", "ratio_403",
    "new_ip", "new_user_agent", "rbac_sensitive_held", "rbac_share_used",
    "rbac_first_use",
]
PREFIX = "system:serviceaccount:"


def read_events(path, accounts):
    events = {}
    with open(path, encoding="utf-8") as file:
        for line in file:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict) or event.get("stage") != "ResponseComplete":
                continue
            username = event["user"]["username"]
            if username.startswith(PREFIX) and username.removeprefix(PREFIX) in accounts:
                events.setdefault(event["auditID"], event)
    return sorted(events.values(), key=lambda e: (e["requestReceivedTimestamp"], e["auditID"]))


def used_right(event, rights):
    ref = event.get("objectRef") or {}
    if ref.get("resource") != "secrets" or status(event) == 403:
        return None
    for namespace in (ref.get("namespace"), "*"):
        if (event["verb"], namespace) in rights:
            return event["verb"], namespace
    return None


def status(event):
    return int((event.get("responseStatus") or {}).get("code", 0))


def compute(events, rbac):
    windows = {}
    for event in events:
        account = event["user"]["username"].removeprefix(PREFIX)
        minute = event["requestReceivedTimestamp"][:16] + ":00Z"
        windows.setdefault((minute, account), []).append(event)

    seen_ips, seen_agents, seen_rights = set(), set(), set()
    rows = []
    for minute, account in sorted(windows):
        group = windows[minute, account]
        rights = {(r["verb"], r["namespace"]) for r in rbac[account]}
        refs = [(e["verb"], e.get("objectRef") or {}) for e in group]
        reads = [r for verb, r in refs if verb == "get" and r.get("resource") == "secrets"]
        lists = [r for verb, r in refs if verb == "list" and r.get("resource") == "secrets"]
        refused = sum(status(e) == 403 for e in group)
        ips = {(account, (e.get("sourceIPs") or [""])[0]) for e in group}
        agents = {(account, e.get("userAgent", "")) for e in group}
        used = {(account, right) for e in group if (right := used_right(e, rights))}
        share = len(used) / len(rights) if rights else 0
        rows.append([
            f"{account}:{minute}",
            len(group),
            len(reads),
            len(lists),
            len({(r.get("namespace"), r.get("name")) for r in reads}),
            len({r["namespace"] for _, r in refs if r.get("namespace")}),
            refused,
            f"{refused / len(group):.4f}",
            int(not ips <= seen_ips),
            int(not agents <= seen_agents),
            len(rights),
            f"{share:.4f}",
            int(not used <= seen_rights),
        ])
        seen_ips |= ips
        seen_agents |= agents
        seen_rights |= used
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("events")
    parser.add_argument("rbac")
    parser.add_argument("output")
    args = parser.parse_args()
    with open(args.rbac, encoding="utf-8") as file:
        rbac = json.load(file)
    rows = compute(read_events(args.events, rbac), rbac)
    with open(args.output, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    print(f"{len(rows)} fenêtres écrites", file=sys.stderr)


if __name__ == "__main__":
    main()
