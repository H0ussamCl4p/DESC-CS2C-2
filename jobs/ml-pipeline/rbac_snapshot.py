"""Instantané des droits RBAC sur les Secrets -> data/raw/rbac.json."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data" / "raw" / "rbac.json"
SYSTEM = {"kube-system", "kube-public", "kube-node-lease", "local-path-storage"}
VERBS = ["create", "delete", "deletecollection", "get", "list", "patch", "update", "watch"]


def kubectl(kinds):
    result = subprocess.run(["kubectl", "get", kinds, "-A", "-o", "json"],
                            check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)["items"]


def secret_verbs(rules):
    verbs = set()
    for rule in rules or []:
        if not {"", "*"} & set(rule.get("apiGroups", [])):
            continue
        if not {"secrets", "*"} & set(rule.get("resources", [])):
            continue
        for verb in rule.get("verbs", []):
            verbs.update(VERBS if verb == "*" else [verb])
    return verbs


def matches(subject, namespace, name, binding_namespace):
    if subject["kind"] == "ServiceAccount":
        return (subject["name"] == name
                and subject.get("namespace", binding_namespace) == namespace)
    if subject["kind"] == "Group":
        return subject["name"] in ("system:serviceaccounts",
                                   f"system:serviceaccounts:{namespace}",
                                   "system:authenticated")
    return False


def compute_rights(accounts, roles, bindings):
    by_key = {(r["kind"], r["metadata"].get("namespace"), r["metadata"]["name"]): r.get("rules")
              for r in roles}
    result = {}
    for account in accounts:
        namespace, name = account["metadata"]["namespace"], account["metadata"]["name"]
        if namespace in SYSTEM:
            continue
        rights = set()
        for binding in bindings:
            binding_namespace = binding["metadata"].get("namespace")
            if not any(matches(s, namespace, name, binding_namespace)
                       for s in binding.get("subjects") or []):
                continue
            ref = binding["roleRef"]
            role_namespace = binding_namespace if ref["kind"] == "Role" else None
            scope = "*" if binding["kind"] == "ClusterRoleBinding" else binding_namespace
            for verb in secret_verbs(by_key.get((ref["kind"], role_namespace, ref["name"]))):
                rights.add((verb, scope))
        result[f"{namespace}:{name}"] = [{"verb": v, "namespace": n} for v, n in sorted(rights)]
    return result


def main():
    result = compute_rights(
        kubectl("serviceaccounts"),
        kubectl("roles,clusterroles"),
        kubectl("rolebindings,clusterrolebindings"),
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"{len(result)} comptes écrits dans {OUTPUT}")


if __name__ == "__main__":
    main()
