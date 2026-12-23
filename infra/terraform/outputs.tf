output "s3_bucket_id" {
  description = "Provisioned S3 bucket ID"
  value       = module.assets_bucket.bucket_id
}

output "s3_bucket_arn" {
  description = "Provisioned S3 bucket ARN"
  value       = module.assets_bucket.bucket_arn
}
