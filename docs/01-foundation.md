# 01 · Azure foundation

For the full V3 diagram walkthrough, see the [dedicated architecture chapter](../architectures/01-foundation.md).

![Landing zone, hub and spokes](../diagrams/01-foundation.svg)

[PNG](../diagrams/01-foundation.png) · [Editable Draw.io](../diagrams/01-foundation.drawio)

## Design decisions

- Use a management group and policies for common guardrails; place shared connectivity in a dedicated subscription and workloads in appropriately isolated subscriptions. Resource groups are lifecycle and management scopes, not network or hard security boundaries.
- Plan distinct VNet address spaces for the hub and each workload/environment, reserving growth and avoiding overlap with on-premises and peered networks. Use distinct compute, private endpoint and shared gateway/firewall subnets. Azure Firewall and the gateways have dedicated, documented subnet requirements. Do not treat subnet names as enforcement.
- Hub-spoke peering is not transitive. Configure gateway transit on the hub and use remote gateways on the spoke only where the design requires them; inspect effective routes. ExpressRoute private peering connects the corporate network with Azure; it does not provide DNS or authentication by itself. ExpressRoute is not encryption by default. Plan redundancy, routing and encryption where required.

### Capacity planning

| Prefix | Total IPv4 addresses | Azure usable subnet addresses |
|---|---:|---:|
| /24 | 256 | 251 |
| /25 | 128 | 123 |
| /26 | 64 | 59 |
| /28 | 16 | 11 |

Azure reserves five IPv4 addresses in each subnet. For VNet-injected classic compute, each node consumes one address in **each** of the two dedicated subnets; capacity is constrained by the smaller subnet, not the sum. Include the driver, concurrent clusters, autoscaling peaks, instance pools and growth. A /26 pair is not capacity for 100 simultaneous nodes. Databricks recommends /26 or larger; follow its current VNet injection sizing rules. Workspace and VNet must be in the supported region/subscription arrangement. Choose addresses in IPAM, not from this example.

## Portal/lab sequence

1. Subscriptions → create or select connectivity/workload subscriptions; Resource groups → establish lifecycle groupings.
2. Virtual networks → create disjoint hub and spoke address spaces; Subnets → reserve gateway/firewall, dedicated host/container and private endpoint capacity.
3. Hub/spoke → Peerings → configure both directions and gateway-transit settings as appropriate. ExpressRoute circuits → configure private peering with connectivity provider; connect the virtual network gateway. Production circuit provisioning is outside this lab.
4. Review effective routes and address consumption before provisioning a workspace. Deploy firewall, DNS and explicit egress according to stage 2.

## Validate and limitations

Check non-overlap, subnet available addresses, both peering states, advertised prefixes/BGP routes, gateway transit and route symmetry. Use Network Watcher effective routes/next hop from representative eligible VM NICs; do not assume all managed Databricks interfaces are directly inspectable. Verify corporate reachability through approved paths. Separate production and non-production; do not infer isolation just from address spaces. ExpressRoute, redundant gateways and DNS require organization-specific design and are not deployed by the sample.

## Official references

- [Microsoft Azure hub-spoke architecture](https://learn.microsoft.com/en-us/azure/architecture/networking/architecture/hub-spoke) and [hub-spoke design guidance](https://learn.microsoft.com/en-us/azure/networking/design-guide/hub-spoke)
- [Azure Databricks VNet injection and subnet sizing](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
- [Azure virtual network FAQ](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-faq)

An illustrative capacity plan is a /16 hub, /16 workload VNet, two /24 compute subnets and /27 endpoint subnet (prefix sizes only); select ranges through IPAM. Reserve /26 or larger AzureFirewallSubnet, a sufficiently sized GatewaySubnet (commonly /27 or larger; /26 adds headroom), and dedicated resolver subnets sized to their requirements. Validate BGP versus UDR precedence: a default route does not outweigh a more-specific BGP destination.
