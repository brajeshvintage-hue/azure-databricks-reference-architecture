resource "azurerm_resource_group" "workload" {
  name     = "${var.prefix}-rg"
  location = var.location
}
resource "azurerm_virtual_network" "spoke" {
  name                = "${var.prefix}-vnet"
  location            = var.location
  resource_group_name = azurerm_resource_group.workload.name
  address_space       = [var.spoke_cidr]
}
data "azurerm_virtual_network" "hub" {
  name                = var.hub_vnet_name
  resource_group_name = var.hub_resource_group
}

resource "azurerm_virtual_network_peering" "spoke_to_hub" {
  name                         = "spoke-to-hub"
  resource_group_name          = azurerm_resource_group.workload.name
  virtual_network_name         = azurerm_virtual_network.spoke.name
  remote_virtual_network_id    = data.azurerm_virtual_network.hub.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
  use_remote_gateways          = var.use_remote_gateway
}
resource "azurerm_virtual_network_peering" "hub_to_spoke" {
  name                         = "hub-to-spoke-${var.prefix}"
  resource_group_name          = var.hub_resource_group
  virtual_network_name         = data.azurerm_virtual_network.hub.name
  remote_virtual_network_id    = azurerm_virtual_network.spoke.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
  allow_gateway_transit        = var.use_remote_gateway
}
locals {
  compute_subnets = {
    host      = var.host_cidr
    container = var.container_cidr
  }
}
resource "azurerm_subnet" "compute" {
  for_each             = local.compute_subnets
  name                 = "${var.prefix}-${each.key}"
  resource_group_name  = azurerm_resource_group.workload.name
  virtual_network_name = azurerm_virtual_network.spoke.name
  address_prefixes     = [each.value]

  delegation {
    name = "databricks"
    service_delegation {
      name    = "Microsoft.Databricks/workspaces"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action", "Microsoft.Network/virtualNetworks/subnets/prepareNetworkPolicies/action", "Microsoft.Network/virtualNetworks/subnets/unprepareNetworkPolicies/action"]
    }
  }
}
resource "azurerm_subnet" "endpoints" {
  name                 = "${var.prefix}-endpoints"
  resource_group_name  = azurerm_resource_group.workload.name
  virtual_network_name = azurerm_virtual_network.spoke.name
  address_prefixes     = [var.endpoint_cidr]
}

resource "azurerm_network_security_group" "compute" {
  for_each            = local.compute_subnets
  name                = "${var.prefix}-${each.key}-nsg"
  location            = var.location
  resource_group_name = azurerm_resource_group.workload.name
}
resource "azurerm_subnet_network_security_group_association" "compute" {
  for_each                  = local.compute_subnets
  subnet_id                 = azurerm_subnet.compute[each.key].id
  network_security_group_id = azurerm_network_security_group.compute[each.key].id
}
resource "azurerm_route_table" "compute" {
  for_each            = local.compute_subnets
  name                = "${var.prefix}-${each.key}-rt"
  location            = var.location
  resource_group_name = azurerm_resource_group.workload.name

  route {
    name                   = "default-via-firewall"
    address_prefix         = "0.0.0.0/0"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = var.firewall_private_ip
  }
}
resource "azurerm_subnet_route_table_association" "compute" {
  for_each       = local.compute_subnets
  subnet_id      = azurerm_subnet.compute[each.key].id
  route_table_id = azurerm_route_table.compute[each.key].id
}

resource "azurerm_databricks_workspace" "classic" {
  name                          = "${var.prefix}-workspace"
  resource_group_name           = azurerm_resource_group.workload.name
  location                      = var.location
  sku                           = "premium"
  public_network_access_enabled = false

  custom_parameters {
    no_public_ip                                         = true
    virtual_network_id                                   = azurerm_virtual_network.spoke.id
    public_subnet_name                                   = azurerm_subnet.compute["host"].name
    private_subnet_name                                  = azurerm_subnet.compute["container"].name
    public_subnet_network_security_group_association_id  = azurerm_subnet_network_security_group_association.compute["host"].id
    private_subnet_network_security_group_association_id = azurerm_subnet_network_security_group_association.compute["container"].id
  }

  depends_on = [azurerm_subnet_route_table_association.compute, azurerm_virtual_network_peering.spoke_to_hub, azurerm_virtual_network_peering.hub_to_spoke]
}
resource "azurerm_storage_account" "lake" {
  name                            = var.storage_account_name
  resource_group_name             = azurerm_resource_group.workload.name
  location                        = var.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  is_hns_enabled                  = true
  min_tls_version                 = "TLS1_2"
  public_network_access_enabled   = false
  shared_access_key_enabled       = false
  allow_nested_items_to_be_public = false
}

locals {
  endpoint_zones = {
    dfs               = "privatelink.dfs.core.windows.net"
    blob              = "privatelink.blob.core.windows.net"
    databricks_ui_api = "privatelink.azuredatabricks.net"
  }
}
resource "azurerm_private_dns_zone" "service" {
  for_each            = local.endpoint_zones
  name                = each.value
  resource_group_name = azurerm_resource_group.workload.name
}
resource "azurerm_private_dns_zone_virtual_network_link" "spoke" {
  for_each              = local.endpoint_zones
  name                  = "${var.prefix}-${each.key}"
  resource_group_name   = azurerm_resource_group.workload.name
  private_dns_zone_name = azurerm_private_dns_zone.service[each.key].name
  virtual_network_id    = azurerm_virtual_network.spoke.id
}
resource "azurerm_private_endpoint" "service" {
  for_each            = local.endpoint_zones
  name                = "${var.prefix}-${each.key}-pe"
  location            = var.location
  resource_group_name = azurerm_resource_group.workload.name
  subnet_id           = azurerm_subnet.endpoints.id

  private_service_connection {
    name                           = "${var.prefix}-${each.key}-connection"
    private_connection_resource_id = each.key == "databricks_ui_api" ? azurerm_databricks_workspace.classic.id : azurerm_storage_account.lake.id
    subresource_names              = [each.key]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.service[each.key].id]
  }
}
resource "azurerm_databricks_access_connector" "uc" {
  count               = var.create_access_connector ? 1 : 0
  name                = "${var.prefix}-access-connector"
  resource_group_name = azurerm_resource_group.workload.name
  location            = var.location
  identity {
    type = "SystemAssigned"
  }
}
# Deliberately no automatic data-role grant at account scope.
# Assign to the required container scope using a separately reviewed privileged workflow.
output "storage_resource_id" {
  value = azurerm_storage_account.lake.id
}
output "workspace_resource_id" {
  value = azurerm_databricks_workspace.classic.id
}
output "access_connector_id" {
  value = try(azurerm_databricks_access_connector.uc[0].id, null)
}
output "access_connector_principal_id" {
  value = try(azurerm_databricks_access_connector.uc[0].identity[0].principal_id, null)
}
