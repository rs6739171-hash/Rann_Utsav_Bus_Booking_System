variable "aws_region" {
  description = "AWS region for Vista Dome platform infrastructure"
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Deployment environment (staging, production)"
  type        = string
  default     = "staging"
}

variable "s3_bucket_name" {
  description = "S3 bucket name for invoices, manifests, and media assets"
  type        = string
}
