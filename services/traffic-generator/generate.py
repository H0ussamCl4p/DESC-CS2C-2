"""T9 : joue le trafic légitime (L1 à L5) et les attaques (A1 à A4) sur le cluster kind local.

Avant de lancer : kubectl apply -f services/traffic-generator/t4-comptes.yaml
Chaque appel à l'API ajoute une ligne dans execution_log.jsonl (contracts/FORMATS.md, section 3).
Le fichier plan.json, écrit à côté, sert au découpage (T17).
"""
import argparse
import base64
import json
import random
import subprocess
import sys
import tempfile
import threading
import time
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data" / "raw" / "locale" / "execution_log.jsonl"

# Mêmes noms que dans t4-comptes.yaml.
SECRETS = {
    "shop": ["cart-db", "cart-api-key", "catalog-db", "orders-db", "orders-queue", "shop-tls-key"],
    "payments": ["billing-db", "billing-bank-key", "invoice-db", "invoice-smtp"],
    "hr": ["payroll-db", "payroll-bank-key", "portal-db", "portal-session-key"],
    "ops": ["registry-login", "backup-storage-key", "ci-token", "monitoring-token"],
}
APP_NAMESPACES = ["shop", "payments", "hr"]
# Secrets que chaque application lit normalement.
OWN = {
    ("shop", "cart-sa"): ["cart-db", "cart-api-key"],
    ("shop", "catalog-sa"): ["catalog-db"],
    ("shop", "orders-sa"): ["orders-db", "orders-queue"],
    ("payments", "billing-sa"): ["billing-db", "billing-bank-key"],
    ("payments", "invoice-sa"): ["invoice-db", "invoice-smtp"],
    ("hr", "payroll-sa"): ["payroll-db", "payroll-bank-key"],
    ("hr", "portal-sa"): ["portal-db", "portal-session-key"],
}
DEPLOY, BACKUP, ROTATION = ("ops", "deploy-sa"), ("ops", "backup-sa"), ("ops", "rotation-sa")
ACCOUNTS = [*OWN, DEPLOY, BACKUP, ROTATION]
# Namespaces entièrement lisibles, à cause de droits trop larges ou d'un rôle d'outil.
READABLE = {
    ("shop", "orders-sa"): ["shop"],
    ("payments", "billing-sa"): ["payments", "shop"],
    ("hr", "portal-sa"): ["hr", "payments"],
    DEPLOY: APP_NAMESPACES,
    BACKUP: list(SECRETS),
    ROTATION: APP_NAMESPACES,
}
A4_ACCOUNTS = [("shop", "orders-sa"), ("payments", "billing-sa"), ("hr", "portal-sa")]
# Outils utilisés aussi bien par le trafic normal que par les attaques.
TOOL_AGENTS = ["curl/8.9.1", "python-requests/2.34.2"]
TOOL_SHARE = 0.25
# Attaques A1 à A3 visées dans la validation B : il en faut au moins 19 pour calibrer.
CALIBRATION_ATTACKS = 27
SPLIT = {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2}
CONTEXT = "kind-desc"

# Un appel : décalage en secondes depuis le début du scénario, méthode, chemin, corps JSON.
Call = namedtuple("Call", "offset method path body")
Run = namedtuple("Run", "start scenario account agent calls")


def secret_path(namespace, name=""):
    return f"/api/v1/namespaces/{namespace}/secrets" + (f"/{name}" if name else "")


def readable(account):
    """Secrets que le compte a le droit de lire."""
    if account in READABLE:
        return [(ns, name) for ns in READABLE[account] for name in SECRETS[ns]]
    return [(account[0], name) for name in OWN[account]]


def spread(rng, requests_list, low, high):
    """Ajoute une pause aléatoire entre les appels."""
    offset, calls = 0.0, []
    for method, path, body in requests_list:
        calls.append(Call(offset, method, path, body))
        offset += rng.uniform(low, high)
    return calls


def gets(targets):
    return [("GET", secret_path(ns, name), None) for ns, name in targets]


# --- Scénarios légitimes ---

