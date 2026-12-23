terraform {
  required_version = ">= 1.9.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "rann-utsav-vista-dome"
      Owner       = "lallooji-and-sons"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

locals {
  name_prefix = "rann-utsav-${var.environment}"
}

module "network" {
  source = "./modules/network"

  name_prefix = local.name_prefix
  vpc_cidr    = var.vpc_cidr
}

module "database" {
  source = "./modules/database"

  name_prefix             = local.name_prefix
  private_subnet_ids      = module.network.private_subnet_ids
  rds_security_group_id   = module.network.rds_security_group_id
  redis_security_group_id = module.network.redis_security_group_id
  db_name                 = var.db_name
  db_username             = var.db_username
  db_password             = var.db_password
  db_instance_class       = var.db_instance_class
  multi_az                = var.environment == "production"
  skip_final_snapshot     = var.environment != "production"
  deletion_protection     = var.environment == "production"
}

module "storage" {
  source = "./modules/storage"

  name_prefix = local.name_prefix
  bucket_name = var.s3_bucket_name
  domain_name = var.domain_name
}

module "secrets" {
  source = "./modules/secrets"

  name_prefix = local.name_prefix
  database_url_placeholder = (
    "postgresql+asyncpg://${var.db_username}:${var.db_password}@${module.database.rds_endpoint}/${var.db_name}"
  )
  redis_url_placeholder = "redis://${module.database.redis_endpoint}:6379/0"
}

module "ecs" {
  source = "./modules/ecs"

  name_prefix           = local.name_prefix
  environment           = var.environment
  aws_region            = var.aws_region
  vpc_id                = module.network.vpc_id
  public_subnet_ids     = module.network.public_subnet_ids
  private_subnet_ids    = module.network.private_subnet_ids
  alb_security_group_id = module.network.alb_security_group_id
  ecs_security_group_id = module.network.ecs_security_group_id
  secret_arn            = module.secrets.secret_arn
  s3_bucket_id          = module.storage.bucket_id
  s3_bucket_arn         = module.storage.bucket_arn
  acm_certificate_arn   = module.storage.acm_certificate_arn
  image_tag             = var.backend_image_tag
}
