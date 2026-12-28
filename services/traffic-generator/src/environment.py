SPACES = ("shop", "billing", "data", "ops")
SECRETS = ("db-password", "db-user", "api-key", "smtp-password", "tls-key", "session-key", "webhook-token", "storage-key", "cache-password", "signing-key")

APPS = {
    "shop:cart-sa": ("cart/2.4", ("db-password", "session-key")),
    "shop:orders-sa": ("orders/1.9", ("db-password", "webhook-token", "api-key")),
    "shop:web-sa": ("web/5.1", ("session-key", "tls-key")),
    "billing:invoice-sa": ("invoice/3.0", ("db-password", "smtp-password")),
    "billing:payment-sa": ("payment/4.2", ("api-key", "signing-key", "db-password")),
    "data:report-sa": ("report/1.3", ("db-password", "storage-key")),
    "data:etl-sa": ("etl/2.0", ("db-password", "storage-key", "cache-password")),
}
TOOLS = {
    "ops:deploy-sa": "kubectl/v1.37.0 (linux/amd64)",
    "ops:backup-sa": "python-requests/2.34.2",
    "ops:rotate-sa": "kubectl/v1.37.0 (linux/amd64)",
}
ACCOUNTS = (*APPS, *TOOLS)

RIGHTS = {
    "shop:cart-sa": {"shop": ("get",)},
    "shop:orders-sa": {"shop": ("get", "list")},
    "shop:web-sa": {"shop": ("get",)},
    "billing:invoice-sa": {"billing": ("get",)},
    "billing:payment-sa": {"billing": ("get", "list")},
    "data:report-sa": {"data": ("get",), "shop": ("get",)},
    "data:etl-sa": {"data": ("get", "list")},
    "ops:deploy-sa": {space: ("get", "list", "patch") for space in SPACES},
    "ops:backup-sa": {space: ("get", "list") for space in SPACES},
    "ops:rotate-sa": {space: ("get", "patch") for space in SPACES},
}


def objects():
    for space in SPACES:
        yield "/api/v1/namespaces", {"metadata": {"name": space}}
    for space in SPACES:
        for name in SECRETS:
            yield f"/api/v1/namespaces/{space}/secrets", {"metadata": {"name": name}, "stringData": {"valeur": "faux"}}
        yield f"/api/v1/namespaces/{space}/configmaps", {"metadata": {"name": "settings"}, "data": {"mode": "demo"}}
    for account, rights in RIGHTS.items():
        home, name = account.split(":")
        yield f"/api/v1/namespaces/{home}/serviceaccounts", {"metadata": {"name": name}}
        for space in {home, *rights}:
            rules = [{"apiGroups": [""], "resources": ["configmaps", "pods"], "verbs": ["get", "list"]}]
            if space in rights:
                rules.append({"apiGroups": [""], "resources": ["secrets"], "verbs": list(rights[space])})
            path = f"/apis/rbac.authorization.k8s.io/v1/namespaces/{space}"
            title = f"{home}-{name}"
            yield f"{path}/roles", {"metadata": {"name": title}, "rules": rules}
            yield f"{path}/rolebindings", {
                "metadata": {"name": title},
                "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": title},
                "subjects": [{"kind": "ServiceAccount", "name": name, "namespace": home}],
            }
