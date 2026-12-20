# 01 · Azure landing zone, hub-and-spoke and subnet foundation

![01 · Azure landing zone, hub-and-spoke and subnet foundation](../diagrams/01-foundation.png)

[Vector SVG](../diagrams/01-foundation.svg) · [Editable Draw.io](../diagrams/01-foundation.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Build the Azure landing zone and address plan before deploying Databricks. Shared connectivity belongs in a controlled hub; workload environments occupy isolated spokes. Management hierarchy controls governance and lifecycle; the VNet and its subnet configuration control connectivity. Use the diagram to separate these two concerns rather than treating a resource group as a network perimeter.

## 2. Diagram components

| Component | Role and placement |
|---|---|
| Entra tenant and management groups | Common management scope for Azure Policy and inherited role assignments. Tenant is the identity boundary; a management group organizes subscriptions. |
| Connectivity subscription | Shared network ownership, independent from workload lifecycle. |
| Hub VNet | Shared transit and connectivity. |
| GatewaySubnet | Dedicated subnet for the ExpressRoute virtual network gateway. Use the supported size and routing requirements. |
| AzureFirewallSubnet | Dedicated Azure Firewall subnet; normally /26 or larger for the illustrated deployment. |
| DNS resolver subnet | Dedicated delegated subnet for inbound resolver; outbound resolver uses a separate subnet if needed. DNS zones are Azure resources linked to VNets, not deployed into a resolver subnet. |
| Workload subscription and spoke VNet | Separate resource management and private addressing for compute and endpoints. |
| Host and container subnets | Dedicated delegated pair for classic VNet injection. Historically portal names may say public/private, but SCC removes public IPs from classic compute VMs. |
| Endpoint subnet | Non-Databricks-delegated placement for private endpoint NICs. Size for storage, workspace and future endpoint requirements. |
| Workspace, ADLS and Key Vault | Azure resources managed through ARM; the service resources themselves are not contained in the VNet. |
| Nonproduction spoke | Illustrative separate VNet and state boundary; expand to separate DEV, QA and PROD as the governance design requires. |

## 3. Address planning and capacity

Use symbolic prefixes from approved IPAM; do not copy corporate addresses into Git. Prefix lengths below are illustrative rather than fixed requirements.

| Scope | Example size | Reason |
|---|---|---|
| Hub / spoke VNet | /16 each, nonoverlapping | Reserve growth and avoid ambiguity with on-premises and other VNets. |
| Host / container | /24 each | 251 usable IPv4 addresses per subnet after Azure's five reserved addresses. |
| GatewaySubnet | /26 illustrated | Size for chosen gateway and future scale; verify service-specific minimum. |
| AzureFirewallSubnet | /26 | Required sizing for the standard hub pattern. |
| Private endpoint subnet | /27 | 27 usable addresses; calculate actual endpoint/NIC demand and growth. |
| Private Resolver subnet | /28 illustrated | Dedicated endpoints with product-specific delegation and size. |

A classic node consumes an address in each of the paired Databricks subnets. A /24 pair is not 502 nodes; its theoretical address ceiling is 251 nodes before considering other utilization and operational headroom. Include drivers, concurrent clusters, pools, autoscaling peaks and temporary upgrade capacity. Validate sizing and deployment constraints in the selected region and workspace SKU.

## 4. Connectivity and ownership

1. Hub and production spoke have bilateral VNet peering. Enable forwarded traffic/gateway transit only as the approved topology requires, and a remote gateway on the spoke when sharing the hub gateway. Peering itself is not transitive.
2. Corporate BGP prefixes are learned through the ExpressRoute gateway. Workload UDRs determine whether the preferred path uses the gateway directly or firewall inspection; [hybrid routing](01a-hybrid-routing.md) gives the forward and return routes.
3. The endpoint subnet presents private IPs to service clients. [Private DNS](02a-private-dns.md) is a separate service configuration, not something peering automatically provisions.
4. The platform team controls environment isolation, policies and role assignments; the network team controls peering, IPAM and changes to shared hub routes. Use separate Terraform state to avoid coupling shared assets with workload lifecycles.

## 5. Implementation order

- Create/select management groups, subscriptions and resource groups, assign baseline policy in audit first, and obtain approved VNet/subnet prefixes.
- Provision hub/spoke VNets and their required subnets; coordinate gateway, firewall and resolver with their owners. Configure both peerings and gateway transit only after prerequisites are ready.
- Associate the classic NSG/UDR pairs and delegate only host/container to the Databricks service. Preserve required platform rules.
- Create workspace with VNet injection and SCC; do not confuse no public compute IPs with disabling public workspace UI. Establish private endpoints, DNS and egress before final access restrictions.
- Create storage and Key Vault with service authorization and supported private access. The [classic Terraform example](../terraform/examples/classic/main.tf) assumes an existing hub and implements only part of the workload foundation.

## 6. Acceptance, trade-offs and interview explanation

Verify both peerings, gateway routes, overlap and address utilization, delegated subnet requirements, DNS links and representative effective next hops. Prove nonproduction cannot reach restricted production paths merely by having a peering. Greater subnet capacity reduces exhaustion risk but must be reserved through IPAM; a hub introduces shared operational dependencies which need failover and monitoring.

Interview: "I design address capacity and shared transit first, because VNet injection commits the workspace to a subnet pair and route/security configuration. Subscription boundaries are management isolation, while routing, firewalls and identity establish actual access boundaries."

See the existing [foundation implementation notes](../docs/01-foundation.md) for additional capacity examples.

## Official references

- [Azure hub-and-spoke design and gateway transit](https://learn.microsoft.com/en-us/azure/networking/design-guide/hub-spoke)
- [Azure Firewall placement and routes](https://learn.microsoft.com/en-us/azure/networking/design-guide/azure-firewall)
- [Databricks VNet injection and subnet sizing](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
- [Azure DNS Private Resolver](https://learn.microsoft.com/en-us/azure/dns/dns-private-resolver-overview/)
