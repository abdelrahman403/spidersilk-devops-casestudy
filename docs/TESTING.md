# Step-by-Step Testing Guide

Run these from the repo root unless a step says otherwise. Steps are ordered so
each builds on the previous one. Every step lists what "success" looks like.

> **Status:** every step below has been executed and verified end-to-end. The
> application was deployed to a live **AWS EKS** cluster, with uploads landing
> in a real **S3** bucket (eu-west-1) that has a **Glacier** lifecycle, and the
> deployment was also driven by **Ansible**. See "Results" at the bottom for a
> summary and the issues found/fixed during testing.
>
> Tooling used: `python3`, `docker` + `docker compose` (via Colima), `kubectl`,
> `helm`, `terraform`, `aws`, `eksctl`, `ansible`, `git`. The image registry is
> Docker Hub (`abdelrahman16/csv-processor`).

---

## Step 1 — Application logic (offline, mocked S3)

Exercises CSV parse → line display → S3 upload → processed-file history without
needing real AWS.

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt "moto[s3]"
python test_s3_flow.py
deactivate
cd ..
```

**Success:** prints
`PASS: upload to S3, line content displayed, and file listed in history`

### Optional: run the app raw in your browser (no S3)

```bash
cd app
source .venv/bin/activate
python app.py            # serves on http://localhost:8080
```

Open http://localhost:8080, upload `../sample-data/soh.csv`. You'll see each
line printed. The S3 upload will show a friendly error because no bucket is
configured — that's expected here (Step 3 covers real S3). `Ctrl+C` to stop.

---

## Step 2 — Build the Docker image

For a local-only test (Colima/compose) a plain build is fine:
```bash
docker build -t csv-processor:dev ./app
docker images | grep csv-processor
```

> **Important for cloud (EKS) deployment:** EKS nodes are `linux/amd64`. On an
> Apple-silicon Mac, a plain `docker build` produces an `arm64` image, which
> crashes on the cluster with `exec format error`. Build and push for amd64
> explicitly with buildx:
> ```bash
> docker buildx build --platform linux/amd64 \
>   -t abdelrahman16/csv-processor:latest \
>   -t abdelrahman16/csv-processor:1.0.0 \
>   --push ./app
> ```

**Success:** the image is listed (local) / pushed to Docker Hub for amd64.

---

## Step 3 — Full local stack: app + Nginx + MinIO (real end-to-end)

This is the most complete local test. It runs the app behind the Nginx sidecar
(serving static files from the shared volume) and a MinIO container acting as
S3, so uploads actually land in object storage.

> **Docker daemon:** if Docker Desktop isn't available, [Colima](https://github.com/abiosoft/colima)
> works with the same `docker`/`docker compose` CLIs:
> ```bash
> brew install colima docker
> colima start
> ```

```bash
docker compose up --build
```

In a second terminal (or open the URLs):

1. App:            http://localhost:8080
2. MinIO console:  http://localhost:9001  (login `minioadmin` / `minioadmin`)

Test flow:
- Upload `sample-data/soh.csv` in the app. You should see the parsed lines and a
  green "Uploaded to S3: s3://spidersilk-csv-local/processed/..." message.
- Refresh the home page — the file appears under "Previously processed files".
- In the MinIO console, open the `spidersilk-csv-local` bucket → `processed/`
  and confirm the object is there.
- Confirm static files are served by Nginx (not Flask):
  ```bash
  curl -I http://localhost:8080/static/css/style.css
  ```
  **Success:** `HTTP/1.1 200` with `Server: nginx`.

Tear down:
```bash
docker compose down -v
```

**Success:** uploads visible in the app history AND in MinIO; static asset
served with an `nginx` Server header.

---

## Step 4 — Helm chart (lint + render)

```bash
helm lint helm/csv-processor

# Render and inspect dev and prod
helm template csv-processor helm/csv-processor -f helm/csv-processor/values-dev.yaml  | less
helm template csv-processor helm/csv-processor -f helm/csv-processor/values-prod.yaml | less
```

Things to verify in the rendered dev output:
```bash
helm template csv-processor helm/csv-processor -f helm/csv-processor/values-dev.yaml \
  | grep -E "kind:|emptyDir|name: shared-static|HorizontalPodAutoscaler"
```

**Success:** `1 chart(s) linted, 0 chart(s) failed`, and the render shows a
Deployment with an `emptyDir` `shared-static` volume plus a
`HorizontalPodAutoscaler`.

---

## Step 5 — Deploy to Kubernetes

This was performed against a live **AWS EKS** cluster. Minikube is included as a
local alternative.

### 5a. Kubernetes

Prerequisites: the image pushed for `linux/amd64` (Step 2).

```bash
# Confirm nodes are Ready
kubectl get nodes

