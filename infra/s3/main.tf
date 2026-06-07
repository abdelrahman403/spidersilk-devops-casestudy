# =============================================================================
# S3 bucket for processed CSV files, with a lifecycle policy that transitions
# objects to Glacier (and Deep Archive) and eventually expires them.
# =============================================================================
terraform {
  required_version = ">= 1.3.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "processed" {
  bucket = var.bucket_name

  tags = {
    Project   = "spidersilk-casestudy"
    ManagedBy = "terraform"
  }
}

# Block all public access.
resource "aws_s3_bucket_public_access_block" "processed" {
  bucket                  = aws_s3_bucket.processed.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Server-side encryption at rest.
resource "aws_s3_bucket_server_side_encryption_configuration" "processed" {
  bucket = aws_s3_bucket.processed.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "processed" {
  bucket = aws_s3_bucket.processed.id
  versioning_configuration {
    status = "Enabled"
  }
}

# -----------------------------------------------------------------------------
# Glacier transition lifecycle rule (the case study requirement).
# Objects under the processed/ prefix move:
#   - to GLACIER after `glacier_transition_days`
#   - to DEEP_ARCHIVE after `deep_archive_transition_days`
#   - expire after `expiration_days`
# Noncurrent versions are also transitioned/expired to control cost.
# -----------------------------------------------------------------------------
resource "aws_s3_bucket_lifecycle_configuration" "processed" {
  bucket = aws_s3_bucket.processed.id

  rule {
    id     = "glacier-transition"
    status = "Enabled"

    filter {
      prefix = var.object_prefix
    }

    transition {
      days          = var.glacier_transition_days
      storage_class = "GLACIER"
    }

    transition {
      days          = var.deep_archive_transition_days
      storage_class = "DEEP_ARCHIVE"
    }

    expiration {
      days = var.expiration_days
    }

    noncurrent_version_transition {
      noncurrent_days = var.glacier_transition_days
      storage_class   = "GLACIER"
    }

    noncurrent_version_expiration {
      noncurrent_days = var.expiration_days
    }
  }
}
