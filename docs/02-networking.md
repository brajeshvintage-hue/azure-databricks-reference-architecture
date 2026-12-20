# 02 · Network and security

For the full V3 diagram walkthrough, see the [dedicated architecture chapter](../architectures/02-network-paths.md).

![Classic network paths and private endpoints](../diagrams/02-network-paths.svg)

[PNG](../diagrams/02-network-paths.png) · [Editable Draw.io](../diagrams/02-network-paths.drawio)

## Independent enforcement points

| Control | Question it answers | Design |
|---|---|---|
| NSG | Is this L3/L4 flow permitted? | Associate to delegated host/container subnets; preserve Databricks required rules. NSGs are stateful and evaluate inbound/outbound priority rules. |
| UDR | Where is the next hop for this destination? | Associate route table to each relevant subnet; direct selected egress to the hub firewall private address. It does not check a firewall or authorize a connection. |
| Azure Firewall | Is the routed traffic allowed by centralized policy? | Network/application rules as applicable; log decisions; allow platform dependencies and design symmetric return paths. |
| DNS | Which address does this FQDN resolve to? | Enterprise forwarding/Private Resolver, private DNS records and links; no packet filtering. |
| Private endpoint | How can a specific PaaS subresource receive private traffic? | Private IP/NIC within a VNet, approved Private Link connection; separate from storage authorization. |

Classic VNet injection uses dedicated, delegated host (historically public) and container (historically private) subnets. With SCC/no-public-IP, both use private addressing; SCC allows outbound cluster connectivity to the control plane without public inbound access to clusters. VNet injection and SCC are different workspace settings. Explicit outbound connectivity is still required. Avoid blanket internet deny rules without identifying all documented dependencies. Do not assume the workspace “no Azure Databricks rules” setting removes the need to satisfy required networking.

### Routing examples

- **Hybrid JDBC:** Spark runtime → DNS resolves fictional Oracle listener hostname to its private IP → route for on-premises destination prefix points to firewall virtual appliance → firewall allows TCP 1521 from approved compute source → ExpressRoute gateway → listener. Return routing must bring traffic back through stateful firewall when inspection is intended. NSGs permit required flow; verify actual source addresses and any SNAT. Gateway advertises/reaches permitted prefixes; it is not the firewall. JDBC credentials and Oracle authorization remain separate.
- **Private ADLS:** Resolve normal storage DFS/Blob FQDN to private endpoint IP. Local/peered routes may be more specific than the default firewall route; private endpoint network policies and deliberate routes are necessary if inspection is required. Do not assume all private endpoint traffic crosses the firewall.
- **Public Azure service:** DNS resolves public service address. A UDR using an Azure service tag (when supported for routing) can match Microsoft-maintained service IP ranges. An Internet next hop is a routing choice, not a guarantee that traffic crosses the public internet; it bypasses a forced firewall path. Service tags are not DNS, access grants, or a destination account allowlist. Choose deliberate egress policy rather than adding bypasses automatically.

### Service endpoints versus private endpoints

Service endpoints give eligible Azure services a VNet/subnet identity and optimized route to their **public** endpoint; configure service firewall rules and understand route precedence. Private endpoints provide private IP reachability to a particular resource subresource via Private Link. For ADLS Gen2 create DFS and Blob endpoints when required (operations may redirect across them); disable public access only after verifying private DNS and clients. Neither mechanism grants data permissions.

### Workspace private connectivity

Front end: corporate client → DNS resolution → ExpressRoute/private path → workspace private endpoint (databricks_ui_api) → Databricks workspace control plane. Browser SSO additionally uses a browser-authentication endpoint for the auth callback; Entra ID authenticates the user. Browser auth is not a managed identity. Follow regional private DNS/endpoint sharing requirements; do not assume one per workspace. Back-end classic compute-to-control-plane Private Link is a separate deployment choice. SCC can work without Private Link; a front-end endpoint alone does not secure backend or ADLS traffic.

### Portal/lab sequence

1. Virtual network → Subnets → delegate paired compute subnets to Microsoft.Databricks/workspaces; associate NSGs and route tables. On workspace creation choose VNet injection and SCC. Consult workspace NSG instructions.
2. Route tables → Routes → add selected destination prefixes/service tags and next hops; associate compute subnets. Firewall Policy → rule collections → allow required paths, logging enabled. Configure gateway routing with network team.
3. Storage → Networking → Private endpoint connections → create/approve DFS and Blob endpoints in the endpoint subnet. Private DNS zones → create/link appropriate privatelink.dfs.core.windows.net and privatelink.blob.core.windows.net zones. Integrate PE DNS zone groups to create records.
4. Configure hub Azure DNS Private Resolver or equivalent approved DNS forwarder; on-premises conditional forwarding to the resolver for relevant public service DNS zones. Link zones to VNets that resolve via Azure DNS, or to the resolver VNet for centralized custom DNS. VNet peering does not automatically share DNS zone visibility.
5. Workspace → Networking → configure front-end Private Link and browser authentication following regional guidance; configure backend separately as needed. Test private access before disabling public access.

## Validate and limitations

Resolve workspace, browser authentication, DFS and Blob names from each intended client/compute network (private IP returned where intended). Check endpoint connection approval and network reachability/TCP 443 or JDBC 1521; compare effective routes, NSG rules and firewall logs. Validate DNS from both corp and runtime; DNS success alone proves neither a TCP connection nor identity. Confirm positive and negative access tests. Apply service-specific firewall dependencies; the topology deliberately omits an organization-specific complete egress matrix.

## Official references

- [Azure route tables and service endpoint routes](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-udr-overview)
- [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject) · [Secure cluster connectivity](https://learn.microsoft.com/en-us/azure/databricks/security/network/secure-cluster-connectivity)
- [Storage private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints) · [Private endpoint DNS](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns)
- [Databricks Private Link concepts](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/privatelink-concepts) · [Front-end private connectivity](https://learn.microsoft.com/en-us/azure/databricks/security/network/front-end/front-end-private-connect)
- [Network Watcher route diagnosis](https://learn.microsoft.com/en-us/azure/network-watcher/diagnose-vm-network-routing-problem)

For routes of equal prefix length, UDR normally takes precedence over BGP, then system routes, subject to Azure documented exceptions. Do not delete a workspace hosting a regionally shared browser authentication endpoint without planning replacement.
