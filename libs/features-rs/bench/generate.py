import datetime
import json
import random
import sys

SEED = 2026
ACCOUNTS = [f"{ns}:{name}-sa" for ns in ("shop", "pay") for name in "abcde"]
VERBS = ["get", "get", "get", "list", "watch", "update"]
START = datetime.datetime(2026, 12, 28)
CAPTURE_SECONDS = 6 * 3600


def make_event(rng, number, count):
    account = rng.choice(ACCOUNTS)
    namespace, name = account.split(":")
    received = START + datetime.timedelta(seconds=CAPTURE_SECONDS * number / count)
    timestamp = received.isoformat(timespec="microseconds") + "Z"
    target = rng.choice(["shop", "pay"])
    secret = f"secret-{rng.randint(1, 20)}"
    return {
        "kind": "Event",
        "apiVersion": "audit.k8s.io/v1",
        "level": "Metadata",
        "auditID": f"{number:08x}-0000-4000-8000-000000000000",
        "stage": "ResponseComplete",
        "requestURI": f"/api/v1/namespaces/{target}/secrets/{secret}",
        "verb": rng.choice(VERBS),
        "user": {
            "username": f"system:serviceaccount:{namespace}:{name}",
            "uid": "00000000-0000-4000-8000-000000000000",
            "groups": [
                "system:serviceaccounts",
                f"system:serviceaccounts:{namespace}",
                "system:authenticated",
            ],
            "extra": {
                "authentication.kubernetes.io/node-name": ["node"],
                "authentication.kubernetes.io/pod-name": [f"{name}-pod"],
                "authentication.kubernetes.io/pod-uid": [
                    "00000000-0000-4000-8000-000000000000"
                ],
            },
        },
        "sourceIPs": [f"10.244.0.{rng.randint(2, 20)}"],
        "userAgent": "curl/8.10.1",
        "objectRef": {
            "resource": rng.choice(["secrets", "configmaps"]),
            "namespace": target,
            "name": secret,
            "apiVersion": "v1",
        },
        "responseStatus": {"metadata": {}, "code": rng.choice([200, 200, 200, 403])},
        "requestReceivedTimestamp": timestamp,
        "stageTimestamp": timestamp,
        "annotations": {
            "authorization.k8s.io/decision": "allow",
            "authorization.k8s.io/reason": "RBAC: allowed by RoleBinding",
        },
    }


def main():
    count, events_path, rbac_path = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    rng = random.Random(SEED)
    with open(events_path, "w", encoding="utf-8") as file:
        for number in range(count):
            file.write(json.dumps(make_event(rng, number, count)) + "\n")
    rights = [{"verb": v, "namespace": n} for v in ("get", "list") for n in ("shop", "pay")]
    with open(rbac_path, "w", encoding="utf-8") as file:
        json.dump({account: rights for account in ACCOUNTS}, file)


if __name__ == "__main__":
    main()
