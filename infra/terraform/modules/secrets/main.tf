resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.name_prefix}/backend/env"
  description             = "Runtime secrets for Lallooji & Sons Vista Dome backend"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    DATABASE_URL            = var.database_url_placeholder
    REDIS_URL               = var.redis_url_placeholder
    JWT_SECRET_KEY          = "CHANGE_ME_IN_SECRETS_MANAGER"
    RAZORPAY_KEY_ID         = "CHANGE_ME_IN_SECRETS_MANAGER"
    RAZORPAY_KEY_SECRET     = "CHANGE_ME_IN_SECRETS_MANAGER"
    RAZORPAY_WEBHOOK_SECRET = "CHANGE_ME_IN_SECRETS_MANAGER"
    SMS_API_KEY             = "CHANGE_ME_IN_SECRETS_MANAGER"
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}
