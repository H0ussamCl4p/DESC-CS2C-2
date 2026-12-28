import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from base64 import b64encode
from pathlib import Path

INFRA = Path(__file__).resolve().parent
ROOT = INFRA.parent
RUNTIME = INFRA / "runtime"
ENV_FILE = ROOT / ".env"
KUBECONFIG = RUNTIME / "kubeconfig"
CLUSTER = "desc"
NODE = f"{CLUSTER}-control-plane"
NODE_IMAGE = "kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"
KIND_URL = "https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-"
KIND_FILES = {
    "windows-amd64": "4b22adaa135368c5a465d56bbd8e520cbea87272a06ca00b6078e7b81515c9fc",
    "linux-amd64": "aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d",
    "linux-arm64": "20022bee6cfcd5086cb7234d218e3454e6090022f2a8f55d1fa7fcf42c3867a2",
    "darwin-amd64": "5a99f26f57246dc9319dd294803313197a0f34d33c525b3ea8b655db5916ece0",
    "darwin-arm64": "0c8c7dbe5e23594a198b786c4bc13dacc101fa6196b0cb0b23a1ca44e61f4b4f",
}
REFUSED_LIST_RULE = "100107"
IMAGES = ("desc/wazuh-manager:4.14.12", "desc/wazuh-indexer:4.14.12")


class SetupError(Exception):
    pass


def step(text):
    print(f"\n== {text}", flush=True)


def run(*command, capture=False, check=True, stdin=None):
    result = subprocess.run(
        [str(part) for part in command], cwd=INFRA, input=stdin, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE if capture else None, stderr=subprocess.STDOUT if capture else None,
    )
    if check and result.returncode:
        raise SetupError(f"La commande a échoué : {' '.join(map(str, command))}\n{result.stdout or ''}")
    return (result.stdout or "").strip()


def compose(*arguments, dashboard=True, **options):
    profile = ["--profile", "dashboard"] if dashboard else []
    return run("docker", "compose", "--env-file", ENV_FILE, *profile, *arguments, **options)


def kubectl(*arguments, **options):
    return run("docker", "exec", "-i", NODE, "kubectl", "--kubeconfig", "/etc/kubernetes/admin.conf", *arguments,
               capture=True, **options)


def images_ready():
    return all(run("docker", "images", "-q", image, capture=True) for image in IMAGES)


def check_machine():
    step("1/5 Vérification de Docker")
    if not shutil.which("docker"):
        raise SetupError("Docker n'est pas installé. Installer Docker Desktop, puis relancer.")
    memory = run("docker", "info", "--format", "{{.MemTotal}}", capture=True, check=False).splitlines()
    if not memory or not memory[-1].isdigit() or memory[-1] == "0":
        raise SetupError("Docker ne répond pas. Démarrer Docker Desktop, attendre qu'il soit prêt, puis relancer.")
    gigabytes = int(memory[-1]) / 1024**3
    print(f"Docker répond, avec {gigabytes:.1f} Gio de mémoire.")
    if gigabytes < 5:
        raise SetupError("Il faut au moins 5 Gio de mémoire pour Docker (fichier .wslconfig sous Windows).")
    needed = 4 if images_ready() else 15
    if shutil.disk_usage(ROOT).free < needed * 1024**3:
        raise SetupError(f"Il faut au moins {needed} Gio libres sur le disque.")


def read_env():
    if not ENV_FILE.exists():
        return {}
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    pairs = (line.split("=", 1) for line in lines if "=" in line and not line.lstrip().startswith("#"))
    return {key.strip(): value.strip().strip("\"'") for key, value in pairs}


