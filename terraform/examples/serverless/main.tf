terraform {
  required_version = ">= 1.6.0, < 2.0.0"
  required_providers {
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.0"
    }
  }
  backend "azurerm" {}
}

variable "account_id" {
  type = string
}
variable "workspace_id" {
  type = number
}
variable "region" {
  type = string
}
variable "ncc_name" {
  type = string
}
variable "storage_resource_id" {
  type = string
}

provider "databricks" {
  alias      = "account"
  host       = "https://accounts.azuredatabricks.net"
  account_id = var.account_id
}

resource "databricks_mws_network_connectivity_config" "ncc" {
  provider = databricks.account
  name     = var.ncc_name
  region   = var.region
}
resource "databricks_mws_ncc_binding" "workspace" {
  provider                       = databricks.account
  network_connectivity_config_id = databricks_mws_network_connectivity_config.ncc.network_connectivity_config_id
  workspace_id                   = var.workspace_id
}
resource "databricks_mws_ncc_private_endpoint_rule" "storage" {
  for_each                       = toset(["dfs", "blob"])
  provider                       = databricks.account
  network_connectivity_config_id = databricks_mws_network_connectivity_config.ncc.network_connectivity_config_id
  resource_id                    = var.storage_resource_id
  group_id                       = each.value
}
