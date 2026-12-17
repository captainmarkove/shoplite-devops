#!/usr/bin/env bash
# Simulates failures and shows Kubernetes self-healing while checking availability.
source "$(dirname "$0")/common.sh"
OUT=${WORKSPACE}/reports/k8s
mkdir -p "$OUT"

probe() { # duration file : request the home page every 0.2 s and record the status codes
  local end=$((SECONDS + $1))
  while [ $SECONDS -lt $end ]; do
    curl -s -o /dev/null -m 3 -w '%{http_code}\n' "$APP_URL/" >> "$2" || echo 000 >> "$2"
    sleep 0.2
  done
}
report() { echo "Requests: $(wc -l < "$1"), HTTP 200: $(grep -c '^200$' "$1"), other: $(grep -vc '^200$' "$1" || true)"; }

banner "Before failure"
kubectl -n $NAMESPACE get pods -o wide

banner "Test 1: delete a product-service pod"
VICTIM=$(kubectl -n $NAMESPACE get pods -l app=product-service -o jsonpath='{.items[0].metadata.name}')
probe 45 "$OUT/availability-pod-delete.txt" &
PROBE=$!
sleep 3
kubectl -n $NAMESPACE delete pod "$VICTIM" --wait=false
for i in 1 2 3 4 5 6; do sleep 5; echo "--- +$((i*5))s"; kubectl -n $NAMESPACE get pods -l app=product-service; done
wait $PROBE
report "$OUT/availability-pod-delete.txt"

banner "Test 2: crash the order-service container (kill PID 1)"
POD=$(kubectl -n $NAMESPACE get pods -l app=order-service -o jsonpath='{.items[0].metadata.name}')
kubectl -n $NAMESPACE exec "$POD" -- python -c "import os, signal; os.kill(1, signal.SIGTERM)" || true
sleep 20
kubectl -n $NAMESPACE get pods -l app=order-service
echo "Restart count of $POD: $(kubectl -n $NAMESPACE get pod "$POD" -o jsonpath='{.status.containerStatuses[0].restartCount}')"

banner "Test 3: delete the database pod (data must survive on the PersistentVolume)"
BEFORE=$(curl -s "$APP_URL/orders" | grep -c 'class="order-row"' || true)
kubectl -n $NAMESPACE delete pod -l app=postgres
kubectl -n $NAMESPACE rollout status deployment/postgres --timeout=180s
kubectl -n $NAMESPACE wait --for=condition=ready pod -l app=product-service --timeout=120s
sleep 10
AFTER=$(curl -s "$APP_URL/orders" | grep -c 'class="order-row"' || true)
echo "Orders listed before: $BEFORE, after database pod replacement: $AFTER"

banner "After recovery"
kubectl -n $NAMESPACE get pods -o wide
echo "Application: HTTP $(curl -s -o /dev/null -w '%{http_code}' $APP_URL/)"
