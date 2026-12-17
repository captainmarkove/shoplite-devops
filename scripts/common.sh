#!/usr/bin/env bash
# Shared settings for the pipeline helper scripts.
set -euo pipefail
NAMESPACE=shoplite
APP_URL=${APP_URL:-http://localhost:30080}
banner() { echo; echo "==================== $* ===================="; }
