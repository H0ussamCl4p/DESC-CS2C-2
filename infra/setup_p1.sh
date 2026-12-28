#!/bin/bash

echo "=================================="
echo " P1 - WAZUH / KUBERNETES CHECK"
echo "=================================="

check_command() {
    if command -v "$1" >/dev/null 2>&1; then
        echo "[OK] $1 : $($1 --version 2>&1 | head -n 1)"
    else
        echo "[ABSENT] $1"
    fi
}

check_command docker
check_command kubectl
check_command kind

echo
echo "===== Docker Compose ====="
if docker compose version >/dev/null 2>&1; then
    docker compose version
else
    echo "[ABSENT] Docker Compose"
fi

echo
echo "===== Kubernetes Nodes ====="
if command -v kubectl >/dev/null 2>&1; then
    kubectl get nodes 2>/dev/null || echo "Cluster inaccessible"
fi

echo
echo "===== Kind Clusters ====="
if command -v kind >/dev/null 2>&1; then
    kind get clusters 2>/dev/null
fi

echo
echo "Verification terminee."
