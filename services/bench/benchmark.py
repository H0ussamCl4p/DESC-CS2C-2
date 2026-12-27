import csv
import json
import os
import random
import signal
import statistics
import subprocess
import sys
import time

QUICK = "--quick" in sys.argv
RUNS = {"runtime": 150, "peak": 30, "run": 30, "app": 10, "crash": 6, "engine": 3}
if QUICK:
    RUNS = dict.fromkeys(RUNS, 2)
DOCKER = "/var/run/docker.sock"
KIRI = "/run/kiri/docker.sock"
ENGINES = {
    "runc": (DOCKER, ["--runtime", "runc"]),
    "crun": (DOCKER, ["--runtime", "crun"]),
    "kiri": (KIRI, []),
    "runc-live": (DOCKER, ["--runtime", "runc"]),
    "crun-live": (DOCKER, ["--runtime", "crun"]),
}
EVERYONE = ["runc", "crun", "kiri"]
DAEMONS = {
    DOCKER: (["dockerd"], {}, ["dockerd", "containerd", "containerd-shim", "docker-proxy"]),
    KIRI: (["kiri", "daemon"], {"KIRI_SOCKET": KIRI, "HOME": "/var/lib/kiri-daemon"}, ["kiri", "kiri-init"]),
}
HARDENING = [
    "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
    "--memory", "512m", "--pids-limit", "100", "--no-healthcheck",
]
BUNDLE = "/tmp/bundle"
rows = []
running = {}


def record(measure, solution, number, value, unit):
    rows.append([measure, solution, number, value, unit])


def output(*command):
    result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise RuntimeError(f"{' '.join(command)} : {result.stderr.strip()}")
    return result.stdout.strip()


def docker(solution, *arguments):
    return output("docker", "-H", f"unix://{ENGINES[solution][0]}", *arguments)


def milliseconds(start):
    return (time.perf_counter() - start) * 1000


def start_engine(socket):
    command, variables, _ = DAEMONS[socket]
    with open(f"/tmp/{command[0]}.log", "a", encoding="utf-8") as log:
        running[socket] = subprocess.Popen(command, env={**os.environ, **variables}, stdout=log, stderr=log, start_new_session=True)
    for _ in range(1500):
        if subprocess.run(["docker", "-H", f"unix://{socket}", "version"], capture_output=True).returncode == 0:
            return
        time.sleep(0.02)
    raise RuntimeError(f"{command[0]} ne démarre pas")


def processes(names):
    found = []
    for entry in filter(str.isdigit, os.listdir("/proc")):
        try:
            name = os.path.basename(os.readlink(f"/proc/{entry}/exe"))
        except OSError:
            continue
        if any(name == wanted or name.startswith("containerd-shim") and wanted == "containerd-shim" for wanted in names):
            found.append(int(entry))
    return found


def engine_memory(socket):
    total = 0
    for process in processes(DAEMONS[socket][2]):
        try:
            with open(f"/proc/{process}/smaps_rollup", encoding="utf-8") as file:
                total += next(int(line.split()[1]) for line in file if line.startswith("Pss:"))
        except OSError:
            continue
    return total / 1024


def healthy(address):
    command = ["busybox", "wget", "-q", "-T", "1", "-O", "/dev/null", f"http://{address}:8501/_stcore/health"]
    return subprocess.run(command, capture_output=True).returncode == 0


def wait_healthy(solution, container, address=None, limit=30):
    start = time.perf_counter()
    while time.perf_counter() - start < limit:
        try:
            current = address or docker(solution, "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", container)
        except RuntimeError:
            current = ""
        if current and healthy(current):
            return current
        time.sleep(0.02)
    return None


def start_app(solution, *options):
    container = docker(solution, "run", "-d", *ENGINES[solution][1], *HARDENING, *options, "desc/comparison-app")
    address = wait_healthy(solution, container)
    if not address:
        raise RuntimeError(f"{solution} : l'application ne répond pas")
    return container, address


