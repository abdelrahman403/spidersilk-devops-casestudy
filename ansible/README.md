# Ansible Configuration Management

Ansible is the single source of truth for the **application configuration**.
The playbook renders the config (S3 bucket, region, prefix, tuning knobs) and
deploys the Helm release with those values, so the same configs can drive any
environment.

## Layout

```
ansible/
├── ansible.cfg
├── inventory.ini
├── group_vars/
│   ├── all.yml          # shared app config
│   ├── dev.yml          # dev overrides
│   └── prod.yml         # prod overrides
├── templates/
│   └── helm-values.yaml.j2   # app config -> Helm values
└── site.yml             # playbook: render config + helm upgrade --install
```

## Usage

```bash
# Dev (Minikube)
ansible-playbook site.yml -l dev

# Prod
ansible-playbook site.yml -l prod
```

The playbook:
1. Reads the application configuration from `group_vars`.
2. Renders it into a Helm values file (`templates/helm-values.yaml.j2`).
3. Runs `helm upgrade --install` for the `csv-processor` chart.

This keeps **application configs in Ansible** (per the case study) while Helm
remains responsible for rendering the Kubernetes objects.

## Requirements

```bash
ansible-galaxy collection install kubernetes.core
pip install kubernetes
```
