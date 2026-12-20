terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
  backend "azurerm" {}
}
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
variable "subscription_id" { type = string }
variable "location" { type = string }
variable "vnet_cidr" { type = string }
variable "host_cidr" { type = string }
variable "container_cidr" { type = string }
resource "azurerm_resource_group" "lab" {
  name = "rg-reference-lab"
  location = var.location
}
resource "azurerm_virtual_network" "spoke" {
  name = "vnet-reference-lab"
  location = var.location
  resource_group_name = azurerm_resource_group.lab.name
  address_space = [var.vnet_cidr]
}
resource "azurerm_subnet" "compute" {
  for_each = { host = var.host_cidr, container = var.container_cidr }
  name = each.key
  resource_group_name = azurerm_resource_group.lab.name
  virtual_network_name = azurerm_virtual_network.spoke.name
  address_prefixes = [each.value]
  delegation {
    name = "databricks"
    service_delegation {
      name = "Microsoft.Databricks/workspaces"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}
