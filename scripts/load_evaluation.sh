#!/usr/bin/env bash
# Workload generation with Locust and HPA observation.
#  Phase 1  normal load, product-service HPA pinned to 2 replicas
#  Phase 2  increased load, still pinned to 2 replicas (before scaling)
#  Phase 3  step load 10 -> 90 users with the HPA enabled (2 to 6 replicas)
#  Phase 4  increased load again, after scaling
source "$(dirname "$0")/common.sh"
OUT=${WORKSPACE}/reports/load
mkdir -p "$OUT"
LOCUST_IMAGE=locustio/locust:2.48.0

locust_run() { # name locustfile [extra args]
  local name=$1 file=$2; shift 2
  banner "Locust: $name"
  docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD/load-testing:/mnt/locust:ro" -v "$OUT:/results" $LOCUST_IMAGE \
    -f /mnt/locust/$file --headless --host "$APP_URL" \
    --csv "/results/$name" "$@" 2>&1 | tail -n 22 || true
}

pin_hpa() { kubectl -n $NAMESPACE patch hpa product-service --type merge \
  -p "{\"spec\":{\"minReplicas\":$1,\"maxReplicas\":$2}}"; }

watch_cluster() {
  while true; do
    echo "--- $(date '+%H:%M:%S')"
    kubectl -n $NAMESPACE get hpa --no-headers
    kubectl -n $NAMESPACE top pods --no-headers 2>/dev/null | grep product-service || true
    sleep 15
  done
}

docker pull -q $LOCUST_IMAGE
watch_cluster > "$OUT/hpa-timeline.txt" 2>&1 &
WATCH_PID=$!
trap 'kill $WATCH_PID 2>/dev/null || true' EXIT

pin_hpa 2 2
locust_run phase1-normal locustfile.py -u 15 -r 5 -t 120s
locust_run phase2-increased-no-scaling locustfile.py -u 90 -r 10 -t 120s

banner "Enabling autoscaling (2 to 6 replicas)"
pin_hpa 2 6
locust_run phase3-step-load-hpa locustfile_step.py
kubectl -n $NAMESPACE get hpa product-service
kubectl -n $NAMESPACE get pods -l app=product-service -o wide
locust_run phase4-increased-scaled locustfile.py -u 90 -r 10 -t 120s

kill $WATCH_PID 2>/dev/null || true
banner "HPA timeline"
cat "$OUT/hpa-timeline.txt"
banner "HPA events"
kubectl -n $NAMESPACE describe hpa product-service | sed -n '/Events:/,$p'
banner "Performance comparison"
python3 load-testing/summarize.py "$OUT"
