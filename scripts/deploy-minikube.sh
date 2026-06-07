#!/usr/bin/env bash
# Deploy the csv-processor to a local Minikube cluster.
set -euo pipefail

DOCKERHUB_USER="${DOCKERHUB_USER:-yourdockerhubuser}"
IMAGE="${DOCKERHUB_USER}/csv-processor:dev"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Starting Minikube (if not running)"
minikube status >/dev/null 2>&1 || minikube start --addons=metrics-server,ingress

echo "==> Building image inside Minikube's Docker daemon"
eval "$(minikube docker-env)"
docker build -t "${IMAGE}" "${ROOT}/app"

echo "==> Deploying with Helm (dev values)"
helm upgrade --install csv-processor "${ROOT}/helm/csv-processor" \
  -f "${ROOT}/helm/csv-processor/values-dev.yaml" \
  --set app.image.repository="${DOCKERHUB_USER}/csv-processor" \
  --set app.image.tag=dev \
  --set app.image.pullPolicy=Never \
  --wait

echo "==> Done. Open the app with:"
echo "    minikube service csv-processor --url"