def prepare_env():
    step("2/5 Mots de passe et dossiers")
    for file in (RUNTIME / "audit" / "audit.log", ROOT / "data" / "processed" / "predictions.jsonl"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    values = read_env()
    defaults = {
        "WAZUH_INDEXER_URL": "https://localhost:9200",
        "WAZUH_INDEXER_USER": "admin",
        "WAZUH_INDEXER_VERIFY": "false",
    }
    for name in ("WAZUH_INDEXER_PASSWORD", "WAZUH_TEAM_PASSWORD", "WAZUH_DASHBOARD_PASSWORD", "WAZUH_API_PASSWORD"):
        defaults[name] = f"Aa1.{secrets.token_hex(12)}"
    missing = {name: value for name, value in defaults.items() if not values.get(name)}
    if missing:
        ENV_FILE.write_text("".join(f"{key}={value}\n" for key, value in {**values, **missing}.items()), encoding="utf-8")
        ENV_FILE.chmod(0o600)
        print("Fichier .env complété. Il reste sur cette machine.")
    else:
        print("Fichier .env déjà complet.")
    return {**values, **missing}


def fingerprint(folder):
    digest = hashlib.sha256()
    for file in sorted(path for path in folder.rglob("*") if path.is_file()):
        digest.update(file.name.encode() + file.read_bytes())
    return digest.hexdigest()[:16]


def start_wazuh(dashboard=False):
    step("3/5 Démarrage de Wazuh (plus de 2 Go à télécharger la première fois)")
    os.environ["DESC_CONFIG"] = fingerprint(INFRA / "wazuh")
    os.environ["DESC_RULES"] = fingerprint(ROOT / "detection" / "rules")
    broken = run("docker", "ps", "-aq", "--filter", "label=com.docker.compose.project=desc-wazuh",
                 "--filter", "health=unhealthy", capture=True).split()
    if broken:
        run("docker", "rm", "-f", *broken, capture=True)
    if not images_ready():
        compose("build", "manager", "indexer")
    try:
        compose("up", "-d", "--wait", "--wait-timeout", "600", dashboard=dashboard)
    except SetupError:
        print(compose("ps", "-a", capture=True, check=False))
        print(compose("logs", "--tail", "25", "indexer", "manager", capture=True, check=False))
        raise SetupError("Wazuh n'a pas démarré. Les derniers messages sont ci-dessus.") from None


def install_kind():
    machine = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower())
    name = f"{platform.system().lower()}-{machine}"
    if name not in KIND_FILES:
        raise SetupError(f"Système non pris en charge : {name}")
    target = RUNTIME / ("kind.exe" if platform.system() == "Windows" else "kind")
    if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != KIND_FILES[name]:
        with urllib.request.urlopen(KIND_URL + name, timeout=120) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != KIND_FILES[name]:
            raise SetupError("Le fichier kind téléchargé n'a pas l'empreinte attendue.")
        target.write_bytes(content)
        target.chmod(0o755)
    return target


def start_cluster():
    step("4/5 Démarrage du cluster kind")
    kind = install_kind()
    if CLUSTER in run(kind, "get", "clusters", capture=True).split():
        run("docker", "start", NODE, capture=True)
        print("Le cluster existe déjà.")
    else:
        run(kind, "create", "cluster", "--name", CLUSTER, "--image", NODE_IMAGE, "--config", "kind/cluster.yaml",
            "--kubeconfig", KUBECONFIG, "--wait", "180s")
    for _ in range(60):
        if "ok" == kubectl("get", "--raw", "/readyz", check=False):
            break
        time.sleep(2)
    else:
        raise SetupError("Le cluster ne répond pas.")
    run(kind, "export", "kubeconfig", "--name", CLUSTER, "--kubeconfig", KUBECONFIG, capture=True)


def search(env, index, query):
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    login = b64encode(f"{env['WAZUH_INDEXER_USER']}:{env['WAZUH_INDEXER_PASSWORD']}".encode()).decode()
    request = urllib.request.Request(
        f"https://localhost:9200/{index}/_search?ignore_unavailable=true", json.dumps({"query": query}).encode(),
        {"Content-Type": "application/json", "Authorization": f"Basic {login}"},
    )
    try:
        with urllib.request.urlopen(request, context=context, timeout=10) as response:
            return json.load(response)["hits"]["hits"]
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise SetupError("Wazuh refuse le mot de passe du fichier .env. "
                             "Il a changé depuis l'installation : lancer python infra/setup.py reset.") from None
        return []
    except OSError:
        return []


