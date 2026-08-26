#!/usr/bin/env bash
# Deploy to the local floci EKS cluster. Needs docker, terraform, aws CLI, kubectl.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
: "${DB_PASSWORD:?}" "${WEBHOOK_SECRET:?}"

export AWS_ENDPOINT_URL=http://localhost:4566 AWS_DEFAULT_REGION=us-east-1
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test
export KUBECONFIG="$PWD/infra/kubeconfig"

docker compose -f infra/floci/compose.yml up -d --wait
terraform -chdir=infra/terraform init -input=false
terraform -chdir=infra/terraform apply -auto-approve
aws eks update-kubeconfig --name tontine

# Load local images straight into the k3s node, without a registry
docker build -t tontine-api:local .
docker build -t tontine-web:local apps/web
for image in api web; do
  docker save "tontine-$image:local" |
    docker exec -i floci-aws-eks-tontine ctr -n k8s.io images import -
done

kubectl create namespace tontine --dry-run=client -o yaml | kubectl apply -f -
# The secret is built from .env so that no credential is committed
kubectl -n tontine create secret generic tontine \
  --from-literal=DB_PASSWORD="$DB_PASSWORD" \
  --from-literal=WEBHOOK_SECRET="$WEBHOOK_SECRET" \
  --from-literal=GEMINI_API_KEY="${GEMINI_API_KEY:-}" \
  --from-literal=DATABASE_URL="postgresql://postgres:$DB_PASSWORD@db/postgres" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f infra/k8s/app.yaml
kubectl -n tontine rollout status deployment/web --timeout=180s
echo "Run: KUBECONFIG=$KUBECONFIG kubectl -n tontine port-forward svc/web 3000:3000"
