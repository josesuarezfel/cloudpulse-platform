variable "project_name" {
  type    = string
  default = "cloudpulse"
}

variable "environment" {
  type = string
}

variable "region" {
  type    = string
  default = "eu-west-1"
}

variable "container_image" {
  type    = string
  default = "ghcr.io/josesuarezfel/cloudpulse-platform:latest"
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "owner" {
  type    = string
  default = "cloud-ops"
}

variable "cost_center" {
  type    = string
  default = "engineering"
}
