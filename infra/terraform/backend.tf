# Uncomment and configure after provisioning the remote state S3 bucket and DynamoDB lock table.
# terraform {
#   backend "s3" {
#     bucket         = "lallooji-rann-utsav-tfstate"
#     key            = "vista-dome/terraform.tfstate"
#     region         = "ap-south-1"
#     dynamodb_table = "lallooji-rann-utsav-tflock"
#     encrypt        = true
#   }
# }
