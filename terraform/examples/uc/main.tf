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

variable "workspace_host" {
  type = string
}
variable "access_connector_id" {
  type        = string
  description = "ARM ID of an existing Access Connector with storage data access."
}
variable "user_assigned_identity_id" {
  type        = string
  default     = null
  description = "Optional ARM resource ID of the attached UAMI; null for system-assigned."
}
variable "credential_name" {
  type = string
}
variable "location_name" {
  type = string
}
variable "storage_url" {
  type        = string
  description = "Approved, non-overlapping ABFSS URL for an existing container/path."
}
provider "databricks" {
  host = var.workspace_host
}
resource "databricks_storage_credential" "lake" {
  name = var.credential_name

  azure_managed_identity {
    access_connector_id = var.access_connector_id
    managed_identity_id = var.user_assigned_identity_id
  }
  comment = "Reference storage credential; scoped grants managed separately."
}
resource "databricks_external_location" "lake" {
  name            = var.location_name
  url             = var.storage_url
  credential_name = databricks_storage_credential.lake.name
  comment         = "Governed external path."
}
