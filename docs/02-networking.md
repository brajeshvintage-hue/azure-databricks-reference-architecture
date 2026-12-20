# Networking and security
NSGs filter stateful L3/L4 traffic; UDRs select next hops; firewall applies centralized policy. Associate NSGs and route tables with both delegated compute subnets; preserve Databricks-required managed rules. SCC removes public IPs from classic compute and initiates outbound control connectivity; VNet injection determines placement, not SCC. Provide explicit egress.

| Destination | Route intent | Authorization |
|---|---|---|
| On-premises database | Source prefix via hub firewall, then ExpressRoute | NSG and firewall permit required database port; symmetric return |
| ADLS private endpoint | Private endpoint route; inspect only with supported PE policies and explicit routes | Storage data RBAC/ACL or UC credential |
| Public dependencies | Default route to firewall | Documented regional FQDNs/service tags and ports |
| Control plane | SCC relay or classic Private Link | Required platform rules |

Longest prefix wins; equal prefix normally UDR > BGP > system. Service tags represent changing service IP ranges, not identity. Service endpoints keep public service DNS and use subnet identity for firewall rules; private endpoints provide private IPs and require DNS. Service endpoint routes can bypass forced egress. A default UDR alone does not force private endpoint traffic through firewall.

Create blob and dfs endpoints as required; link private DNS zones to resolving VNets or use hub Private DNS Resolver and conditional forwarding from on-premises. Resolve normal service FQDN to private IP. Do not hardcode endpoint IPs. Separate inbound workspace Private Link, classic back-end Private Link, and serverless outbound NCC endpoints. Configure browser authentication endpoint per regional design when private browser SSO requires it; avoid deleting shared authentication workspace.

Validate from authorized client and compute: DNS, TCP/TLS, effective routes and NSG rules, firewall logs, endpoint approval, positive and negative access. Check both directions for hybrid flows. No live tests performed.

[Private Link hub-spoke](https://learn.microsoft.com/azure/architecture/networking/guide/private-link-hub-spoke-network) · [Databricks Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/privatelink-concepts)
