# kops Cluster Provisioning

This directory contains the kops configuration to create a Kubernetes cluster
with multiple instance groups, a mixed instances policy, mixed spot/on-demand
lifecycle, and the cluster-autoscaler enabled for all node groups.

> The case study notes that a running cluster is **not** expected. These files
> are the declarative configuration that would create it.

## What it provisions

| Instance Group       | Role    | Lifecycle  | Sizing       | Notes |
|----------------------|---------|------------|--------------|-------|
| `master-us-east-1{a,b,c}` | Master  | On-demand  | 1 each       | HA control plane across 3 AZs |
| `nodes-ondemand`     | Node    | On-demand  | min 2, max 6 | Baseline capacity, mixed types |
| `nodes-spot`         | Node    | Spot       | min 1, max 10| Burst capacity, capacity-optimized |

- **Multiple instance groups**: 3 masters + 2 worker groups.
- **Mixed instance group**: each worker group uses a `mixedInstancesPolicy`
  with several instance types.
- **Mixed lifecycle**: `nodes-ondemand` is 100% on-demand, `nodes-spot` is 100%
  spot. The two groups together give a mixed-lifecycle cluster.
- **Cluster autoscaler**: enabled cluster-wide via `spec.clusterAutoscaler` and
  on every node group (min != max + autoscaler discovery tags).

## Prerequisites

```bash
# Install kops + kubectl
brew install kops kubectl   # macOS

# S3 bucket to hold kops state
export KOPS_STATE_STORE=s3://spidersilk-kops-state
aws s3 mb ${KOPS_STATE_STORE}

export CLUSTER_NAME=spidersilk.k8s.local
```

## Create the cluster

```bash
# 1. Register the cluster and instance groups from the manifests
kops create -f cluster.yaml
kops create -f instancegroups.yaml

# 2. Create an SSH public key for node access
kops create secret --name ${CLUSTER_NAME} sshpublickey admin -i ~/.ssh/id_rsa.pub

# 3. Build the cloud resources
kops update cluster --name ${CLUSTER_NAME} --yes --admin

# 4. Wait for the cluster to be ready
kops validate cluster --name ${CLUSTER_NAME} --wait 10m
```

## Verify autoscaling

```bash
# cluster-autoscaler runs in kube-system
kubectl -n kube-system get deploy cluster-autoscaler
kubectl -n kube-system logs deploy/cluster-autoscaler | grep -i "scale"
```

## Tear down

```bash
kops delete cluster --name ${CLUSTER_NAME} --yes
```
