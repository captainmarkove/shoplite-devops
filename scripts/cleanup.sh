#!/usr/bin/env bash
# Removes everything the pipeline created: Kubernetes resources, monitoring stack,
# containers and the locally built Docker images.
set -uo pipefail
NAMESPACE=shoplite

echo "== Kubernetes application resources"
kubectl -n $NAMESPACE delete hpa --all --ignore-not-found
kubectl -n $NAMESPACE delete deployments --all --ignore-not-found
kubectl -n $NAMESPACE delete services --all --ignore-not-found
kubectl -n $NAMESPACE delete servicemonitor --all --ignore-not-found 2>/dev/null
kubectl -n $NAMESPACE delete pvc --all --ignore-not-found
kubectl -n $NAMESPACE delete secret postgres-credentials --ignore-not-found
kubectl delete pv shoplite-postgres-pv --ignore-not-found
kubectl delete namespace $NAMESPACE --ignore-not-found --wait=true
minikube ssh -- sudo rm -rf /data/shoplite-postgres || true

echo "== Prometheus and Grafana"
helm uninstall monitoring -n monitoring --wait 2>/dev/null || true
kubectl delete namespace monitoring --ignore-not-found --wait=true
kubectl get crd -o name | grep monitoring.coreos.com | xargs -r kubectl delete

echo "== Docker containers"
docker ps -a --filter "name=ft-" -q | xargs -r docker rm -f
docker network rm shoplite-ft-net 2>/dev/null || true

echo "== Docker images"
docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "shoplite" | xargs -r docker rmi -f
docker image prune -f

echo "== Remaining state"
kubectl get ns
kubectl get pv
docker ps -a
docker images | grep shoplite || echo "No ShopLite images left"
