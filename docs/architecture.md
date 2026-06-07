# Architecture

> Rendered diagram images (real AWS/K8s icons) are in
> [`Screenshots/architecture-runtime.png`](Screenshots/architecture-runtime.png)
> and [`Screenshots/architecture-delivery.png`](Screenshots/architecture-delivery.png).
> The Mermaid diagrams below are the text-based equivalents.

## 1. High-level overview

```mermaid
flowchart TB
    user([User / Browser])

    subgraph AWS["AWS Cloud"]
        subgraph K8S["Kubernetes cluster (kops)"]
            subgraph CP["Control plane (3x on-demand, multi-AZ)"]
                m1[master-1a]
                m2[master-1b]
                m3[master-1c]
            end

            subgraph NODES["Worker node groups (cluster-autoscaler)"]
                od[["nodes-ondemand<br/>on-demand · 2-6<br/>mixed types"]]
                sp[["nodes-spot<br/>spot · 1-10<br/>mixed types"]]
            end

            svc{{Service<br/>ClusterIP/NodePort}}
            hpa[/HPA 2-10 replicas/]

            subgraph POD["Pod (replicated by Deployment)"]
                nginx[Nginx sidecar<br/>:80<br/>serves /static]
                app[Flask app<br/>:8080<br/>CSV parse + upload]
                vol[(emptyDir<br/>shared-static<br/>NOT nfs)]
                app -- copies css/js --> vol
                nginx -- reads --> vol
                nginx -- proxy / --> app
            end
        end

        s3[(S3 bucket<br/>processed/)]
        glacier[(Glacier /<br/>Deep Archive)]
    end

    user -->|HTTP| svc --> nginx
    hpa -. scales .-> POD
    app -->|put_object| s3
    s3 -->|lifecycle 30d/120d| glacier
```

## 2. In-pod detail (shared storage, not NFS)

The Deployment runs **two containers in one pod**:

- **Flask app** (`app:8080`): handles uploads, parses CSV, prints line content,
  uploads files to S3, and lists previously processed files. On startup its
  entrypoint copies the static assets (`css`, `js`) into a shared `emptyDir`
  volume.
- **Nginx sidecar** (`nginx:80`): the pod's entrypoint to traffic. It serves
  `/static/*` directly from the shared `emptyDir` volume and reverse-proxies all
  other requests to the Flask app.

The `emptyDir` volume satisfies the "share public files through shared storage
(not nfs)" requirement — both containers mount the same volume; the app writes,
Nginx reads.

## 3. Configuration & delivery flow

```mermaid
flowchart LR
    ans[Ansible<br/>group_vars + template] -->|renders| vals[Helm values]
    vals --> helm[Helm chart<br/>csv-processor]
    helm -->|renders| k8sobj[K8s objects<br/>Deployment, Service,<br/>HPA, ConfigMap, Secret]
    k8sobj --> cluster[(Kubernetes)]

    dev[Developer] -->|git push| gh[GitHub]
    gh -->|Actions| dh[(Docker Hub<br/>image)]
    dh --> cluster
```

- **Ansible** owns the application configuration (`group_vars/*`) and renders it
  into Helm values, then runs `helm upgrade --install`.
- **Helm** renders the Kubernetes objects and is parameterized per environment
  (`values-dev.yaml`, `values-prod.yaml`) for re-use.
- **GitHub Actions** builds the image and pushes it to Docker Hub.

## 4. Component responsibilities

| Component | Responsibility |
|-----------|----------------|
| kops (`kops/`) | Cluster + instance groups (mixed spot/on-demand), cluster-autoscaler |
| Flask app (`app/`) | CSV upload UI, parsing, S3 upload, history view |
| Nginx sidecar | Static asset serving from shared volume, reverse proxy |
| Helm chart (`helm/`) | Renders all K8s objects, per-env values |
| Ansible (`ansible/`) | Application config management + deploy orchestration |
| Terraform (`infra/s3/`) | S3 bucket + Glacier lifecycle policy |
| GitHub Actions | Build/push image, lint chart |

## 5. Request lifecycle

1. User opens the app via the Service (NodePort on Minikube / Ingress in prod).
2. Nginx serves the HTML and static assets (CSS/JS from the shared volume).
3. User uploads a CSV → request proxied to Flask.
4. Flask parses the CSV, renders each line to the browser, and uploads the file
   to S3 under `processed/`.
5. The S3 lifecycle policy later transitions the object to Glacier, then Deep
   Archive, then expires it.
6. The home page lists previously processed files by reading them back from S3.
