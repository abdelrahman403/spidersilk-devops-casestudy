# Screenshots

Captures from the running solution.

## Application running on EKS

![App home page on EKS](eks-app-home.png)
*The CSV Processor home page served through the AWS LoadBalancer (ELB) on EKS —
upload form and the "previously processed files" history read back from S3.*

![Upload result on EKS](eks-app-upload-result.png)
*Result page after uploading `soh.csv` on the EKS deployment: the parsed CSV
lines are printed and the file is confirmed uploaded to S3.*

## Live cluster + S3 state

![EKS cluster and S3 state](eks-cluster-state.png)
*Live `kubectl` and `aws` output: EKS nodes, the app pods (2/2 — Flask + Nginx
sidecar), the LoadBalancer Service, the HPA (autoscaling on CPU/memory), the S3
bucket contents (uploads from EKS, eu-west-1), and the Glacier lifecycle policy.*

## Configuration management & infrastructure

![Ansible deploy output](ansible-deploy-output.png)
*Ansible playbook run (`-l eks`) rendering the app config and driving the Helm
deploy — `PLAY RECAP: ok=3 changed=2 failed=0`.*

![Terraform output](terraform-output.png)
*Terraform `state list` (all S3 resources) and `plan` showing
"No changes. Your infrastructure matches the configuration" — the bucket and
Glacier lifecycle are provisioned and in sync.*

## Rendered architecture diagrams

![Runtime architecture on EKS](architecture-runtime.png)
*Runtime view: Users → ELB → Service → Pod (nginx sidecar + Flask sharing an
emptyDir volume), with the HPA scaling the deployment and Flask uploading to S3,
which transitions to Glacier/Deep Archive via the lifecycle policy.*

![Delivery pipeline](architecture-delivery.png)
*Delivery view: developer → GitHub → Actions builds and pushes the amd64 image
to Docker Hub; Ansible renders config into the Helm chart which deploys to EKS;
Terraform provisions the S3 bucket + Glacier lifecycle.*

## Earlier captures

- `CSV Processor - Result.png` — application result page.
- `Terraform1.png`, `Terraform2.png` — Terraform provisioning the S3 bucket and
  Glacier lifecycle.
