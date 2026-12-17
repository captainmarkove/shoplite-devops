#!/usr/bin/env bash
# Runs the freshly built images in Docker and executes the Selenium tests against them.
# Usage: functional_tests.sh <image tag>
set -euo pipefail
TAG=$1
REG=${DOCKERHUB_USER}
NET=shoplite-ft-net
REPORTS=${WORKSPACE}/reports/functional
DB_ENV=(-e DB_HOST=ft-postgres -e DB_NAME=shopdb -e DB_USER=shop -e DB_PASSWORD=ftpass)

mkdir -p "$REPORTS/screenshots"
docker network create "$NET" >/dev/null 2>&1 || true

docker run -d --name ft-postgres --network "$NET" \
  -e POSTGRES_DB=shopdb -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=ftpass postgres:16-alpine
for i in $(seq 1 30); do docker exec ft-postgres pg_isready -U shop -d shopdb && break; sleep 2; done

docker run -d --name ft-product-service --network "$NET" --network-alias product-service \
  "${DB_ENV[@]}" "$REG/shoplite-product-service:$TAG"
docker run -d --name ft-order-service --network "$NET" --network-alias order-service \
  "${DB_ENV[@]}" -e PRODUCT_SERVICE_URL=http://product-service:5001 "$REG/shoplite-order-service:$TAG"
docker run -d --name ft-frontend --network "$NET" --network-alias frontend \
  -e PRODUCT_SERVICE_URL=http://product-service:5001 -e ORDER_SERVICE_URL=http://order-service:5002 \
  "$REG/shoplite-frontend:$TAG"

echo "Waiting for the application to answer..."
for i in $(seq 1 40); do
  if docker run --rm --network "$NET" curlimages/curl:8.11.1 -sf http://frontend:5000/status >/dev/null; then
    echo "Application is up"; break
  fi
  sleep 3
done

docker build -t shoplite-selenium-tests functional-tests/
docker run --rm --network "$NET" -u "$(id -u):$(id -g)" -e HOME=/tmp \
  -e BASE_URL=http://frontend:5000 -v "$REPORTS:/reports" shoplite-selenium-tests
