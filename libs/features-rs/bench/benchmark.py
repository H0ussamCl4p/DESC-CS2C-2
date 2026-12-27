import csv
import filecmp
import os
import random
import statistics
import subprocess
import sys
import time

FOLDER = os.path.dirname(os.path.abspath(__file__))
FEATURES_PY = os.path.join(FOLDER, "..", "..", "common", "features.py")
SIZES = [10_000, 25_000, 50_000]
RUNS = 30
STUDENT_95_29_DF = 2.045


def run(command):
    start = time.perf_counter()
    process = subprocess.Popen(command, stderr=subprocess.DEVNULL)
    _, status, usage = os.wait4(process.pid, 0)
    seconds = time.perf_counter() - start
    process.returncode = os.waitstatus_to_exitcode(status)
    if process.returncode != 0:
        sys.exit(f"échec : {command}")
    return seconds, usage.ru_maxrss / 1024


def main():
    order = random.Random(2026)
    rows = []
    print(f"mémoire minimale mesurable : {run(['true'])[1]:.1f} Mio")
    print("| Événements | Fichier | Version | Temps moyen (s) | IC 95 % (s) | Mémoire max (Mio) |")
    print("|---|---|---|---|---|---|")
    for size in SIZES:
        events, rbac = "/tmp/events.jsonl", "/tmp/rbac.json"
        subprocess.run(
            [sys.executable, os.path.join(FOLDER, "generate.py"), str(size), events, rbac],
            check=True,
        )
        commands = {
            "C++": ["features-cpp", events, rbac, "/tmp/cpp.csv"],
            "Rust": ["features-rs", events, rbac, "/tmp/rust.csv"],
            "Python": [sys.executable, FEATURES_PY, events, rbac, "/tmp/python.csv"],
        }
        for command in commands.values():
            run(command)
        for output in ("/tmp/cpp.csv", "/tmp/rust.csv"):
            if not filecmp.cmp(output, "/tmp/python.csv", shallow=False):
                sys.exit("les versions donnent des résultats différents")

        measures = {name: [] for name in commands}
        for number in range(1, RUNS + 1):
            for name in order.sample(list(commands), len(commands)):
                seconds, memory = run(commands[name])
                measures[name].append((seconds, memory))
                rows.append([size, name, number, f"{seconds:.6f}", f"{memory:.1f}"])

        for name, values in measures.items():
            times = [seconds for seconds, _ in values]
            mean = statistics.mean(times)
            margin = STUDENT_95_29_DF * statistics.stdev(times) / RUNS**0.5
            peak = max(memory for _, memory in values)
            weight = os.path.getsize(events) / 1024**2
            print(
                f"| {size} | {weight:.0f} Mio | {name} | {mean:.3f} "
                f"| {mean - margin:.3f} à {mean + margin:.3f} | {peak:.0f} |",
                flush=True,
            )

    with open(os.path.join(FOLDER, "runs.csv"), "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["events", "version", "run", "seconds", "max_memory_mib"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
