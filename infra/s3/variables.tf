variable "aws_region" {
  description = "AWS region for the bucket"
  type        = string
  default     = "us-east-1"
}

variable "bucket_name" {
  description = "Globally unique S3 bucket name for processed CSV files"
  type        = string
}

variable "object_prefix" {
  description = "Prefix under which processed files are stored"
  type        = string
  default     = "processed/"
}

variable "glacier_transition_days" {
  description = "Days after creation before transitioning to GLACIER"
  type        = number
  default     = 30
}

variable "deep_archive_transition_days" {
  description = "Days after creation before transitioning to DEEP_ARCHIVE (must be >= glacier_transition_days + 90 per S3 rules)"
  type        = number
  default     = 120
}

variable "expiration_days" {
  description = "Days after creation before objects are deleted"
  type        = number
  default     = 365
}