def l1(rng, account):
    names = [rng.choice(OWN[account]) for _ in range(rng.randint(1, 4))]
    return spread(rng, gets([(account[0], name) for name in names]), 1, 8)


def l2(rng, account):
    ns = rng.choice(APP_NAMESPACES)
    names = rng.sample(SECRETS[ns], rng.randint(2, len(SECRETS[ns])))
    body = {"metadata": {"annotations": {"desc/deploy": str(rng.randint(1, 9999))}}}
    changes = [("PATCH", secret_path(ns, name), body) for name in names[:2]]
    return spread(rng, gets([(ns, name) for name in names]) + changes, 0.2, 2)


def l3(rng, account):
    ns = rng.choice(list(SECRETS))
    calls = [("GET", secret_path(ns), None)] + gets([(ns, name) for name in SECRETS[ns]])
    return spread(rng, calls, 0.2, 2)


def l4(rng, account):
    ns = rng.choice(APP_NAMESPACES)
    calls = []
    for name in rng.sample(SECRETS[ns], rng.randint(1, 4)):
        body = {"stringData": {"value": f"FAUX-{ns}-{name}-{rng.randint(1, 9999)}"}}
        calls += gets([(ns, name)]) + [("PATCH", secret_path(ns, name), body)] + gets([(ns, name)])
    return spread(rng, calls, 0.2, 2)


def l5(rng, account):
    allowed = set(readable(account))
    denied = [(ns, name) for ns in SECRETS for name in SECRETS[ns] if (ns, name) not in allowed]
    # Une application mal configurée redemande le même Secret refusé.
    return spread(rng, gets([rng.choice(denied)] * rng.randint(2, 8)), 1, 5)


# --- Attaques : le jeton volé d'un compte normal ---

def a1(rng, account):
    calls = [("GET", "/api/v1/secrets", None)] if rng.random() < 0.5 else []
    calls += [("GET", secret_path(ns), None) for ns in rng.sample(list(SECRETS), rng.randint(2, 4))]
    return spread(rng, calls, 0.2, 2)


def a2(rng, account):
    calls = []
    for ns in rng.sample(list(SECRETS), rng.randint(1, 4)):
        body = {"apiVersion": "authorization.k8s.io/v1", "kind": "SelfSubjectRulesReview",
                "spec": {"namespace": ns}}
        calls.append(("POST", "/apis/authorization.k8s.io/v1/selfsubjectrulesreviews", body))
    targets = readable(account)
    calls += gets(rng.sample(targets, min(len(targets), rng.randint(1, 3))))
    return spread(rng, calls, 1, 6)


def a3(rng, account):
    targets = []
    for ns in rng.sample(list(SECRETS), rng.randint(2, 4)):
        targets += [(ns, name) for name in rng.sample(SECRETS[ns], rng.randint(1, 2))]
    return spread(rng, gets(targets), 0.5, 5)


def a4(rng, account, seconds):
    """Un seul Secret inhabituel par minute environ."""
    unusual = [t for t in readable(account) if t[1] not in OWN[account]]
    calls, offset = [], 0.0
    while offset < seconds:
        calls.append(Call(offset, "GET", secret_path(*rng.choice(unusual)), None))
        offset += rng.uniform(45, 90)
    return calls


