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

module "assets_bucket" {
  source = "./modules/s3"

  bucket_name = var.s3_bucket_name
  environment = var.environment
}
