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

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "s3_bucket_name" {
  description = "Globally unique S3 bucket name for invoices and media"
  type        = string
}

variable "domain_name" {
  description = "Optional custom domain for ACM certificate and CloudFront"
  type        = string
  default     = ""
}

variable "db_name" {
  description = "PostgreSQL database name"
  type        = string
  default     = "rann_utsav"
}

variable "db_username" {
  description = "PostgreSQL master username"
  type        = string
  default     = "postgres"
}

variable "db_password" {
  description = "PostgreSQL master password"
  type        = string
  sensitive   = true
}

variable "db_instance_class" {
  description = "RDS PostgreSQL instance class"
  type        = string
  default     = "db.t4g.micro"
}

variable "backend_image_tag" {
  description = "Docker image tag in ECR for backend ECS tasks"
  type        = string
  default     = "latest"
}
