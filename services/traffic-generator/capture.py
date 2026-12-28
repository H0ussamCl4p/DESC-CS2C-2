import argparse
import json
import secrets
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "infra"), str(HERE / "src")]
import aws
import environment
import essai

IMAGE = "desc/traffic-generator"
CONTAINER = "desc-capture"
SPLIT = {"train": 0.5, "validation_a": 0.15, "validation_b": 0.15, "test": 0.2}


def docker(server, *arguments, check=True):
    return subprocess.run([*aws.ssh_command(server), shlex.join(["docker", *arguments])], check=check)


def write(file, value):
    file.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def prepare():
    env = essai.read_env()
    essai.write_kubeconfig(env)
    items = list(environment.objects())
    spaces = [item for item in items if item[0] == "/api/v1/namespaces"]

    def token(account):
        space, name = account.split(":")
        answer = essai.cluster(env, "POST", f"/api/v1/namespaces/{space}/serviceaccounts/{name}/token", {"spec": {"expirationSeconds": 28800}})
        answer.raise_for_status()
        return account, answer.json()["status"]["token"]

    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda item: essai.create(env, *item), spaces))
        list(pool.map(lambda item: essai.create(env, *item), items[len(spaces):]))
        tokens = dict(pool.map(token, environment.ACCOUNTS))
    ca = essai.cluster(env, "GET", "/api/v1/namespaces/default/configmaps/kube-root-ca.crt")
    ca.raise_for_status()
    return {"server": "https://desc-control-plane:6443", "ca": ca.json()["data"]["ca.crt"], "tokens": tokens}


def start(server, folder, minutes, name):
    if minutes < 5:
        sys.exit("Une capture dure au moins 5 minutes.")
    if (folder / "plan.json").exists():
        sys.exit(f"{folder} contient déjà une capture : choisir un autre nom avec --name.")
    print("Comptes, droits et faux Secrets...", flush=True)
    access = prepare()
    folder.mkdir(parents=True, exist_ok=True)
    begin = datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=2)
    text = lambda minute: (begin + timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%SZ")
    write(folder / "plan.json", {"run": secrets.token_hex(3), "start": text(0), "end": text(minutes),
                                 "test_start": text(round(minutes * 0.8)), "split": SPLIT, "accounts": list(environment.ACCOUNTS)})
    write(folder / "access.json", access)
    print("Envoi et lancement...", flush=True)
    remote = f"desc-capture/{name}"
    pack = subprocess.run(["tar", "-cf", "-", "-C", str(HERE), "--exclude=__pycache__", "Dockerfile", ".dockerignore", "requirements.txt", "src",
                           "-C", str(folder), "plan.json", "access.json"], stdout=subprocess.PIPE, check=True).stdout
    subprocess.run([*aws.ssh_command(server), f"mkdir -p {remote} && chmod 700 {remote} && tar -xf - -C {remote}"], input=pack, check=True)
    docker(server, "build", "-q", "-t", IMAGE, remote)
    docker(server, "rm", CONTAINER, check=False)
    docker(server, "run", "-d", "--name", CONTAINER, "--network", "kind", "--read-only", "--cap-drop", "ALL", "--cap-add", "NET_ADMIN", "--cap-add", "DAC_OVERRIDE",
           "--memory", "128m", "--restart", "on-failure:5", "-v", f"/home/ubuntu/{remote}:/capture", IMAGE)
    print(f"Capture lancée de {text(0)} à {text(minutes)}. L'ordinateur peut être éteint.")


def fetch(server, folder, name):
    remote = f"desc-capture/{name}"
    pack = subprocess.run([*aws.ssh_command(server), f"tar -cf - -C {remote} plan.json execution_log.jsonl errors.jsonl"],
                          stdout=subprocess.PIPE, check=True).stdout
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "-xf", "-", "-C", str(folder)], input=pack, check=True)
    docker(server, "logs", CONTAINER, check=False)
    print(f"Journal copié dans {folder}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Capture du trafic en temps réel")
    parser.add_argument("action", choices=["start", "fetch", "stop"])
    parser.add_argument("--minutes", type=int, default=120)
    parser.add_argument("--name", default="capture", help="nom du dossier dans data/raw")
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        parser.error("--name accepte des lettres, des chiffres et des tirets")
    server = aws.find_server()
    if not server:
        sys.exit("Serveur AWS introuvable ou arrêté.")
    folder = ROOT / "data" / "raw" / args.name
    if args.action == "start":
        start(server, folder, args.minutes, args.name)
    elif args.action == "fetch":
        fetch(server, folder, args.name)
    else:
        docker(server, "stop", CONTAINER)


if __name__ == "__main__":
    main()