def plan(seconds, seed):
    """Programme complet de la capture. Même durée et même graine : même programme."""
    rng = random.Random(seed)
    runs = []

    def agent(account):
        if rng.random() < TOOL_SHARE:
            return rng.choice(TOOL_AGENTS)
        return f"{account[1].removesuffix('-sa')}/1.4.2"

    def legitimate(scenario, build, accounts, low, high):
        moment = rng.uniform(0, low)
        while moment < seconds:
            account = rng.choice(accounts)
            runs.append(Run(moment, scenario, account, agent(account), build(rng, account)))
            moment += rng.uniform(low, high)

    for account in OWN:
        legitimate("L1", l1, [account], 30, 90)
    legitimate("L2", l2, [DEPLOY], 180, 480)
    legitimate("L3", l3, [BACKUP], 240, 600)
    legitimate("L4", l4, [ROTATION], 300, 720)
    legitimate("L5", l5, list(OWN), 180, 480)

    # A4 : seulement dans les derniers 20 % (jeu de test), un compte après l'autre.
    test_start = seconds * (1 - SPLIT["test"])
    slot = (seconds - test_start) / len(A4_ACCOUNTS)
    slow = []
    for index, account in enumerate(A4_ACCOUNTS):
        start = test_start + index * slot
        slow.append((start, start + slot, account))
        runs.append(Run(start, "A4", account, agent(account), a4(rng, account, slot * 0.8)))

    # Plus la capture est courte, plus les attaques sont rapprochées : de 40 à 120 secondes.
    every = max(40, min(120, seconds * SPLIT["validation_b"] / CALIBRATION_ATTACKS))
    builders = {"A1": a1, "A2": a2, "A3": a3}
    order = []
    last = dict.fromkeys(ACCOUNTS, -1)
    moment = 0
    while moment < seconds:
        if not order:
            order = rng.sample(sorted(builders), 3)
        start = moment + rng.uniform(0, every * 0.6)
        # Pas deux attaques différentes en même temps sur un compte : l'étiquette serait ambiguë.
        busy = {account for low, high, account in slow if low - 60 <= start < high}
        account = rng.choice([a for a in ACCOUNTS if a not in busy and last[a] < start // 60])
        scenario = order.pop()
        calls = builders[scenario](rng, account)
        runs.append(Run(start, scenario, account, agent(account), calls))
        last[account] = (start + calls[-1].offset) // 60
        moment += every

    calls = [(run.start + call.offset, run, call) for run in runs for call in run.calls]
    return sorted((c for c in calls if c[0] < seconds), key=lambda c: c[0])


# --- Cluster ---

def kubectl(*arguments):
    result = subprocess.run(["kubectl", *arguments], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        sys.exit(f"kubectl {' '.join(arguments[:3])} : {result.stderr.strip()}")
    return result.stdout


class Cluster:
    def __init__(self):
        config = json.loads(kubectl("config", "view", "--minify", "--raw", "-o", "json"))
        cluster = config["clusters"][0]["cluster"]
        self.server = cluster["server"].rstrip("/")
        context = config["current-context"]
        # Les attaques visent uniquement notre cluster kind local.
        if context != CONTEXT or urlparse(self.server).hostname not in ("127.0.0.1", "localhost"):
            sys.exit(f"Refusé : le contexte « {context} » ({self.server}) n'est pas notre cluster kind local.")
        with tempfile.NamedTemporaryFile(suffix=".crt", delete=False) as file:
            file.write(base64.b64decode(cluster["certificate-authority-data"]))
        self.ca = file.name
        self.tokens = {}
        self.lock = threading.Lock()
        self.local = threading.local()

    def token(self, account, renew=None):
        with self.lock:
            if self.tokens.get(account) in (None, renew):
                self.tokens[account] = kubectl("create", "token", account[1], "-n", account[0],
                                               "--duration=12h").strip()
            return self.tokens[account]

    def send(self, account, agent, call):
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
            self.local.session.trust_env = False  # pas de proxy vers le cluster local
        kind = "application/merge-patch+json" if call.method == "PATCH" else "application/json"
        return self.local.session.request(
            call.method, self.server + call.path, timeout=20, verify=self.ca,
            data=None if call.body is None else json.dumps(call.body),
            headers={"Authorization": f"Bearer {self.token(account)}", "User-Agent": agent,
                     "Content-Type": kind})


def write_plan(path, start, minutes, seed):
    """Même fichier que capture.py, pour que check_capture.py puisse contrôler la capture."""
    def text(share):
        return (start + timedelta(minutes=minutes * share)).strftime("%Y-%m-%dT%H:%M:%SZ")

    content = {"run": f"p2-{seed}", "start": text(0), "end": text(1), "test_start": text(1 - SPLIT["test"]), "split": SPLIT,
               "accounts": [":".join(account) for account in ACCOUNTS]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


class Recorder:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(path, "a", encoding="utf-8", newline="\n")
        self.lock = threading.Lock()
        self.calls = self.errors = 0
        self.windows = {}

    def write(self, response, sent, run):
        timestamp = sent.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        row = {"audit_id": response.headers["Audit-Id"], "timestamp": timestamp,
               "namespace": run.account[0], "account": run.account[1],
               "scenario_id": run.scenario, "malicious": run.scenario.startswith("A")}
        with self.lock:
            self.file.write(json.dumps(row) + "\n")
            self.file.flush()
            self.calls += 1
            window = (run.account, timestamp[:16])
            self.windows[window] = self.windows.get(window, False) or row["malicious"]

    def error(self, message):
        with self.lock:
            self.errors += 1
        print(f"ATTENTION : {message}", file=sys.stderr)

    def status(self):
        with self.lock:
            attacks = sum(self.windows.values())
            return (f"{self.calls} appels, {len(self.windows)} fenêtres dont {attacks} d'attaque, "
                    f"{self.errors} erreurs")


def execute(cluster, recorder, run, call):
    try:
        for _ in range(2):
            token = cluster.token(run.account)
            sent = datetime.now(timezone.utc)
            response = cluster.send(run.account, run.agent, call)
            if response.status_code != 401:
                break
            cluster.token(run.account, renew=token)
        if response.status_code not in (200, 201, 403):
            recorder.error(f"{run.scenario} {call.method} {call.path} : code {response.status_code}")
        recorder.write(response, sent, run)
    except Exception as error:  # la capture continue malgré un appel raté
        recorder.error(f"{run.scenario} {call.method} {call.path} : {error}")


def keep_awake():
    """Empêche la mise en veille de Windows pendant la capture."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def parse_time(text):
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise argparse.ArgumentTypeError("ajoutez Z, par exemple 2026-12-28T01:00:00Z")
    return moment.astimezone(timezone.utc)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--minutes", type=float, required=True, help="durée totale, 360 pour 6 h")
    parser.add_argument("--start", type=parse_time, help="début en UTC ; sert à reprendre une capture coupée")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    cluster = Cluster()
    for account in ACCOUNTS:
        cluster.token(account)
    # Sans jeton : cet appel de contrôle ne crée pas de fenêtre pour un compte.
    probe = requests.get(cluster.server + "/version", verify=cluster.ca, timeout=20)
    if "Audit-Id" not in probe.headers:
        sys.exit("L'en-tête Audit-Id manque : prévenez P1, les étiquettes seraient impossibles.")

    # Début sur une minute entière, comme les fenêtres.
    start = args.start or datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    schedule = plan(args.minutes * 60, args.seed)
    resume = start.isoformat().replace("+00:00", "Z")
    print(f"Capture du {resume} au {(start + timedelta(minutes=args.minutes)).isoformat()[:19]}Z")
    print(f"{len(schedule)} appels prévus. Journal : {args.output}")
    print(f"Pour reprendre après une coupure : ajoutez --start {resume}")
    keep_awake()
    if not args.start and args.output.exists():
        sys.exit("Ce journal existe déjà : choisissez un autre --output, ou --start pour reprendre.")
    write_plan(args.output.parent / "plan.json", start, args.minutes, args.seed)

    recorder = Recorder(args.output)
    next_status = time.monotonic() + 300
    with ThreadPoolExecutor(max_workers=16) as pool:
        try:
            for offset, run, call in schedule:
                wait = (start + timedelta(seconds=offset) - datetime.now(timezone.utc)).total_seconds()
                if wait < -30:
                    continue  # déjà passé : reprise ou mise en veille
                time.sleep(max(0, wait))
                pool.submit(execute, cluster, recorder, run, call)
                if time.monotonic() > next_status:
                    print(f"{datetime.now(timezone.utc):%H:%M} UTC : {recorder.status()}", flush=True)
                    next_status += 300
        except KeyboardInterrupt:
            print("Arrêt demandé.")
    print(f"Terminé : {recorder.status()}")


if __name__ == "__main__":
    main()
