variable "project_name" {
  type    = string
  default = "cloudpulse"
}

variable "environment" {
  type = string
}

variable "location" {
  type    = string
  default = "spaincentral"
}

variable "unique_suffix" {
  type = string
}

variable "container_image" {
  type    = string
  default = "ghcr.io/josesuarezfel/cloudpulse-platform:latest"
}

variable "min_replicas" {
  type    = number
  default = 1
}

variable "max_replicas" {
  type    = number
  default = 4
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
