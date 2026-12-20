# 01A · Hybrid routing — classic Spark JDBC through ExpressRoute

![01A · Hybrid routing — classic Spark JDBC through ExpressRoute](../diagrams/01a-hybrid-routing.png)

[Vector SVG](../diagrams/01a-hybrid-routing.svg) · [Editable Draw.io](../diagrams/01a-hybrid-routing.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Provide an approved private JDBC path from a classic Spark workload to an enterprise database while requiring centralized firewall inspection. Oracle TCP 1521 is an example of a listener port, not a universal requirement; confirm the actual listener and TLS configuration with the source owner. This view follows the packet and its return path rather than the workspace UI or Unity Catalog.

## 2. Components and responsibilities

| Component | Responsibility in the diagram |
|---|---|
| Spark JDBC / container subnet | Initiates database connections. Confirm actual driver/executor source IPs and subnet in the workload. |
| NSG | Permits necessary L3/L4 flows at the relevant classic subnets. It is stateful, not a route selector. |
| Route table (UDR) | Forces the matching enterprise destination prefix to the designated hub firewall next hop. |
| Spoke peering | Supports the approved path to the hub, including forwarded traffic when needed. |
| Azure Firewall | Evaluates source, destination and protocol against network rules; logs matches. For private TCP JDBC use an appropriate network rule. |
| ExpressRoute gateway / circuit | Exchange prefixes and deliver traffic over private peering. The circuit is a connectivity resource, not a VNet subnet. |
| Enterprise router and database | Route replies to the Azure compute prefix; database listener and its access controls independently authorize the connection. |

## 3. Forward and return traffic

**Forward:** Spark resolves the private database hostname through the enterprise DNS path. After the subnet's NSG permits the traffic, route lookup selects an explicit route toward the firewall rather than a competing direct gateway route. The firewall permits only the intended source/destination/port and forwards toward the ExpressRoute gateway using the validated forwarding route. The private circuit and enterprise routing deliver to the database listener.

**Return:** database replies follow enterprise BGP/static routing toward the Azure compute prefix (or the approved translated address if SNAT is explicitly designed). On Azure ingress, the gateway's routing design directs the relevant workload prefix through the same firewall inspection path, then to the spoke and Spark. Stateful inspection depends on seeing the flow correctly in both directions.

A default internet route pointing to a firewall does not beat a more-specific on-premises route learned by BGP. Use appropriately scoped destination routes and assess effective longest-prefix selection. The exact GatewaySubnet route requirements and ExpressRoute FastPath interactions must be validated before changes; do not disable route propagation or add a gateway default route indiscriminately.

## 4. Example route and security contract

The table is symbolic; never enter these placeholder names into the portal unchanged.

| Route/rule scope | Destination or match | Expected behavior |
|---|---|---|
| Classic compute UDR | DB_NETWORK_PREFIX | Virtual appliance → HUB_FIREWALL_PRIVATE_IP, provided this wins relevant route selection. |
| Hub appliance routing | DB_NETWORK_PREFIX | Reach approved enterprise prefixes through ER path; verify effective configuration. |
| GatewaySubnet return design | COMPUTE_SPOKE_PREFIX | Supported route through the hub firewall when required for symmetric inspection. |
| Compute subnet NSG | Approved compute source → DB_NETWORK_PREFIX : TCP 1521 | Allow required outbound connection, keep required Databricks rules. |
| Firewall network policy | Approved compute source → approved DB addresses : TCP 1521 | Permit scoped flow, log decision; deny unrelated destinations/ports per design. |
| Enterprise router/source firewall | Approved Azure source prefix or deliberate translated IP | Return reachability and source allowlist. |

Use an approved DNS suffix path, TLS configuration, database identity and secret management. ExpressRoute private peering is not a substitute for database TLS or permission. Do not assume a source IP from a diagram: determine the actual observed address and NAT behavior.

## 5. Lab sequence and evidence

1. Have network owner verify advertised enterprise prefixes, ER circuit/gateway health, peering and gateway-transit requirements.
2. Review the paired subnet effective routes; compare the proposed UDR with BGP and existing entries. Verify the firewall's route toward on-premises and supported return-path routes before changing them.
3. Add narrowly scoped firewall allow and applicable NSG rules. Verify logging and make the source-team request with approved symbolic requirements; do not submit secrets or broad source ranges.
4. From authorized classic compute, resolve DB_HOSTNAME to the approved private address. Test TCP reachability from the runtime (not just a laptop). A TCP test does not prove authentication.
5. Run a minimal read-only JDBC query against a sanctioned test schema. Confirm firewall logs for the connection, source-side listener evidence and routing symmetry. Perform a negative test against a deliberately unauthorized lab destination and confirm denial.

## 6. Troubleshooting and interview explanation

| Symptom | First investigate |
|---|---|
| Name fails to resolve | Enterprise DNS forwarding, DNS route, correct hostname. |
| TCP times out and firewall has no entry | Competing route, NSG, DNS resolving wrong address, peering. |
| Firewall allows, but client times out | Gateway routes, enterprise ACL/listener, response path or translation mismatch. |
| Socket opens, JDBC rejects login | Database authentication, TLS, credential or schema permissions; do not change routes to solve it. |

Interview: "For inspected JDBC, I explicitly design both directions. A default UDR alone does not force a more-specific BGP database prefix through Azure Firewall. I validate effective routing, source IP, rule hit and return path before diagnosing database credentials."

## Official references

- [Azure Firewall multi-hub/spoke routing](https://learn.microsoft.com/en-us/azure/firewall/firewall-multi-hub-spoke)
- [ExpressRoute FAQ, including FastPath and firewall](https://learn.microsoft.com/en-us/azure/expressroute/expressroute-faqs)
- [Azure virtual network traffic routing](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-udr-overview)
- [Azure Databricks classic networking](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/)