def check_chain(env):
    step("5/5 Contrôle : une demande dans le cluster doit arriver dans Wazuh")
    account = f"controle-{secrets.token_hex(3)}"
    kubectl("create", "namespace", "desc-controle", check=False)
    kubectl("create", "serviceaccount", account, "-n", "desc-controle")
    token = kubectl("create", "token", account, "-n", "desc-controle").splitlines()[-1]
    answer = run("docker", "exec", NODE, "kubectl", "--kubeconfig", "/dev/null", "--server", "https://127.0.0.1:6443",
                 "--certificate-authority", "/etc/kubernetes/pki/ca.crt", "--token", token,
                 "get", "secrets", "-n", "desc-controle", capture=True, check=False)
    if "forbidden" not in answer.lower():
        raise SetupError(f"Le compte de contrôle aurait dû être refusé : {answer}")
    username = {"term": {"data.user.username": f"system:serviceaccount:desc-controle:{account}"}}
    alert = {"bool": {"filter": [username, {"term": {"rule.id": REFUSED_LIST_RULE}}]}}
    start = time.monotonic()
    archived = alerted = False
    while time.monotonic() - start < 120 and not (archived and alerted):
        archived = archived or bool(search(env, "wazuh-archives-*", username))
        alerted = alerted or bool(search(env, "wazuh-alerts-*", alert))
        time.sleep(1)
    kubectl("delete", "namespace", "desc-controle", "--wait=false", check=False)
    print(f"Journal archivé : {'oui' if archived else 'NON'}. Alerte R1 créée : {'oui' if alerted else 'NON'}. "
          f"Durée : {time.monotonic() - start:.0f} s.")
    if not (archived and alerted):
        raise SetupError("La chaîne ne fonctionne pas. Lancer : python infra/setup.py logs")


def add_archives_view(env):
    login = b64encode(f"{env['WAZUH_INDEXER_USER']}:{env['WAZUH_INDEXER_PASSWORD']}".encode()).decode()
    pattern = {"attributes": {"title": "wazuh-archives-*", "timeFieldName": "timestamp"}}
    request = urllib.request.Request(
        "https://localhost:5601/api/saved_objects/index-pattern/wazuh-archives-*?overwrite=true",
        json.dumps(pattern).encode(),
        {"Content-Type": "application/json", "osd-xsrf": "true", "Authorization": f"Basic {login}"},
    )
    try:
        urllib.request.urlopen(request, context=ssl._create_unverified_context(), timeout=30).close()
    except OSError as error:
        raise SetupError(f"La vue des archives n'a pas été créée : {error}") from None


def install(dashboard=False):
    check_machine()
    env = prepare_env()
    start_wazuh(dashboard)
    start_cluster()
    check_chain(env)
    if dashboard:
        add_archives_view(env)
    screen = ("https://localhost:5601  (utilisateur admin, mot de passe WAZUH_INDEXER_PASSWORD dans .env)" if dashboard
              else "actif, sans écran. Pour l'écran : python infra/setup.py dashboard")
    print("\nTout fonctionne.\n"
          f"  Wazuh    {screen}\n"
          f"  Cluster  kubectl --kubeconfig {KUBECONFIG.relative_to(ROOT).as_posix()} get nodes")


def reload_rules():
    prepare_env()
    start_wazuh()
    print("Règles rechargées.")


def stop():
    run("docker", "stop", NODE, capture=True, check=False)
    compose("stop")
    print("Tout est arrêté. Les données sont gardées. Pour reprendre : python infra/setup.py")


def reset(confirmed):
    if not confirmed and input("Effacer le cluster et toutes les données Wazuh ? Taper oui : ").strip().lower() != "oui":
        print("Rien n'a été effacé.")
        return
    prepare_env()
    run(install_kind(), "delete", "cluster", "--name", CLUSTER, "--kubeconfig", KUBECONFIG)
    compose("down", "--volumes")
    for file in (RUNTIME / "audit").glob("audit*.log"):
        file.unlink()
    print("Tout est effacé. Pour réinstaller : python infra/setup.py")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Installe Wazuh et le cluster kind, puis contrôle la chaîne")
    parser.add_argument("action", nargs="?", default="install", choices=["install", "dashboard", "rules", "logs", "stop", "reset"])
    parser.add_argument("--yes", action="store_true", help="ne pas demander de confirmation pour reset")
    arguments = parser.parse_args()
    try:
        if arguments.action == "reset":
            reset(arguments.yes)
        elif arguments.action == "logs":
            compose("logs", "--tail", "60")
        else:
            {"install": install, "dashboard": lambda: install(dashboard=True), "rules": reload_rules, "stop": stop}[arguments.action]()
    except SetupError as error:
        print(f"\nERREUR : {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrompu. Relancer la même commande pour reprendre.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
