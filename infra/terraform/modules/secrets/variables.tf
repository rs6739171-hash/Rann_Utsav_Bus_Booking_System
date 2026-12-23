variable "name_prefix" {
  type = string
}

variable "database_url_placeholder" {
  type      = string
  sensitive = true
}

variable "redis_url_placeholder" {
  type = string
}
