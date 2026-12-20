# Azure foundation
Conceptual design, not deployed. Use separate connectivity, management and workload subscriptions under policy-bearing management groups. Separate production and nonproduction spokes, resource groups and deployment identities. Resource groups organize lifecycle, not network isolation.

Reserve nonoverlapping address space with IPAM: hub /16, workload /16, two dedicated /24 Databricks subnets per workspace (host and container), separate endpoint subnet /27. These are illustrative prefix lengths, not addresses. Azure reserves five addresses per subnet; /24 leaves 251, and each classic node consumes an address in each compute subnet. Budget for concurrent drivers, workers, pools and replacement headroom. Use /26 or larger for AzureFirewallSubnet and GatewaySubnet; dedicated resolver subnets /28 or larger.

Peer hub and spokes in both directions; enable forwarded traffic where needed. Enable gateway transit on hub and remote gateway on spoke if using shared ExpressRoute gateway. Peering is not transitive. ExpressRoute private peering exchanges routes via BGP; verify circuit redundancy and symmetric firewall paths. A circuit is not inherently encrypted.

Portal sequence: management groups → subscriptions → resource groups → VNets/subnets → gateway/firewall → peerings → DNS → workloads. Validate nonoverlap, effective routes, BGP advertisements, quota and failover. Do not assume a default route overrides a more-specific BGP route.

[Hub-spoke reference](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/hybrid-networking/hub-spoke) · [Subnet design](https://learn.microsoft.com/en-us/azure/networking/design-guide/hub-spoke) · [Databricks injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
