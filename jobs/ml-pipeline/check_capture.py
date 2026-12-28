"""T15 : contrôle une capture en cours ou terminée (journal d'exécution contre Wazuh)."""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests

from extract import WazuhIndexer, parse_time, to_audit_event

INDEX = "wazuh-archives-*"
SETTLE = timedelta(seconds=60)
MARGIN = timedelta(minutes=15)
MINUTE = timedelta(minutes=1)
BATCH = 10000
MIN_CALIBRATION = 19
PARTS = ["train", "validation_a", "validation_b", "test"]
VISIBLE_PARTS = PARTS[:3]


def floor_minute(moment):
    return moment.replace(second=0, microsecond=0)


def show_time(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def load_plan(path):
    """Lit plan.json et calcule les bornes [début, fin[ de chaque part."""
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    start, end = parse_time(plan["start"]), parse_time(plan["end"])
    test_start = floor_minute(parse_time(plan["test_start"]))
    if not start < test_start < end:
        raise ValueError("il faut start < test_start < end")
    seconds = (end - start).total_seconds()
    limits = []
    share = 0
    for part in VISIBLE_PARTS:
        share += plan["split"][part]
        limits.append(start + timedelta(seconds=round(seconds * share)))
    consistent = abs(limits[2] - test_start) < MINUTE
    limits = [floor_minute(limit) for limit in limits]
    bounds = {
        "train": (start, limits[0]),
        "validation_a": (limits[0], limits[1]),
        "validation_b": (limits[1], test_start),
        "test": (test_start, end),
    }
    return {"run": plan["run"], "start": start, "end": end,
            "bounds": bounds, "consistent": consistent}


def read_log(path):
    """Renvoie les appels, le nombre de lignes invalides et si la dernière ligne est coupée."""
    calls, invalid = [], 0
    lines = Path(path).read_bytes().decode("utf-8", errors="replace").split("\n")
    for number, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            if number == len(lines) - 1:
                return calls, invalid, True
            invalid += 1
            continue
        try:
            if not row["audit_id"] or not isinstance(row["malicious"], bool):
                raise ValueError("champ invalide")
            calls.append({
                "audit_id": row["audit_id"],
                "time": parse_time(row["timestamp"]),
                "account": f"{row['namespace']}:{row['account']}",
                "scenario": row["scenario_id"],
                "malicious": row["malicious"],
            })
        except (AttributeError, KeyError, TypeError, ValueError):
            invalid += 1
    return calls, invalid, False


def find_events(client, audit_ids, start, end):
    """Cherche les appels dans Wazuh : {audit_id: [(heure de réception, heure Wazuh), ...]}."""
    found = {}
    for first in range(0, len(audit_ids), BATCH):
        query = {"bool": {"filter": [
            {"terms": {"data.auditID": audit_ids[first:first + BATCH]}},
            {"range": {"timestamp": {
                "gte": (start - MARGIN).isoformat(),
                "lt": (end + MARGIN).isoformat(),
            }}},
        ]}}
        for document in client.search(INDEX, query):
            event = to_audit_event(document)
            if not event or event.get("stage") != "ResponseComplete":
                continue
            received = parse_time(event["requestReceivedTimestamp"])
            stored = parse_time(document["timestamp"])
            found.setdefault(event["auditID"], []).append((received, stored))
    return {audit_id: sorted(times, key=lambda t: t[1]) for audit_id, times in found.items()}


def build_windows(calls, found):
    """Regroupe les appels par compte et par minute, avec une étiquette par fenêtre."""
    windows = {}
    for call in sorted(calls, key=lambda c: c["time"]):
        times = found.get(call["audit_id"])
        minute = floor_minute(times[0][0] if times else call["time"])
        window = windows.setdefault((call["account"], minute),
                                    {"attack": False, "scenario": call["scenario"]})
        if call["malicious"] and not window["attack"]:
            window["attack"] = True
            window["scenario"] = call["scenario"]
    return windows


def part_of(minute, bounds):
    for part, (first, last) in bounds.items():
        if first <= minute < last:
            return part
    return None


def count_parts(windows, bounds):
    """Compte les fenêtres par part. Pour le test, seul le total est calculé."""
    result = {part: {"windows": 0, "benign": 0, "attack": 0, "scenarios": Counter()}
              for part in VISIBLE_PARTS}
    result["test"] = {"windows": 0}
    outside = 0
    for (_, minute), window in windows.items():
        part = part_of(minute, bounds)
        if part is None:
            outside += 1
            continue
        result[part]["windows"] += 1
        if part != "test":
            result[part]["attack" if window["attack"] else "benign"] += 1
            result[part]["scenarios"][window["scenario"]] += 1
    for part in VISIBLE_PARTS:
        result[part]["scenarios"] = dict(sorted(result[part]["scenarios"].items()))
    return result, outside


def find_holes(windows, start, until):
    """Minutes entières, déjà terminées, où aucun compte n'a envoyé d'appel."""
    active = {minute for _, minute in windows}
    holes = []
    minute = start
    while minute + MINUTE <= until:
        if minute not in active:
            holes.append(minute)
        minute += MINUTE
    return holes


def calibration(parts, bounds, start, until):
    """validation_b aura-t-elle 19 fenêtres de chaque classe ? Estimation si elle n'est pas finie."""
    first, last = bounds["validation_b"]
    now = {name: parts["validation_b"][name] for name in ("benign", "attack")}
    result = {"observed": now, "finished": until >= last, "estimate": None}
    seen = (min(until, last) - start) / MINUTE
    if not result["finished"] and seen >= 1:
        remaining = (last - max(first, until)) / MINUTE
        result["estimate"] = {
            name: round(now[name] + remaining * sum(parts[p][name] for p in VISIBLE_PARTS) / seen, 1)
            for name in now}
    values = now if result["finished"] else result["estimate"]
    result["enough"] = None if values is None else min(values.values()) >= MIN_CALIBRATION
    return result


def check(plan, log, client, now):
    calls, invalid, truncated = log
    start, end, bounds = plan["start"], plan["end"], plan["bounds"]
    until = max(start, min(end, now - SETTLE))
    settled = [call for call in calls if call["time"] <= now - SETTLE]
    audit_ids = sorted({call["audit_id"] for call in settled})
    found = find_events(client, audit_ids, start, end) if audit_ids else {}
    missing = [audit_id for audit_id in audit_ids if audit_id not in found]
    duplicates = sum(len(times) > 1 for times in found.values())
    delays = [(times[0][1] - times[0][0]).total_seconds() for times in found.values()]
    located = [call for call in settled if call["audit_id"] in found]
    shifted = sum(floor_minute(call["time"]) != floor_minute(found[call["audit_id"]][0][0])
                  for call in located)
    windows = build_windows(settled, found)
    parts, outside = count_parts(windows, bounds)
    holes = find_holes(windows, start, until)
    need = calibration(parts, bounds, start, until)

    problems, warnings = [], []
    if not settled:
        problems.append("rien à vérifier : aucun appel de plus de 60 secondes dans le journal")
    if missing:
        problems.append(f"{len(missing)} audit_id absent(s) de Wazuh")
    if duplicates:
        problems.append(f"{duplicates} audit_id présent(s) plusieurs fois dans Wazuh")
    if invalid:
        problems.append(f"{invalid} ligne(s) invalide(s) dans le journal")
    if truncated and now >= end + SETTLE:
        problems.append("la dernière ligne du journal est coupée alors que la capture est finie")
    if holes:
        problems.append(f"{len(holes)} minute(s) sans aucun appel")
    if not plan["consistent"]:
        problems.append("test_start ne correspond pas au découpage split du plan")
    if need["finished"] and not need["enough"]:
        problems.append(f"validation_b n'a pas {MIN_CALIBRATION} fenêtres de chaque classe")
    elif need["enough"] is False:
        warnings.append(f"validation_b risque de ne pas avoir {MIN_CALIBRATION} fenêtres "
                        "de chaque classe (estimation)")
    if outside:
        warnings.append(f"{outside} fenêtre(s) hors de la période du plan, non comptée(s)")

    return {
        "run": plan["run"],
        "checked_at": show_time(now),
        "finished": now >= end + SETTLE,
        "elapsed_minutes": round((min(max(now, start), end) - start) / MINUTE, 1),
        "remaining_minutes": round((end - min(max(now, start), end)) / MINUTE, 1),
        "last_call": show_time(max(call["time"] for call in calls)) if calls else None,
        "calls_in_log": len(calls),
        "calls_too_recent": len(calls) - len(settled),
        "invalid_lines": invalid,
        "last_line_incomplete": truncated,
        "ids_checked": len(audit_ids),
        "ids_found": len(found),
        "ids_missing": len(missing),
        "missing_examples": missing[:5],
        "duplicates": duplicates,
        "delay_median_seconds": round(float(np.median(delays)), 3) if delays else None,
        "delay_p95_seconds": round(float(np.percentile(delays, 95)), 3) if delays else None,
        "holes": [show_time(minute) for minute in holes],
        "calls_compared": len(located),
        "calls_in_other_minute": shifted,
        "calls_with_log_time": len(settled) - len(located),
        "parts": parts,
        "windows_outside_plan": outside,
        "calibration": need,
        "warnings": warnings,
        "problems": problems,
        "ok": not problems,
    }


def print_report(report):
    state = "terminée" if report["finished"] else "en cours"
    print(f"Capture {report['run']} ({state}), contrôle du {report['checked_at']}")

    print("\n1. Avancement")
    print(f"   Écoulé : {report['elapsed_minutes']} min. "
          f"Restant : {report['remaining_minutes']} min.")
    print(f"   Dernier appel dans le journal : {report['last_call'] or 'aucun'}")
    if not report["finished"]:
        print("   Si le journal est une copie ancienne, la récupérer à nouveau : "
              "les minutes manquantes seraient comptées comme des trous")

    print("\n2. Complétude")
    print(f"   Appels dans le journal : {report['calls_in_log']}, "
          f"dont {report['calls_too_recent']} trop récents (moins de 60 s), ignorés")
    print(f"   audit_id trouvés dans Wazuh : {report['ids_found']} sur {report['ids_checked']}")
    if report["missing_examples"]:
        print(f"   Absents : {report['ids_missing']}, par exemple :")
        for audit_id in report["missing_examples"]:
            print(f"     {audit_id}")
    print(f"   Doublons dans Wazuh : {report['duplicates']}")
    if report["invalid_lines"]:
        print(f"   Lignes invalides dans le journal : {report['invalid_lines']}")
    if report["last_line_incomplete"]:
        print("   Dernière ligne du journal incomplète, ignorée")

    print("\n3. Délai entre la réception par l'API et Wazuh")
    if report["delay_median_seconds"] is None:
        print("   Non mesurable : aucun événement trouvé")
    else:
        print(f"   Médiane : {report['delay_median_seconds']} s. "
              f"95e centile : {report['delay_p95_seconds']} s.")

    print("\n4. Trous")
    holes = report["holes"]
    print(f"   Minutes entières sans appel : {len(holes)}")
    if holes:
        print(f"   Premières : {', '.join(holes[:5])}")

    print("\n5. Alignement des fenêtres")
    print(f"   Appels rangés dans une autre minute avec l'heure du journal : "
          f"{report['calls_in_other_minute']} sur {report['calls_compared']}")
    print(f"   Appels placés avec l'heure du journal, faute d'événement : "
          f"{report['calls_with_log_time']}")

    print("\n6. Fenêtres par part")
    for part in VISIBLE_PARTS:
        counts = report["parts"][part]
        print(f"   {part} : {counts['windows']} "
              f"({counts['benign']} bénignes, {counts['attack']} attaques)")
        if counts["scenarios"]:
            print("     " + ", ".join(f"{name} : {n}" for name, n in counts["scenarios"].items()))
    print(f"   test : {report['parts']['test']['windows']} "
          "(étiquettes et scénarios masqués jusqu'au gel)")

    print(f"\n7. Calibration : validation_b doit avoir {MIN_CALIBRATION} fenêtres "
          f"bénignes et {MIN_CALIBRATION} attaques")
    need = report["calibration"]
    print(f"   Observé : {need['observed']['benign']} bénignes, "
          f"{need['observed']['attack']} attaques")
    if need["finished"]:
        print("   Suffisant" if need["enough"] else "   Insuffisant")
    elif need["estimate"]:
        print(f"   ESTIMATION à la fin de validation_b, au rythme observé hors test : "
              f"{need['estimate']['benign']} bénignes, {need['estimate']['attack']} attaques")
    else:
        print("   Pas encore d'estimation : moins d'une minute observée")

    if report["warnings"]:
        print("\nÀ surveiller :")
        for warning in report["warnings"]:
            print(f"  * {warning}")
    if report["ok"]:
        print("\nCAPTURE CORRECTE" + ("" if report["finished"] else " à ce stade"))
    else:
        print("\nPROBLÈMES :")
        for problem in report["problems"]:
            print(f"  * {problem}")


def main(argv=None, client=None, now=None):
    parser = argparse.ArgumentParser(description="Contrôle d'une capture")
    parser.add_argument("folder", help="dossier de la capture, ex. data/raw/capture")
    parser.add_argument("--json", help="écrire aussi le rapport dans ce fichier JSON")
    args = parser.parse_args(argv)

    folder = Path(args.folder)
    try:
        plan = load_plan(folder / "plan.json")
        log = read_log(folder / "execution_log.jsonl")
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"PROBLÈMES :\n  * plan ou journal illisible : {error!r}", file=sys.stderr)
        return 1
    try:
        report = check(plan, log, client or WazuhIndexer(), now or datetime.now(timezone.utc))
    except (requests.RequestException, RuntimeError) as error:
        print(f"Erreur Wazuh, capture non vérifiée : {error}", file=sys.stderr)
        return 2
    print_report(report)
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
