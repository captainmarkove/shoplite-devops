#!/usr/bin/env bash
# Removes the temporary functional-test containers and network.
docker rm -f ft-frontend ft-order-service ft-product-service ft-postgres >/dev/null 2>&1 || true
docker network rm shoplite-ft-net >/dev/null 2>&1 || true
echo "Functional test environment removed"
