# Enterprise Azure Databricks — implementation walkthrough

Reference architecture and study guide, 21 December 2026. No actual environment identifiers, IP addresses or CIDRs. This is a proposed implementation sequence, not a record of completed deployments. Follow the linked official portal walkthroughs for screenshots; portal layouts and feature availability can change. Screenshots are linked through their source guides rather than copied.

[Enterprise topology](../architectures/00-enterprise-overview.md) | [Validation](validation.md)

## Architecture
```mermaid
flowchart TD
 A[Azure foundation and identity] --> B[Hub and spoke networking]
 B --> C[Subnets, NSGs, routes and firewall]
 C --> D[Workspace provisioning]
 D --> E[Private Link and DNS]
 E --> F[Classic connectivity validation]
 D --> G[Databricks account console]
 G --> H[NCC and serverless network policies]
 H --> I[Approve private endpoints on business ADLS]
 G --> J[Identity and Unity Catalog]
 J --> K[Workspace security and compute]
 I --> K
 K --> L[Jobs, CI/CD, monitoring and readiness]
```

## Phase A — Azure infrastructure

| Step | Portal activity and expected outcome | Official walkthrough |
|---|---|---|
| 1 | Establish management groups, subscriptions, resource groups, Entra groups, RBAC/PIM and Azure Policy. | [Landing zones](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/landing-zone/) |
| 2 | Connectivity subscription: hub VNet, ExpressRoute gateway, Azure Firewall, DNS resolver; establish peering and return routes. | [Hub-spoke](https://learn.microsoft.com/en-us/azure/networking/design-guide/hub-spoke) |
| 3 | Workload spoke: dedicated host and container subnets, non-delegated endpoint subnet, SHIR subnet if needed. Reserve address capacity via IPAM. | [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject) |
| 4 | Create/associate NSGs before or during workspace deployment; prepare UDRs and firewall policies. Do not manually override Databricks-managed rules. | [VNet injection and NSG rules](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject) |
| 5 | Azure portal > Create Azure Databricks > Networking: choose spoke, host (historically public) and container (private) subnets, SCC and required NSG rule mode. Stage public access restrictions so authorized access is validated first. No Azure Databricks Rules is not the same as no NSG. | [Classic Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/private-link-standard) |
| 6 | Create workspace private endpoints: front-end UI/API and regional browser authentication in transit/hub endpoint subnet; back-end UI/API in spoke endpoint subnet (proposed placement). Target type Microsoft.Databricks/workspaces; subresources databricks_ui_api and browser_authentication. Azure creates NIC/private IP. Create separate ADLS blob/dfs and Key Vault endpoints as required. | [Front-end](https://learn.microsoft.com/en-us/azure/databricks/security/network/front-end/front-end-private-connect), [Back-end](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/private-link-standard) |
| 7 | Private endpoint DNS tab: integrate with central private DNS zones or policy-managed zone groups. Link VNets or configure forwarding through central DNS. | [Private Link DNS at scale](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/azure-best-practices/private-link-and-dns-integration-at-scale) |
| 8 | Review effective NSGs/routes, firewall rules, required control-plane dependencies, symmetric hybrid routes and approved egress. Network team receives source, destination, protocol, port, direction and next-hop matrix. | [Classic networking](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/) |
| 9 | Validate five paths below before enforcing final restrictions. | [Private Link concepts](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/privatelink-concepts) |

### Step 8 — Worked example: Databricks JDBC to on-premises Oracle

**Why:** An ingestion job running on classic compute in a workload spoke must read Oracle over private hybrid connectivity. The design requires centralized inspection in the connectivity subscription, least-privilege network access, and a valid return path. ExpressRoute supplies connectivity, not application authorization or firewall inspection by itself.

```mermaid
flowchart TD
 A["Databricks classic compute / container subnet"] --> B["NSG: permit Oracle TCP 1521"]
 B --> C["UDR: Oracle prefix via virtual appliance"]
 C --> D["Hub Azure Firewall / connectivity subscription"]
 D --> E["ExpressRoute gateway"]
 E --> F["On-premises Oracle listener"]
 F -. "Return traffic via ExpressRoute" .-> E
 E -.-> D
 D -.-> A
```

#### Portal configuration mock-ups

These are illustrative field-level mock-ups, not live screenshots. Addresses are placeholders; priority values are examples.

| NSG outbound rule field | Example |
|---|---|
| Source | DATABRICKS_CONTAINER_CIDR |
| Source ports | * |
| Destination | ORACLE_PRIVATE_IP |
| Destination port | 1521 |
| Protocol | TCP |
| Action | Allow |
| Priority | 200 |
| Name | Allow-Oracle-JDBC |

**Why NSG:** Permit the required connection at the compute subnet boundary. Review effective rules, including Databricks-managed rules and default allows; this rule alone does not deny other traffic.

| Route table field | Example |
|---|---|
| Route name | Oracle-via-firewall |
| Destination type | IP Addresses |
| Destination prefix | ORACLE_NETWORK_CIDR |
| Next hop type | Virtual appliance |
| Next hop address | HUB_FIREWALL_PRIVATE_IP |

**Why UDR:** Steer Oracle-bound traffic to the hub firewall rather than directly to the ExpressRoute gateway. A default route alone may lose to a more-specific BGP route. Validate effective routes and gateway transit.

| Firewall Policy > Rule collections > Add a rule collection | Example |
|---|---|
| Collection name | Databricks-to-Oracle |
| Collection type | Network |
| Priority | 200 |
| Collection action | Allow |
| Collection group | DefaultNetworkRuleCollectionGroup (example) |
| Rule name | Allow-Oracle-JDBC |
| Source type / source | IP Address / DATABRICKS_CONTAINER_CIDR |
| Protocol | TCP |
| Destination type / destination | IP Address / ORACLE_PRIVATE_IP |
| Destination ports | 1521 |

**Why firewall:** Centrally authorize and log the required flow. The collection defines action and priority; the rule defines the traffic match. Validate actual source addresses and firewall SNAT behavior. Ensure return routing through the stateful firewall, including appropriate gateway subnet routing where supported. NSGs and Azure Firewall are stateful; a separate reverse allow rule is not normally needed for response traffic.

**DNS and authentication:** Resolve the Oracle hostname using enterprise DNS when applicable. JDBC credentials and Oracle permissions are separate from network reachability. The Databricks Access Connector provides managed identity for supported Azure resource access, not Oracle routing.

**Validation:** Check DNS resolution, effective routes and NSGs, firewall network logs, TCP connectivity from the actual compute environment, JDBC authentication, and a negative test against an unauthorized destination or port. No deployment or test has been performed.

Official references: [NSGs](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview), [Azure routing](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-udr-overview), [Firewall policy rules](https://learn.microsoft.com/en-us/azure/firewall/policy-rule-sets), [ExpressRoute routing](https://learn.microsoft.com/en-us/azure/expressroute/expressroute-routing).

### DNS checkpoints
- Workspace zone: `privatelink.azuredatabricks.net`.
- ADLS zones: `privatelink.dfs.core.windows.net` and `privatelink.blob.core.windows.net`.
- Key Vault zone: `privatelink.vaultcore.azure.net`.
- Example: mystorage.dfs.core.windows.net → CNAME mystorage.privatelink.dfs.core.windows.net → private A record. The application uses the original hostname. DNS zone group creates/manages private A records, not the public service CNAME.

### Five connectivity paths
| Source | Destination | Proposed path |
|---|---|---|
| Enterprise user | Workspace UI/API | ExpressRoute, hub, front-end PE; browser authentication |
| Classic compute | Databricks control plane | SCC over HTTPS, back-end PE |
| Classic compute | Business ADLS | DFS/Blob PE |
| Classic compute | On-prem Oracle | Firewall, ExpressRoute, TCP 1521 example |
| Classic compute | Key Vault | PE where direct runtime access is needed |

For each: verify DNS, effective routing, NSG/firewall, application authentication, allowed and denied access. These are planned tests, not executed tests.

## Phase B — Databricks account console
[Open account console](https://accounts.azuredatabricks.net)

10. Account admins, delegated roles, workspace inventory, DEV/QA/PROD assignments and separation of duties.
11. Identity federation, Entra provisioning, account groups, service principals, workspace assignments, OAuth and workload identity federation.
12. Security > Network connectivity configurations: create regional NCC (example name canada-central-01; region Canada Central if supported), attach to workspace in the same region. Add private endpoint rules using target Azure resource ID and subresource (dfs/blob as required). Databricks creates the endpoint in its managed network; no customer subnet selection. Azure portal > business ADLS > Networking > Private endpoint connections > approve pending connection. Check NCC status ESTABLISHED, then test serverless access. NCC creation alone does not establish private access.
13. Review context-based ingress controls, serverless egress/network policies, IP access lists where applicable, authentication/token governance and feature availability. Test before enforcement.
14. Regional Unity Catalog metastore, admin and workspace assignment; managed storage design.
15. Billing roles, budgets, usage policies, account settings and feature previews.

**NCC screenshot walkthrough:** [Microsoft serverless Private Link guide](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/serverless-private-link). [Databricks illustrated storage walkthrough](https://databricks-solutions.github.io/starter-journey/docs/03-data-access-etl/cloud-object-storage/azure/).

Classic compute uses customer VNet private endpoints. Serverless uses NCC-managed private endpoints. Both can coexist on business ADLS; ADF/SHIR may still need the customer path. Workspace-managed storage is a separate resource and connectivity requirement.

## Phase C — Workspace administration

For the end-to-end group onboarding procedure, environment access matrix, compute access controls and positive/negative tests, follow [Development team onboarding](development-team-onboarding.md).
[Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/)

16. Workspace Settings: users, groups, entitlements, admin roles, object permissions, authentication and security controls.
17. Unity Catalog: Azure access connector/managed identity, storage RBAC, storage credentials, external locations, catalogs, schemas, volumes, grants and workspace bindings. Separate Azure RBAC from UC permissions.
18. Compute: policies, access modes, runtime, VM types, autoscaling, auto-termination, pools, SQL warehouses, serverless and approved libraries/init scripts.
19. Secrets and security: scope ACLs, Key Vault-backed scopes where supported, export controls, isolation and credential lifecycle.
20. Workloads: Lakeflow jobs and pipelines, run-as identities, job permissions, retries and notifications.
21. CI/CD: Git folders, Azure DevOps, Terraform, deployment bundles, federated deployment identity and promotion approvals.
22. Governance: lineage, sharing/AI feature controls if required, tags, cost allocation, budgets and access reviews.
23. Operations: audit logs, system tables, diagnostic settings, alerting, incident response, backup/recovery and RTO/RPO.
24. Production acceptance: positive/negative security tests, connectivity, permissions, compute startup, cost and recovery evidence.

## Study checkpoint
Discussed: foundation, networking, workspace provisioning, private endpoints, DNS, NSG ownership, NCC and endpoint approval. Pending: detailed routing/firewall validation, account identity, network policy settings, Unity Catalog, workspace configuration and operations. Team ownership and optional features must be validated against the actual organization.

## Additional official references
- [Azure Databricks administration](https://learn.microsoft.com/en-us/azure/databricks/admin/)
- [Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/)
- [Compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies)
- [System tables](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/)
