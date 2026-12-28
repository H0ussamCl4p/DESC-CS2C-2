import argparse
import ipaddress
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGION = "eu-west-1"
IMAGE = "ami-06425da233ee9182e"
MACHINE = "m7i-flex.large"
NAME = "desc-wazuh"
KEY = Path.home() / ".ssh" / "desc-aws"
TAGS = f"Tags=[{{Key=Name,Value={NAME}}}]"
PORTS = ["5601", "9200", "16443"]
FILES = ["infra", "detection", "jobs", "libs", "contracts", "services", "tests"]
PREPARE = """set -e
sudo cloud-init status --wait >/dev/null || true
if ! command -v docker >/dev/null; then
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq docker.io docker-buildx docker-compose-v2 python3-requests >/dev/null
  sudo usermod -aG docker ubuntu
fi
mkdir -p ~/desc
docker --version 2>/dev/null || sudo docker --version
"""
TOOLS = """set -e
command -v kubectl >/dev/null || {
  docker cp -q desc-control-plane:/usr/bin/kubectl /tmp/kubectl
  sudo install -m 755 /tmp/kubectl /usr/local/bin/kubectl
}
echo 'export KUBECONFIG=/home/ubuntu/desc/infra/runtime/kubeconfig' | sudo tee /etc/profile.d/desc.sh >/dev/null
docker image rm wazuh/wazuh-manager:4.14.12 wazuh/wazuh-indexer:4.14.12 >/dev/null 2>&1 || true
docker builder prune -af >/dev/null
"""


class AwsError(Exception):
    pass


def aws(*arguments, check=True):
    command = ["aws", *arguments, "--region", REGION, "--output", "json"]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        if check:
            raise AwsError(result.stderr.strip())
        return None
    return json.loads(result.stdout) if result.stdout.strip() else {}


def my_address():
    with urllib.request.urlopen("https://checkip.amazonaws.com", timeout=10) as response:
        return response.read().decode().strip() + "/32"


def find_server():
    found = aws("ec2", "describe-instances", "--filters", f"Name=tag:Name,Values={NAME}",
                "Name=instance-state-name,Values=pending,running,stopping,stopped")
    servers = [server for group in found["Reservations"] for server in group["Instances"]]
    return servers[0] if servers else None


def find_group():
    groups = aws("ec2", "describe-security-groups", "--filters", f"Name=group-name,Values={NAME}")["SecurityGroups"]
    return groups[0]["GroupId"] if groups else None


def allow(address):
    group = find_group()
    rule = f"IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{{CidrIp={address}}}]"
    aws("ec2", "authorize-security-group-ingress", "--group-id", group, "--ip-permissions", rule, check=False)
    print("Adresse autorisée pour SSH.")


def ssh_command(server, *arguments):
    return ["ssh", "-i", str(KEY), "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
            "-o", "ServerAliveInterval=30", *arguments, f"ubuntu@{server['PublicIpAddress']}"]


def remote(server, script):
    return subprocess.run([*ssh_command(server), "bash -s"], input=script.encode()).returncode


def wait_ready():
    for _ in range(60):
        server = find_server()
        if server and server["State"]["Name"] == "running" and server.get("PublicIpAddress"):
            if subprocess.run([*ssh_command(server), "true"], capture_output=True).returncode == 0:
                return server
        time.sleep(4)
    raise AwsError("Le serveur ne répond pas en SSH. Votre adresse a peut-être changé : python infra/aws.py access")


