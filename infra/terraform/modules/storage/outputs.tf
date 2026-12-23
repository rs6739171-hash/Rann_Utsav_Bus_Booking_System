output "bucket_id" {
  value = aws_s3_bucket.this.id
}

output "bucket_arn" {
  value = aws_s3_bucket.this.arn
}

output "cloudfront_domain_name" {
  value = length(aws_cloudfront_distribution.this) > 0 ? aws_cloudfront_distribution.this[0].domain_name : ""
}

output "acm_certificate_arn" {
  value = length(aws_acm_certificate.placeholder) > 0 ? aws_acm_certificate.placeholder[0].arn : ""
}