# AWS credentials for the app are injected as a Secret via Helm values.
# (For production prefer IRSA instead of static keys.)
helm upgrade --install csv-processor helm/csv-processor \
  --set app.image.repository=abdelrahman16/csv-processor \
  --set app.image.tag=latest \
  --set app.image.pullPolicy=Always \
  --set service.type=LoadBalancer \
  --set config.awsRegion=eu-west-1 \
  --set config.s3Bucket=<your-bucket-name> \
  --set secret.awsAccessKeyId=$(aws configure get aws_access_key_id) \
  --set secret.awsSecretAccessKey=$(aws configure get aws_secret_access_key) \
  --wait --timeout 5m
```

Verify:
```bash
kubectl get pods -l app.kubernetes.io/name=csv-processor   # 2/2 Running
kubectl get svc csv-processor-csv-processor                # LoadBalancer + ELB hostname
kubectl get hpa                                            # cpu/mem targets, 2-6 replicas

# End-to-end through the public ELB
ELB=$(kubectl get svc csv-processor-csv-processor -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
curl -sI "http://$ELB/static/css/style.css"   # 200, Server: nginx (sidecar serving shared volume)
curl -s -F "file=@sample-data/soh.csv" "http://$ELB/upload" -o /dev/null -w "%{http_code}\n"
aws s3 ls s3://<your-bucket-name>/processed/ --region eu-west-1   # uploaded object present
```

**Success:** pods `2/2 Running`, Service is `LoadBalancer` with an ELB hostname,
the HPA reads CPU/memory, static is served by nginx, and the upload lands in the
real S3 bucket.

> The ELB can take 2–3 minutes to become resolvable after the Service is
> created. `metrics-server` must be present for the HPA to read CPU (EKS managed
> clusters usually have it; otherwise install it).

Tear down (see the Teardown section at the bottom).

### 5b. Minikube (local alternative)

```bash
brew install minikube
export DOCKERHUB_USER=abdelrahman16
./scripts/deploy-minikube.sh
kubectl get pods                      # 2/2 Running
kubectl get hpa csv-processor
minikube service csv-processor --url
```

Check the two containers share the volume:
```bash
kubectl get pod -l app.kubernetes.io/name=csv-processor \
  -o jsonpath='{.items[0].spec.containers[*].name}{"\n"}'
# -> app nginx
```

---

## Step 6 — Ansible (Ansible-managed config → Helm)

Install Ansible and the kubernetes collection:
```bash
pip install ansible kubernetes
ansible-galaxy collection install kubernetes.core
```

> If `ansible-playbook` isn't on your PATH after a framework-Python install, add
> its bin dir, e.g.:
> `export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:$PATH"`

The repo defines three environments (`dev`, `prod`, `eks`) as distinct host
aliases so their `group_vars` don't collide. The `eks` environment mirrors the
live deployment (LoadBalancer, eu-west-1, the real bucket).

Render-only (inspect what Ansible would deploy, no cluster needed):
```bash
cd ansible
ansible localhost -m template \
  -a "src=templates/helm-values.yaml.j2 dest=/tmp/eks-values.yaml" \
  -e @group_vars/all.yml -e @group_vars/eks.yml
cat /tmp/eks-values.yaml
cd ..
```

Full deploy to EKS (drives `helm upgrade --install`). AWS credentials and the
Flask secret are passed at runtime via extra-vars and never stored in the repo:
```bash
cd ansible
ansible-playbook site.yml -l eks \
  -e aws_access_key_id=$(aws configure get aws_access_key_id) \
  -e aws_secret_access_key=$(aws configure get aws_secret_access_key) \
  -e flask_secret_key=$(openssl rand -hex 16)
cd ..
```

**Success:** `PLAY RECAP` shows `ok=3 changed=2 failed=0`, the rendered values
are written to `/tmp/csv-processor-eks-values.yaml`, and the release is upgraded
on the cluster (verify with `helm list` and `kubectl get pods`).

---

## Step 7 — Terraform: S3 bucket + Glacier lifecycle

Validate (no AWS creds needed):
```bash
cd infra/s3
terraform init
terraform validate
terraform fmt -check
```

Plan / apply (needs AWS credentials and a globally-unique bucket name):
```bash
aws sts get-caller-identity        # confirm you're authenticated
cp terraform.tfvars.example terraform.tfvars
# edit terraform.tfvars: set a unique bucket_name
terraform plan
terraform apply
```

Verify the lifecycle rule after apply:
```bash
aws s3api get-bucket-lifecycle-configuration --bucket <your-bucket-name>
```

**Success:** `terraform validate` returns "Success!"; after apply the lifecycle
shows GLACIER at 30d and DEEP_ARCHIVE at 120d. (Verified here: `terraform plan`
reports "No changes. Your infrastructure matches the configuration".)

Tear down:
```bash
terraform destroy
cd ../..
```

---

## Step 8 — kops cluster manifests (validation only)

A running cluster is not expected. To validate the manifests you can install
kops and dry-run them:

```bash
brew install kops

export KOPS_STATE_STORE=s3://your-kops-state-bucket
export CLUSTER_NAME=spidersilk.k8s.local

kops create -f kops/cluster.yaml --dry-run -o yaml
kops create -f kops/instancegroups.yaml --dry-run -o yaml
```

**Success:** kops parses both manifests and echoes the resolved objects without
errors.

---

## Step 9 — CI workflow (GitHub Actions)

The workflow builds/pushes the image to Docker Hub and lints the chart. To run
it for real:

1. Create the GitHub repo and push (see below).
2. Add repo secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`.
3. Push to `main` (or use the Actions tab → Run workflow).

You can validate the YAML locally without running it:
```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/build-and-push.yml')); print('workflow YAML ok')"
```

---

## Pushing to GitHub

`gh` isn't installed. Either install it:
```bash
brew install gh
gh auth login
gh repo create spidersilk-devops-casestudy --public --source=. --remote=origin --push
```

…or create the repo in the GitHub UI and push manually:
```bash
git remote add origin https://github.com/<you>/spidersilk-devops-casestudy.git
git branch -M main
git push -u origin main
```

---

## Before you submit — remaining placeholders

The Docker Hub user has been set to `abdelrahman16` and the bucket name follows
the pattern `spidersilk-csv-<ACCOUNT_ID>` (a globally-unique S3 bucket name). If
you fork/rename, update:

- `bucket_name` in `infra/s3/terraform.tfvars` (must be globally unique).
- `eks.amazonaws.com/role-arn` in `values-prod.yaml` (only if using IRSA on EKS).
- The image repository (`abdelrahman16/csv-processor`) in
  `helm/csv-processor/values*.yaml` and `ansible/group_vars/all.yml` if you push
  to a different registry account.

---

## Teardown (stop incurring AWS charges)

```bash
# 1. Remove the app + LoadBalancer (deletes the ELB)
helm uninstall csv-processor

# 2. Delete the EKS nodegroup (stops EC2 charges) — optional, if you created it
eksctl delete nodegroup --cluster <cluster-name> --name <nodegroup-name> --region us-east-1

# 3. Empty + destroy the S3 bucket (versioned, so delete all versions first)
aws s3api delete-objects --bucket <bucket> --region eu-west-1 \
  --delete "$(aws s3api list-object-versions --bucket <bucket> --region eu-west-1 \
    --query '{Objects: Versions[].{Key:Key,VersionId:VersionId}}' --output json)" 2>/dev/null || true
cd infra/s3 && terraform destroy && cd ../..

# 4. (Local) stop the container runtime
docker compose down -v
colima stop
```

---

## Results — what was verified, and issues found & fixed

All steps were executed successfully. Highlights:

| Area | Verified |
|------|----------|
| App logic (parse, display, S3 upload, history) | ✅ offline + real S3 |
| Docker image (non-root) + full local stack | ✅ nginx sidecar serves shared static |
| S3 bucket + Glacier lifecycle (Terraform) | ✅ `plan` clean, lifecycle confirmed |
| EKS deploy: pods 2/2, LoadBalancer, HPA | ✅ live, end-to-end upload to S3 |
| Ansible-managed config → Helm | ✅ `ok=3 changed=2 failed=0` |

Real issues caught by testing and fixed (see git history):

1. **S3 Deep Archive timing** — AWS requires DEEP_ARCHIVE ≥ 90 days after
   GLACIER. Changed 90 → 120 days.
2. **Shared-volume permissions (non-root)** — the app (uid 10001) couldn't write
   to the root-owned shared volume. Fixed via Dockerfile ownership + Helm
   `fsGroup: 10001` (app container `runAsUser`, nginx still root).
3. **Container start ordering (compose)** — nginx died resolving `app:8080`.
   Added an app healthcheck + `depends_on: service_healthy`.
4. **`cp -a` under Kubernetes `fsGroup`** — preserving timestamps failed with
   EPERM on the group-writable (not owned) volume; switched to `cp -r`.
5. **amd64 image for EKS** — arm64 build crashed with `exec format error`; build
   with `buildx --platform linux/amd64`.
6. **Ansible group_vars collision** — `localhost` in all groups merged vars
   (prod won, flipping Service to ClusterIP). Fixed with per-env host aliases.
7. **Ansible reserved var + removed callback** — renamed `namespace` →
   `release_namespace`; replaced the removed `community.general.yaml` callback
   with `result_format=yaml`.

Screenshots of the running system are in [`Screenshots/`](Screenshots/).
