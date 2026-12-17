#!/usr/bin/env bash
# Rolling update of the frontend to the next version while measuring availability.
# Usage: rolling_update.sh <new image tag>
source "$(dirname "$0")/common.sh"
NEW_TAG=$1
OUT=${WORKSPACE}/reports/k8s
mkdir -p "$OUT"
LOG=$OUT/availability-rolling-update.txt
: > "$LOG"

banner "Current version"
kubectl -n $NAMESPACE get deployment frontend -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
curl -s $APP_URL/ | grep -o 'ShopLite version [0-9.]*'

( end=$((SECONDS + 120)); while [ $SECONDS -lt $end ]; do
    curl -s -m 3 $APP_URL/ -o /tmp/ru-page -w '%{http_code}' >> "$LOG" || echo -n 000 >> "$LOG"
    echo " $(grep -o 'version [0-9.]*' /tmp/ru-page 2>/dev/null | head -1)" >> "$LOG"
    sleep 0.2
  done ) &
PROBE=$!

banner "Rolling update to $NEW_TAG"
kubectl -n $NAMESPACE set image deployment/frontend frontend=${DOCKERHUB_USER}/shoplite-frontend:$NEW_TAG
kubectl -n $NAMESPACE annotate deployment/frontend kubernetes.io/change-cause="Release $NEW_TAG" --overwrite
kubectl -n $NAMESPACE rollout status deployment/frontend --timeout=240s
kubectl -n $NAMESPACE get pods -l app=frontend -o wide
kubectl -n $NAMESPACE rollout history deployment/frontend
wait $PROBE

banner "Availability during the update"
echo "Requests: $(wc -l < "$LOG"), HTTP 200: $(grep -c '^200' "$LOG"), failed: $(grep -vc '^200' "$LOG" || true)"
echo "Versions served during the update:"; awk '{print $2, $3}' "$LOG" | sort | uniq -c
curl -s $APP_URL/ | grep -o 'ShopLite version [0-9.]*'
