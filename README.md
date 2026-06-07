# spiderSilk DevOps Case Study

An end-to-end solution covering Kubernetes cluster provisioning (kops),
in-cluster infrastructure (Nginx + web app with shared storage, HPA, Helm,
Ansible), and a CSV-processing web application that archives files to S3 with a
Glacier lifecycle.

## Repository layout

```
.
├── app/                    # Flask CSV-processing web application + Dockerfile
├── helm/csv-processor/     # Helm chart (Deployment, Service, HPA, ConfigMap, Secret, Ingress)
├── kops/                   # kops cluster + instance group manifests
├── ansible/                # Application config management + deploy playbook
├── infra/s3/               # Terraform for the S3 bucket + Glacier lifecycle
├── docker/                 # Local Nginx config for docker-compose
├── docker-compose.yml      # Local end-to-end stack (app + nginx + MinIO)
├── scripts/deploy-minikube.sh
├── .github/workflows/      # CI: build & push image, helm lint
└── docs/architecture.md    # Architecture + diagrams
```

## How the requirements map to this repo

| Requirement | Where |
|-------------|-------|
| kops cluster: multiple IGs, mixed instance group, mixed spot/on-demand | `kops/cluster.yaml`, `kops/instancegroups.yaml` |
| Cluster autoscaler for all instance groups | `kops/cluster.yaml` (`clusterAutoscaler`) + per-IG tags |
| Nginx + web app in same pod, shared static via shared storage (not nfs) | `helm/csv-processor/templates/deployment.yaml` (emptyDir) |
| Expose application with a Service | `helm/csv-processor/templates/service.yaml` |
| Auto scaling for deployment | `helm/csv-processor/templates/hpa.yaml` |
| Basic config management with Ansible (app configs in Ansible) | `ansible/` |
| Helm to render K8s objects for re-use across environments | `helm/csv-processor` + `values-{dev,prod}.yaml` |
| Web app to parse/process CSV, print lines to browser | `app/app.py`, `app/templates/` |
| UI to upload CSV and show previously processed files | `app/templates/index.html` |
| Upload processed CSV to S3 | `app/app.py` (`_upload_to_s3`) |
| S3 Glacier transition lifecycle | `infra/s3/main.tf`, `infra/s3/lifecycle-policy.json` |
| Minikube local deploy / Docker Hub / GitHub | `scripts/deploy-minikube.sh`, `.github/workflows/`, this repo |

## Quick start

### 1. Run locally with docker-compose (app + Nginx + MinIO)

```bash
docker compose up --build
# open http://localhost:8080
# MinIO console: http://localhost:9001 (minioadmin / minioadmin)
```

### 2. Deploy to Minikube

```bash
export DOCKERHUB_USER=yourdockerhubuser
./scripts/deploy-minikube.sh
minikube service csv-processor --url
```

### 3. Deploy via Ansible (Ansible-managed config -> Helm)

```bash
cd ansible
ansible-galaxy collection install kubernetes.core
ansible-playbook site.yml -l dev    # or: -l prod
```

### 4. Provision the S3 bucket + Glacier lifecycle

```bash
cd infra/s3
cp terraform.tfvars.example terraform.tfvars   # set a unique bucket_name
terraform init && terraform apply
```

### 5. Provision the kops cluster (not expected to be running)

See [`kops/README.md`](kops/README.md).

## The web application

- Upload a CSV (same format as `soh.csv`: `"id","name","price"`).
- Each line's content is printed back to the browser.
- The file is uploaded to S3 under `processed/<timestamp>-<name>.csv`.
- The home page lists previously processed files (read from S3) including their
  storage class, so Glacier transitions are visible over time.

Configuration is entirely environment-driven (12-factor) so Ansible/Helm can
inject it via ConfigMap/Secret:

| Env var | Purpose |
|---------|---------|
| `S3_BUCKET` | Target bucket |
| `S3_PREFIX` | Key prefix (default `processed/`) |
| `AWS_REGION` | AWS region |
| `S3_ENDPOINT_URL` | Optional (MinIO/LocalStack) |
| `MAX_PREVIEW_ROWS` | Rows to render |
| `GUNICORN_WORKERS` | Gunicorn worker count |

## Testing

```bash
cd app
pip install -r requirements.txt "moto[s3]"
python test_s3_flow.py     # exercises upload + parse + history with mocked S3
```

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for diagrams and a detailed
breakdown.

## Notes & production considerations

- **Credentials**: locally via Secret values; in production use IRSA
  (`serviceAccount.annotations` in `values-prod.yaml`) so no static keys are
  needed.
- **Security**: the app runs as a non-root user; S3 bucket blocks public access
  and is encrypted at rest. The Service is internal by default — expose it
  through an Ingress with TLS in production.
- **Shared storage**: an `emptyDir` volume is used (per the "not nfs"
  requirement). It is pod-local and ephemeral, which is appropriate for static
  assets that the app re-populates on every start.
