# S3 Storage + Glacier Transition

The application uploads each processed CSV to S3. A lifecycle policy transitions
objects to cold storage to control cost (the case study's "s3 glacier
transition" requirement).

## Lifecycle

| Age (days) | Storage class   |
|------------|-----------------|
| 0          | STANDARD        |
| 30         | GLACIER         |
| 120        | DEEP_ARCHIVE    |
| 365        | Expired (deleted) |

## Option A — Terraform (recommended)

```bash
cd infra/s3
cp terraform.tfvars.example terraform.tfvars   # edit bucket_name
terraform init
terraform plan
terraform apply
```

## Option B — AWS CLI (apply lifecycle to an existing bucket)

```bash
aws s3api put-bucket-lifecycle-configuration \
  --bucket spidersilk-csv-prod \
  --lifecycle-configuration file://lifecycle-policy.json
```

## IAM for the application

The pod needs `s3:PutObject`, `s3:ListBucket`, and `s3:GetObject` on the bucket.
In production attach this via IRSA (see `helm/.../values-prod.yaml`
`serviceAccount.annotations`). Locally, supply credentials via the chart's
`secret.awsAccessKeyId` / `secret.awsSecretAccessKey` values.

Example policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::spidersilk-csv-prod/processed/*"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::spidersilk-csv-prod"
    }
  ]
}
```
