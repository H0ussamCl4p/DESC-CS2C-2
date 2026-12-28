import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter

import schedule


class FromAddress(HTTPAdapter):
    def __init__(self, address):
        self.address = address
        super().__init__(pool_maxsize=20)

    def init_poolmanager(self, *arguments, **options):
        super().init_poolmanager(*arguments, source_address=(self.address, 0), **options)


def full_addresses():
    line = subprocess.run(["ip", "-4", "-o", "addr", "show", "eth0"], capture_output=True, text=True, check=True).stdout
    prefix = ".".join(line.split("inet ")[1].split(".")[:2])
    return {short: f"{prefix}.{short}" for short in schedule.ADDRESSES}


def main():
    folder = Path(sys.argv[1])
    plan = json.loads((folder / "plan.json").read_text())
    access = json.loads((folder / "access.json").read_text())
    (folder / "ca.crt").write_text(access["ca"])
    start, end, test = (datetime.fromisoformat(plan[name]).timestamp() for name in ("start", "end", "test_start"))
    calls = schedule.build(plan["run"], round((end - start) / 60), round((test - start) / 60))

    sessions = {}
    for short, address in full_addresses().items():
        subprocess.run(["ip", "addr", "add", f"{address}/32", "dev", "eth0"], capture_output=True)
        sessions[short] = requests.Session()
        sessions[short].verify = str(folder / "ca.crt")
        sessions[short].mount("https://", FromAddress(address))

    lock = threading.Lock()
    late = 0

    def send(call, log, errors):
        nonlocal late
        namespace, account = call.account.split(":")
        headers = {"Authorization": f"Bearer {access['tokens'][call.account]}", "User-Agent": call.agent}
        if call.method == "PATCH":
            headers["Content-Type"] = "application/merge-patch+json"
        sent = datetime.now(timezone.utc)
        row = {"timestamp": sent.isoformat(timespec="milliseconds").replace("+00:00", "Z"), "namespace": namespace,
               "account": account, "scenario_id": call.scenario, "malicious": call.malicious}
        try:
            data = json.dumps(call.body) if call.body else None
            if data and call.method == "POST":
                headers["Content-Type"] = "application/json"
            answer = sessions[call.address].request(call.method, access["server"] + call.path, data=data, headers=headers, timeout=15)
            row = {"audit_id": answer.headers["Audit-Id"], **row}
            target = log
        except (requests.RequestException, KeyError) as error:
            row["error"] = type(error).__name__
            target = errors
        with lock:
            late += sent.timestamp() - start - call.at > 1
            target.write(json.dumps(row, separators=(",", ":")) + "\n")
            target.flush()

    print(f"{len(calls)} appels prévus, début {plan['start']}, fin {plan['end']}")
    with open(folder / "execution_log.jsonl", "a") as log, open(folder / "errors.jsonl", "a") as errors:
        with ThreadPoolExecutor(30) as pool:
            for call in calls:
                wait = start + call.at - time.time()
                if wait < -5:
                    continue
                time.sleep(max(0, wait))
                pool.submit(send, call, log, errors)
    print(f"Terminé. Appels partis avec plus d'une seconde de retard : {late}")


if __name__ == "__main__":
    main()
