variable "name_prefix" {
  type = string
}

variable "bucket_name" {
  type = string
}

variable "domain_name" {
  description = "Optional custom domain for ACM certificate & CloudFront alias"
  type        = string
  default     = ""
}

variable "enable_cloudfront" {
  description = "Whether to provision CloudFront distribution and OAC policy"
  type        = bool
  default     = false
}