def configure(command, limit=None):
    with open(f"{BUNDLE}/config.json", encoding="utf-8") as file:
        config = json.load(file)
    config["process"].update(terminal=False, args=command)
    config["linux"]["resources"].pop("memory", None)
    if limit:
        config["linux"]["resources"]["memory"] = {"limit": limit * 1024, "swap": limit * 1024}
    with open(f"{BUNDLE}/config.json", "w", encoding="utf-8") as file:
        json.dump(config, file)


def nest_cgroups():
    root = "/sys/fs/cgroup"
    os.makedirs(f"{root}/init", exist_ok=True)
    with open(f"{root}/cgroup.procs", encoding="utf-8") as file:
        members = file.read().split()
    for process in members:
        try:
            with open(f"{root}/init/cgroup.procs", "w", encoding="utf-8") as file:
                file.write(process)
        except OSError:
            continue
    with open(f"{root}/cgroup.controllers", encoding="utf-8") as file:
        controllers = file.read().split()
    with open(f"{root}/cgroup.subtree_control", "w", encoding="utf-8") as file:
        file.write(" ".join(f"+{name}" for name in controllers))


def prepare():
    nest_cgroups()
    os.makedirs(f"{BUNDLE}/rootfs", exist_ok=True)
    for socket in DAEMONS:
        start_engine(socket)
    for solution in ("runc", "kiri"):
        docker(solution, "load", "-i", "/out/images.tar")
    container = docker("runc", "create", "desc/detector")
    subprocess.run(f"docker export {container} | tar -x -C {BUNDLE}/rootfs", shell=True, check=True)
    docker("runc", "rm", container)
    output("runc", "spec", "--bundle", BUNDLE)
    configure(["/bin/true"])


def shuffled(solutions, measure, function):
    for solution in solutions:
        function(solution, "warmup")
    for number in range(RUNS[measure]):
        for solution in random.sample(solutions, len(solutions)):
            for name, value, unit in function(solution, number):
                record(name, solution, number, value, unit)


def runtime_time(runtime, number):
    start = time.perf_counter()
    output(runtime, "run", "--bundle", BUNDLE, f"{runtime}-{number}")
    return [("runtime_time", milliseconds(start), "ms")]


