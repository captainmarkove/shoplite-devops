#!/usr/bin/env bash
# Deploys ShopLite to Minikube with the image tag of this build.
# Usage: k8s_deploy.sh <image tag>
source "$(dirname "$0")/common.sh"
TAG=$1

banner "Cluster"
kubectl get nodes -o wide
minikube addons enable metrics-server >/dev/null

banner "Applying manifests (image tag $TAG)"
kubectl apply -f k8s/00-namespace.yaml
# Database credentials are generated on the server and never stored in Git
if ! kubectl -n $NAMESPACE get secret postgres-credentials >/dev/null 2>&1; then
  kubectl -n $NAMESPACE create secret generic postgres-credentials \
    --from-literal=POSTGRES_DB=shopdb --from-literal=POSTGRES_USER=shop \
    --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 16)"
fi
for f in k8s/*.yaml; do
  sed -e "s|DOCKERHUB_USER|${DOCKERHUB_USER}|g" -e "s|IMAGE_TAG|${TAG}|g" "$f" | kubectl apply -f -
done

banner "Waiting for rollouts"
kubectl -n $NAMESPACE rollout status deployment/postgres --timeout=180s
for d in product-service order-service frontend; do
  kubectl -n $NAMESPACE rollout status deployment/$d --timeout=240s
done

banner "Resources"
kubectl -n $NAMESPACE get deployments,pods,services,hpa -o wide
kubectl get pv shoplite-postgres-pv
kubectl -n $NAMESPACE get pvc

banner "Service checks"
for svc in product-service:5001 order-service:5002; do
  name=${svc%%:*}; port=${svc##*:}
  echo "$name /ready -> $(kubectl -n $NAMESPACE exec deploy/frontend -- python -c \
    "import urllib.request;print(urllib.request.urlopen('http://$name:$port/ready').read().decode())")"
done
echo "Frontend via NodePort: HTTP $(curl -s -o /dev/null -w '%{http_code}' $APP_URL/)"
curl -s $APP_URL/status | grep -o 'state">[A-Z]*' | sed 's/state">/  service state: /'
