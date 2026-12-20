variable "subscription_id" {
  type        = string
  description = "Target workload subscription ID."
}
variable "location" {
  type        = string
  description = "Azure region supporting required features."
}
variable "prefix" {
  type        = string
  description = "Generic workload prefix."
}
variable "spoke_cidr" {
  type        = string
  description = "Approved non-overlapping spoke CIDR."
}
variable "host_cidr" {
  type        = string
  description = "Dedicated host subnet CIDR; /26 or larger."
}
variable "container_cidr" {
  type        = string
  description = "Dedicated container subnet CIDR; /26 or larger."
}
variable "endpoint_cidr" {
  type        = string
  description = "Private endpoint subnet CIDR."
}
variable "hub_vnet_name" {
  type        = string
  description = "Existing hub VNet name, in same subscription for this sample."
}
variable "hub_resource_group" {
  type        = string
  description = "Existing hub resource group."
}
variable "firewall_private_ip" {
  type        = string
  description = "Existing reachable firewall next-hop address from approved IPAM."
}
variable "use_remote_gateway" {
  type        = bool
  default     = false
  description = "Enable only if existing hub supports gateway transit."
}
variable "create_access_connector" {
  type        = bool
  default     = false
  description = "Create an optional UC managed identity Access Connector."
}
variable "storage_account_name" {
  type        = string
  description = "Globally unique lab ADLS account name."
}