def runtime_memory(runtime, number):
    command = f"busybox time -f %M {runtime} run --bundle {BUNDLE} peak-{runtime}-{number}"
    result = subprocess.run(["sh", "-c", command], check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return [("runtime_memory", int(result.stderr.split()[-1]) / 1024, "Mio")]


def container_run(solution, number):
    start = time.perf_counter()
    docker(solution, "run", "--rm", *ENGINES[solution][1], "--network", "none", "--entrypoint", "/bin/true", "desc/detector")
    return [("container_run", milliseconds(start), "ms")]


def app_start(solution, number):
    start = time.perf_counter()
    container, _ = start_app(solution)
    elapsed = milliseconds(start)
    time.sleep(1)
    stat = docker(solution, "exec", container, "cat", "/sys/fs/cgroup/memory.stat")
    memory = int(dict(line.split() for line in stat.splitlines())["anon"]) / 1048576
    docker(solution, "rm", "-f", container)
    return [("app_start", elapsed, "ms"), ("app_memory", memory, "Mio")]


def crash_recovery(solution, number):
    container, _ = start_app(solution, "--restart", "always")
    time.sleep(1)
    process = int(docker(solution, "inspect", "-f", "{{.State.Pid}}", container))
    start = time.perf_counter()
    os.kill(process, signal.SIGKILL)
    while os.path.exists(f"/proc/{process}"):
        time.sleep(0.005)
    address = wait_healthy(solution, container)
    elapsed = milliseconds(start)
    docker(solution, "rm", "-f", container)
    if not address:
        raise RuntimeError(f"{solution} : pas de reprise")
    return [("crash_recovery", elapsed, "ms")]


def engine_crash(solution, number):
    socket = ENGINES[solution][0]
    container, address = start_app(solution, "--restart", "always")
    running[socket].kill()
    running[socket].wait()
    time.sleep(2)
    alive = healthy(address)
    start = time.perf_counter()
    start_engine(socket)
    recovered = wait_healthy(solution, container)
    elapsed = milliseconds(start)
    docker(solution, "rm", "-f", container)
    values = [("engine_crash_alive", int(alive), "oui=1"), ("engine_crash_recovered", int(bool(recovered)), "oui=1")]
    return values + ([("engine_recovery", elapsed, "ms")] if recovered else [])


def enable_live_restore():
    running[DOCKER].terminate()
    running[DOCKER].wait()
    DAEMONS[DOCKER][0].append("--live-restore")
    start_engine(DOCKER)


def engine_footprint():
    for count in (0, 5):
        for solution in EVERYONE:
            socket, options = ENGINES[solution]
            containers = [
                docker(solution, "run", "-d", *options, "--network", "none", "--entrypoint", "sleep", "desc/detector", "300")
                for _ in range(count)
            ]
            time.sleep(2)
            for number in range(3):
                record(f"engine_memory_{count}", solution, number, engine_memory(socket), "Mio")
                time.sleep(0.3)
            for container in containers:
                docker(solution, "rm", "-f", container)


def security(solution):
    script = "grep -E '^(CapEff|NoNewPrivs|Seccomp):' /proc/self/status; cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max; touch /x 2>&1; wc -c < /proc/kcore 2>&1; cat /proc/keys 2>&1 | wc -l"
    for label, options in (("par défaut", []), ("durci", HARDENING)):
        arguments = ["run", "--rm", *ENGINES[solution][1], "--network", "none", "--user", "0", *options, "--entrypoint", "sh", "desc/detector", "-c", script]
        print(f"sécurité {solution} {label} :", " | ".join(docker(solution, *arguments).split("\n")))


def smallest_limit():
    for limit in (256, 1024, 2048, 3072, 4096, 8192):
        configure(["/bin/true"], limit)
        scores = {}
        for runtime in ("runc", "crun"):
            scores[runtime] = 0
            for number in range(10):
                name = f"limit-{runtime}-{limit}-{number}"
                run = subprocess.run([runtime, "run", "--bundle", BUNDLE, name], stdin=subprocess.DEVNULL, capture_output=True)
                scores[runtime] += run.returncode == 0
                subprocess.run([runtime, "delete", "-f", name], capture_output=True)
        print(f"limite {limit} Kio", scores)


def main():
    random.seed(2026)
    prepare()
    print(output("runc", "--version").splitlines()[0], "|", output("crun", "--version").splitlines()[0], "|", output("kiri", "--version"))
    for solution in EVERYONE:
        security(solution)
    engine_footprint()
    shuffled(["runc", "crun"], "runtime", runtime_time)
    shuffled(["runc", "crun"], "peak", runtime_memory)
    smallest_limit()
    shuffled(EVERYONE, "run", container_run)
    shuffled(EVERYONE, "app", app_start)
    shuffled(EVERYONE, "crash", crash_recovery)
    shuffled(EVERYONE, "engine", engine_crash)
    enable_live_restore()
    shuffled(["runc-live", "crun-live"], "engine", engine_crash)
    with open("/out/quick.csv" if QUICK else "/out/runs.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["measure", "solution", "run", "value", "unit"])
        writer.writerows([*row[:3], f"{row[3]:.2f}", row[4]] for row in rows)
    for measure in dict.fromkeys(row[0] for row in rows):
        for solution in ENGINES:
            values = [row[3] for row in rows if row[:2] == [measure, solution]]
            if values:
                print(f"{measure:24} {solution:9} n={len(values)} médiane {statistics.median(values):.1f}")


if __name__ == "__main__":
    main()
