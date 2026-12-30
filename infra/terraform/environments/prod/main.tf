terraform {
  required_version = ">= 1.7.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "azurerm" {
    resource_group_name  = "rg-tfstate-cloudpulse"
    storage_account_name = "sttfstatecloudpulse"
    container_name       = "tfstate"
    key                  = "prod/cloudpulse.tfstate"
    use_oidc             = true
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy    = false
      recover_soft_deleted_key_vaults = true
    }
  }
  use_oidc = true
}

provider "aws" {
  region = var.aws_region
}

variable "azure_location" {
  type    = string
  default = "spaincentral"
}

variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "unique_suffix" {
  type    = string
  default = "cpprod01"
}

variable "container_image" {
  type    = string
  default = "ghcr.io/josesuarezfel/cloudpulse-platform:latest"
}

module "azure_platform" {
  source             = "../../modules/azure-cloudpulse"
  environment        = "prod"
  location           = var.azure_location
  unique_suffix      = var.unique_suffix
  container_image    = var.container_image
  min_replicas       = 2
  max_replicas       = 8
  log_retention_days = 90
  owner              = "cloud-ops-prod"
  cost_center        = "cc-prod-01"
}

module "aws_platform" {
  source             = "../../modules/aws-cloudpulse"
  environment        = "prod"
  region             = var.aws_region
  container_image    = var.container_image
  log_retention_days = 90
  owner              = "cloud-ops-prod"
  cost_center        = "cc-prod-01"
}

output "azure_url" {
  value = module.azure_platform.container_app_fqdn
}

output "aws_ecs_cluster" {
  value = module.aws_platform.ecs_cluster_name
}