def create():
    if not KEY.exists():
        KEY.parent.mkdir(exist_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", NAME, "-f", str(KEY)], check=True)
    if not aws("ec2", "describe-key-pairs", "--key-names", NAME, check=False):
        aws("ec2", "import-key-pair", "--key-name", NAME, "--public-key-material", f"fileb://{KEY}.pub")
    group = find_group() or aws("ec2", "create-security-group", "--group-name", NAME,
                                "--description", "DESC: SSH depuis les adresses autorisees")["GroupId"]
    allow(my_address())
    server = find_server()
    if not server:
        aws("ec2", "run-instances", "--image-id", IMAGE, "--instance-type", MACHINE, "--count", "1",
            "--key-name", NAME, "--security-group-ids", group,
            "--block-device-mappings", "DeviceName=/dev/sda1,Ebs={VolumeSize=30,VolumeType=gp3,Encrypted=true}",
            "--metadata-options", "HttpTokens=required",
            "--tag-specifications", f"ResourceType=instance,{TAGS}", f"ResourceType=volume,{TAGS}")
    elif server["State"]["Name"] == "stopped":
        aws("ec2", "start-instances", "--instance-ids", server["InstanceId"])
    server = wait_ready()
    if remote(server, PREPARE):
        raise AwsError("La préparation du serveur a échoué.")
    send(server)
    print("Serveur prêt. Installer Wazuh et le cluster : python infra/aws.py install")


def send(server):
    archive = subprocess.run(["tar", "-cf", "-", "--exclude=runtime", "--exclude=__pycache__", "--exclude=node_modules",
                              "--exclude=runs.csv", *FILES], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout
    if subprocess.run([*ssh_command(server), "tar -xf - -C ~/desc"], input=archive).returncode:
        raise AwsError("L'envoi des fichiers a échoué.")


def install(action):
    server = wait_ready()
    send(server)
    if remote(server, f"cd ~/desc && python3 -u infra/setup.py {action}") or remote(server, TOOLS):
        raise AwsError("L'installation a échoué. Le message est ci-dessus.")


def tunnel():
    server = wait_ready()
    forwards = [part for port in PORTS for part in ("-L", f"{port}:localhost:{port}")]
    print("Wazuh : https://localhost:5601. Garder cette fenêtre ouverte, Ctrl+C pour fermer.")
    subprocess.run([*ssh_command(server, "-N", *forwards)])


def member(name, key_file, address):
    if not re.fullmatch(r"[a-z0-9-]{1,20}", name):
        raise AwsError("Le nom doit contenir seulement des minuscules, des chiffres et des tirets.")
    key = Path(key_file).read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp256) [A-Za-z0-9+/=]+( [\w.@-]+)?", key):
        raise AwsError("Ce fichier n'est pas une clé publique SSH. Il doit finir par .pub")
    try:
        address = f"{ipaddress.IPv4Address(address)}/32"
    except ValueError:
        raise AwsError(f"Adresse IPv4 invalide : {address}") from None
    server = wait_ready()
    ports = ",".join(f'permitopen="localhost:{port}"' for port in PORTS)
    line = f"restrict,port-forwarding,{ports} {' '.join(key.split()[:2])} {name}"
    script = f"""set -e
id equipe >/dev/null 2>&1 || sudo useradd --create-home --shell /usr/sbin/nologin equipe
sudo install -d -m 700 -o equipe -g equipe /home/equipe/.ssh
sudo touch /home/equipe/.ssh/authorized_keys
sudo sed -i '/ {name}$/d' /home/equipe/.ssh/authorized_keys
echo '{line}' | sudo tee -a /home/equipe/.ssh/authorized_keys >/dev/null
sudo chown equipe:equipe /home/equipe/.ssh/authorized_keys
sudo chmod 600 /home/equipe/.ssh/authorized_keys
"""
    if remote(server, script):
        raise AwsError("L'ajout du membre a échoué.")
    allow(address)
    share(server)
    forwards = " ".join(f"-L {port}:localhost:{port}" for port in PORTS)
    print(f"Accès créé pour {name}. Envoyer en privé les fichiers de infra/runtime/equipe, avec cette commande :\n"
          f"ssh -N {forwards} equipe@{server['PublicIpAddress']}")


def share(server):
    folder = ROOT / "infra" / "runtime" / "equipe"
    folder.mkdir(parents=True, exist_ok=True)
    files = {"kubeconfig": "cat ~/desc/infra/runtime/kubeconfig", "env": "grep ^WAZUH_TEAM_PASSWORD= ~/desc/.env"}
    content = {name: subprocess.run([*ssh_command(server), command], capture_output=True, text=True, check=True).stdout
               for name, command in files.items()}
    password = content["env"].strip().split("=", 1)[1]
    (folder / "kubeconfig").write_text(content["kubeconfig"], encoding="utf-8")
    (folder / "equipe.env").write_text(
        "WAZUH_INDEXER_URL=https://localhost:9200\nWAZUH_INDEXER_USER=equipe\n"
        f"WAZUH_INDEXER_PASSWORD={password}\nWAZUH_INDEXER_VERIFY=false\n", encoding="utf-8")


def stop():
    server = find_server()
    if server:
        aws("ec2", "stop-instances", "--instance-ids", server["InstanceId"])
    print("Serveur arrêté. Le disque reste facturé, les données sont gardées. Pour reprendre : python infra/aws.py create")


def delete():
    if input("Supprimer le serveur et toutes ses données ? Taper oui : ").strip().lower() != "oui":
        print("Rien n'a été supprimé.")
        return
    server = find_server()
    if server:
        aws("ec2", "terminate-instances", "--instance-ids", server["InstanceId"])
        aws("ec2", "wait", "instance-terminated", "--instance-ids", server["InstanceId"])
    group = find_group()
    if group:
        aws("ec2", "delete-security-group", "--group-id", group)
    aws("ec2", "delete-key-pair", "--key-name", NAME)
    print("Tout est supprimé sur AWS.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    actions = {
        "create": create, "install": lambda: install("install"), "dashboard": lambda: install("dashboard"),
        "rules": lambda: install("rules"), "access": lambda: allow(my_address()),
        "member": lambda: member(options.name, options.key, options.address),
        "tunnel": tunnel, "stop": stop, "delete": delete,
    }
    parser = argparse.ArgumentParser(description="Serveur AWS partagé pour Wazuh et le cluster")
    parser.add_argument("action", choices=actions)
    parser.add_argument("--name", help="nom du membre à ajouter")
    parser.add_argument("--key", help="fichier .pub du membre")
    parser.add_argument("--address", help="adresse IPv4 publique du membre")
    options = parser.parse_args()
    if options.action == "member" and not (options.name and options.key and options.address):
        parser.error("member demande --name, --key et --address")
    try:
        actions[options.action]()
    except AwsError as error:
        print(f"ERREUR : {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
