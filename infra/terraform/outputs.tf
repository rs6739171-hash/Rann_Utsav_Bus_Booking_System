output "alb_dns_name" {
  description = "Public DNS name of the Application Load Balancer"
  value       = module.ecs.alb_dns_name
}

output "ecr_repository_url" {
  description = "ECR repository URL for the backend Docker image"
  value       = module.ecs.ecr_repository_url
}

output "frontend_ecr_repository_url" {
  description = "ECR repository URL for the frontend Docker image"
  value       = module.ecs.frontend_ecr_repository_url
}

output "rds_endpoint" {
  description = "RDS PostgreSQL 16 endpoint"
  value       = module.database.rds_endpoint
}

output "cloudfront_url" {
  description = "CloudFront distribution domain name for S3 assets (if enabled)"
  value       = module.storage.cloudfront_domain_name != "" ? "https://${module.storage.cloudfront_domain_name}" : "manual-cdn"
}

output "redis_endpoint" {
  description = "ElastiCache Redis 7 endpoint"
  value       = module.database.redis_endpoint
}
