# 02 · Network security — NSG, UDR, Azure Firewall and endpoint paths

![02 · Network security — NSG, UDR, Azure Firewall and endpoint paths](../diagrams/02-network-paths.png)

[Vector SVG](../diagrams/02-network-paths.svg) · [Editable Draw.io](../diagrams/02-network-paths.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Use the correct control for each network decision. The diagram compares three paths from a classic Spark workload: private endpoint access to a specific ADLS resource, inspected HTTPS egress via the hub firewall, and an alternative Azure Storage service endpoint route. These are alternative destination-specific designs, not three mandatory hops for every request.

## 2. Components and decision boundaries

| Component | What it does | What it does not do |
|---|---|---|
| NSG on host/container | Stateful allow/deny by direction, priority and source/destination/protocol/ports. | Select the next hop or grant storage rights. |
| UDR / effective route | Determines which matching destination route and next hop win. | Inspect payload or authorize data read/write. |
| Azure Firewall | Central policy and logged network/application inspection when traffic actually reaches it. | Automatically intercept all traffic in peered VNets. |
| Private endpoint | Private NIC/address mapping to specific service subresource. | Grant data access or automatically configure DNS everywhere. |
| Service endpoint | Enables eligible Azure service access via optimized service routing and VNet/subnet identity. | Assign a private IP to the service or identify only a specific storage account by IP. |
| Azure service tag | Microsoft-maintained service address set usable in supported NSG/firewall/routing contexts. | Resolve DNS or act as an account-specific authorization. |

Both dedicated classic subnets require the supported Databricks delegation and security configuration. SCC and no public IPs address compute exposure and cluster-to-control traffic; VNet injection determines where compute is provisioned. They are independent of the front-end workspace Private Link setting.

## 3. Three routes shown

### A — Private ADLS endpoint

The runtime sends HTTPS to the standard DFS or Blob FQDN. Private DNS returns the appropriate private endpoint address. A local/peered/private endpoint route may win over the default route to the firewall. The endpoint forwards to the specific ADLS subresource over Private Link. Storage evaluates network and identity authorization. For mandatory inspection, explicitly design supported private endpoint network policies and routes, test both directions, and do not assume a forced default route is sufficient.

### B — Inspected egress via firewall

An approved public FQDN resolves to a public destination. A matching route (often a forced default UDR) sends traffic to the hub firewall. Network or application rules allow required service dependencies; verify source NAT, logging and certificate requirements. Database TCP flows use suitable network rules. Maintain Databricks control-plane and SCC dependencies; do not perform TLS decryption on Databricks control-plane/SCC connections where certificate pinning prevents it.

### C — Storage service endpoint alternative

For a design that permits the storage public service endpoint, enable Microsoft.Storage service endpoint on the appropriate subnet and allow that subnet in Storage network rules. The service address remains public, but traffic uses Azure service routing. This path can bypass the forced firewall route due to service endpoint route behavior; explicitly approve that trade-off. It is not appropriate as an accidental bypass of a private-only storage requirement. Prefer private endpoints for the private storage approach in the primary reference.

## 4. Route and firewall design process

Determine the DNS answer and destination first. Compare route prefix lengths and effective routes: for equal lengths, UDR normally wins over BGP, then system routes, subject to Azure-specific exceptions (including service endpoints). Record the desired source subnet, destination FQDN/prefix/subresource, TCP port, next hop, firewall policy owner and identity requirements. Treat host and container subnet source needs independently; retain platform-required rules and rule ownership.

Private workspace connectivity also needs separate inbound and classic back-end decisions. An inbound workspace endpoint does not make the SCC back-end or ADLS path private; see [DNS](02a-private-dns.md) and [UC classic](02-unity-classic.md).

## 5. Implementation and validation

1. Assign NSG and route tables on both compute subnets, preserving Databricks-required rules. Review effective outbound rules and routes from an eligible representative interface.
2. Configure firewall application/network rules for approved dependencies. Validate that required destinations resolve and reach the intended next hop; inspect rule records.
3. For route A create DFS and Blob PEs, zone groups and private DNS resolution; for C instead configure supported service endpoint and storage VNet access. These alternatives should not be mixed without explicit design review.
4. Test each allowed path and one sanctioned denied path. Test network reachability separately from ADLS data authorization. Compare the observed setup to the route contract.
5. Keep evidence for all allowed platform dependencies and ensure denial tests do not impact production.

See [existing network implementation notes](../docs/02-networking.md) and the [Terraform example](../terraform/examples/classic/main.tf). The example does not fully implement enterprise ER, firewall policy or shared resolver.

## 6. Interview explanation

"An NSG decides whether a flow is allowed at the subnet or NIC boundary; a UDR decides where it is sent. A firewall can inspect only traffic routed through it. A private endpoint changes the destination to a private IP; an Azure service endpoint uses the service public endpoint. I verify effective routes rather than assuming every packet crosses the firewall."

## Official references

- [Azure routes and route selection](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-udr-overview)
- [Azure network security groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview)
- [Storage private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)
- [Databricks hardened connectivity](https://learn.microsoft.com/en-us/azure/databricks/security/network/deployment-architecture/hardened-connectivity)
