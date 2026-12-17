#!/usr/bin/env bash
# One-time setup of the Kubernetes tooling on the Jenkins server (runs as the jenkins user).
# Installs kubectl, minikube and helm into ~/bin and starts a Minikube cluster with the
# Docker driver. NodePorts 30080 (app), 30030 (Grafana) and 30090 (Prometheus) are
# published on the EC2 host.
set -euo pipefail
BIN=$HOME/bin
mkdir -p "$BIN"
export PATH=$BIN:$PATH

if ! command -v kubectl >/dev/null; then
  KVER=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
  curl -fsSLo "$BIN/kubectl" "https://dl.k8s.io/release/${KVER}/bin/linux/amd64/kubectl"
  chmod +x "$BIN/kubectl"
fi
if ! command -v minikube >/dev/null; then
  curl -fsSLo "$BIN/minikube" https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
  chmod +x "$BIN/minikube"
fi
if ! command -v helm >/dev/null; then
  HVER=$(curl -fsSL https://get.helm.sh/helm-latest-version)
  curl -fsSL "https://get.helm.sh/helm-${HVER}-linux-amd64.tar.gz" | tar -xz -C /tmp
  mv /tmp/linux-amd64/helm "$BIN/helm"
fi

minikube start --driver=docker --cpus=3 --memory=10240 --disk-size=30g \
  --ports=30080:30080 --ports=30030:30030 --ports=30090:30090
minikube addons enable metrics-server

kubectl version
minikube version
helm version
kubectl get nodes -o wide
