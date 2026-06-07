output "bucket_name" {
  description = "Name of the processed-files bucket"
  value       = aws_s3_bucket.processed.id
}

output "bucket_arn" {
  description = "ARN of the processed-files bucket"
  value       = aws_s3_bucket.processed.arn
}
