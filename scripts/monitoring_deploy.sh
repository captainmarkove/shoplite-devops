#!/usr/bin/env bash
# Installs Prometheus and Grafana (kube-prometheus-stack) and the ShopLite monitoring objects.
source "$(dirname "$0")/common.sh"

banner "Installing kube-prometheus-stack"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
helm repo update prometheus-community >/dev/null
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  -f monitoring/kube-prometheus-stack-values.yaml --wait --timeout 10m

kubectl apply -f monitoring/shoplite-servicemonitor.yaml
kubectl apply -f monitoring/grafana-dashboard-configmap.yaml

banner "Monitoring components"
kubectl -n monitoring get pods,svc
echo "Grafana:    http://<server-ip>:30030  (dashboard: ShopLite - Application and Kubernetes)"
echo "Prometheus: http://<server-ip>:30090"

banner "Waiting for Prometheus to discover the application targets"
for i in $(seq 1 30); do
  up=$(curl -s 'http://localhost:30090/api/v1/query' --data-urlencode 'query=count(up{namespace="shoplite"}==1)' \
       | python3 -c 'import json,sys;r=json.load(sys.stdin)["data"]["result"];print(r[0]["value"][1] if r else 0)')
  echo "healthy shoplite targets: $up"
  [ "$up" -ge 3 ] && break
  sleep 10
done
