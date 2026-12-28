import json
import secrets
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
SPACES = ("desc-essai", "desc-essai-voisin")
SECRETS = f"/api/v1/namespaces/{SPACES[0]}/secrets"
POD = f"/api/v1/namespaces/{SPACES[0]}/pods/inconnu"
CASES = [
    ("Lire un Secret, usage normal", SPACES[0], f"{SECRETS}/faux", 1, None),
    ("Lister les Secrets", SPACES[0], SECRETS, 1, "100101"),
    ("Lire un Secret d'un autre namespace", SPACES[1], f"{SECRETS}/faux", 1, "100103"),
    ("4 demandes refusées en 1 minute", SPACES[0], POD, 4, None),
    ("5 demandes refusées en 1 minute", SPACES[0], POD, 5, "100104"),
    ("9 lectures en 1 minute", SPACES[0], f"{SECRETS}/faux", 9, None),
    ("10 lectures en 1 minute", SPACES[0], f"{SECRETS}/faux", 10, "100105"),
]


def read_env():
    file = ROOT / ".env"
    if not file.exists():
        sys.exit("Fichier .env absent : copier equipe.env à la racine du dépôt, sous le nom .env")
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    env = dict(line.split("=", 1) for line in lines if "=" in line)
    if "KUBE_URL" not in env:
        sys.exit("Ce fichier .env n'est pas celui du serveur partagé. Demander equipe.env au responsable.")
    return env


def write_kubeconfig(env):
    file = ROOT / "infra" / "runtime" / "kubeconfig"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({
        "apiVersion": "v1", "kind": "Config", "current-context": "desc",
        "clusters": [{"name": "desc", "cluster": {"server": env["KUBE_URL"]}}],
        "users": [{"name": "equipe", "user": {"token": env["KUBE_TOKEN"]}}],
        "contexts": [{"name": "desc", "context": {"cluster": "desc", "user": "equipe"}}],
    }, indent=2), encoding="utf-8")


def cluster(env, method, path, body=None, token=None):
    headers = {"Authorization": f"Bearer {token or env['KUBE_TOKEN']}"}
    return requests.request(method, env["KUBE_URL"] + path, json=body, headers=headers, timeout=20)


def create(env, path, body):
    answer = cluster(env, "POST", path, body)
    if answer.status_code not in (201, 409):
        sys.exit(f"Le cluster a refusé une création : {answer.status_code} {answer.text[:200]}")


def prepare(env, accounts):
    for space in SPACES:
        create(env, "/api/v1/namespaces", {"metadata": {"name": space}})
    create(env, SECRETS, {"metadata": {"name": "faux"}, "stringData": {"valeur": "faux"}})
    rbac = f"/apis/rbac.authorization.k8s.io/v1/namespaces/{SPACES[0]}"
    create(env, f"{rbac}/roles", {
        "metadata": {"name": "lecture"},
        "rules": [{"apiGroups": [""], "resources": ["secrets"], "verbs": ["get", "list"]}],
    })
    for name, (_, space, *_) in zip(accounts, CASES):
        create(env, f"/api/v1/namespaces/{space}/serviceaccounts", {"metadata": {"name": name}})
        create(env, f"{rbac}/rolebindings", {
            "metadata": {"name": name},
            "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": "lecture"},
            "subjects": [{"kind": "ServiceAccount", "name": name, "namespace": space}],
        })


def play(env, name, case):
    _, space, path, times, _ = case
    answer = cluster(env, "POST", f"/api/v1/namespaces/{space}/serviceaccounts/{name}/token", {"spec": {}})
    token = answer.json()["status"]["token"]
    for _ in range(times):
        cluster(env, "GET", path, token=token)


def search(env, index, username):
    answer = requests.post(
        f"{env['WAZUH_INDEXER_URL']}/{index}/_search",
        json={"size": 100, "query": {"term": {"data.user.username": username}}},
        auth=(env["WAZUH_INDEXER_USER"], env["WAZUH_INDEXER_PASSWORD"]), timeout=20,
    )
    answer.raise_for_status()
    return [hit["_source"] for hit in answer.json()["hits"]["hits"]]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    env = read_env()
    write_kubeconfig(env)
    run = secrets.token_hex(3)
    accounts = [f"essai-{run}-{number}" for number in range(1, len(CASES) + 1)]
    users = [f"system:serviceaccount:{case[1]}:{name}" for name, case in zip(accounts, CASES)]
    try:
        print("Connexion au cluster et préparation des comptes...", flush=True)
        prepare(env, accounts)
        print("Envoi des demandes...", flush=True)
        for name, case in zip(accounts, CASES):
            play(env, name, case)
        print("Attente des journaux dans Wazuh...\n", flush=True)
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if all(len(search(env, "wazuh-archives-*", user)) >= case[3] for user, case in zip(users, CASES)):
                break
            time.sleep(2)
        time.sleep(10)
        success = True
        for user, (title, _, _, times, expected) in zip(users, CASES):
            archived = len(search(env, "wazuh-archives-*", user))
            alerts = sorted({alert["rule"]["id"] for alert in search(env, "wazuh-alerts-*", user)})
            correct = archived == times and alerts == ([expected] if expected else [])
            success = success and correct
            print(f"{'OK    ' if correct else 'ÉCHEC '} {title:<37} journaux {archived}/{times}  "
                  f"alerte {', '.join(alerts) or 'aucune'}")
    except requests.ConnectionError:
        sys.exit("Connexion impossible. Votre adresse a peut-être changé : ouvrir https://checkip.amazonaws.com "
                 "et envoyer le numéro au responsable du serveur.")
    print("\nTout fonctionne." if success else "\nAu moins un cas a échoué.")
    print(f"À retrouver dans Wazuh avec le mot : essai-{run}")
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
