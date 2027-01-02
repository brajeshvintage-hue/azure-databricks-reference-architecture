# Enterprise Azure Databricks — implementation walkthrough

Reference architecture and study guide, 21 December 2026. No actual environment identifiers, IP addresses or CIDRs. This is a proposed implementation sequence, not a record of completed deployments. Follow the linked official portal walkthroughs for screenshots; portal layouts and feature availability can change. Official screenshots are embedded using vendor image links, with source article references.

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

[Account console and workspace lifecycle runbook](account-console-workspace-lifecycle.md) — account bootstrap, administrative boundaries, workspace commissioning, change management and approved decommissioning.
[Open account console](https://accounts.azuredatabricks.net)

10. Account admins, delegated roles, workspace inventory, DEV/QA/PROD assignments and separation of duties.
11. Identity federation, Entra provisioning, account groups, service principals, workspace assignments, OAuth and workload identity federation.
12. Security > Network connectivity configurations: create regional NCC (example name canada-central-01; region Canada Central if supported), attach to workspace in the same region. Add private endpoint rules using target Azure resource ID and subresource (dfs/blob as required). Databricks creates the endpoint in its managed network; no customer subnet selection. Azure portal > business ADLS > Networking > Private endpoint connections > approve pending connection. Check NCC status ESTABLISHED, then test serverless access. NCC creation alone does not establish private access.
13. Review context-based ingress controls, serverless egress/network policies, IP access lists where applicable, authentication/token governance and feature availability. Test before enforcement.
14. Regional Unity Catalog metastore, admin and workspace assignment; managed storage design.
15. Billing roles, account budgets, account settings and feature previews. Serverless usage policies are managed through workspace Settings > Compute.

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
Discussed: foundation, networking, workspace provisioning, private endpoints, DNS, NSG ownership, NCC and endpoint approval. The labs below cover these areas; live deployment and validation remain outstanding. Team ownership and optional features must be validated against the actual organization.

## Additional official references
- [Azure Databricks administration](https://learn.microsoft.com/en-us/azure/databricks/admin/)
- [Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/)
- [Compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies)
- [System tables](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/)


## Hands-on platform engineering labs

The following field-level portal references are illustrative, not captured screenshots. Use placeholders throughout. Execute in DEV first; obtain change approval before QA/PROD. Record evidence and rollback steps.

### Lab 1 — Workspace provisioning


#### Study first — workspace building blocks

| Component / setting | Meaning and scope |
|---|---|
| Azure tenant, subscription, resource group | Directory/authorization boundary, billing and resource grouping respectively; subscription Owner is not Databricks account admin |
| Workspace type / pricing tier / region | Selects supported architecture and features; validate hybrid/classic vs serverless-only, regional and quota constraints |
| Control plane / classic compute plane / serverless compute plane | Databricks management services; customer-network classic compute; Databricks-managed serverless compute respectively |
| VNet injection | Place classic compute in approved spoke with dedicated host/container subnets; not serverless networking |
| SCC / No public IP | Classic cluster connectivity without public IPs; does not by itself establish workspace UI Private Link |
| NSG / UDR / firewall | Traffic filtering / next-hop routing / centralized inspection and egress controls; different functions |
| Managed resource group | Workspace-managed infrastructure; do not manually modify managed resources |

Before provisioning, explain workspace SKU, subnet sizing, region, required network paths, owner, deployment identity, cost, rollback and validation. Use the current portal links below; do not use sample network addresses in enterprise deployments.


**Current portal workflow:** [Microsoft Learn workspace creation](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/infra-setup/create-workspaces/azure/manual) documents Basics > Premium > Hybrid workspace type, then Networking > VNet > host and container subnets. The current article has written steps; an older Microsoft community deployment article supplies the networking screenshots below.


#### Official Azure portal screens

![Create virtual network — Microsoft Learn](https://learn.microsoft.com/en-us/azure/dns/media/private-dns-portal/create-virtual-network-basics.png)

![Edit subnet — Microsoft Learn](https://learn.microsoft.com/en-us/azure/dns/media/private-dns-portal/subnet-ipv4-space.png)

[Image source](https://learn.microsoft.com/en-us/azure/dns/private-dns-getstarted-portal). These are vendor sample values, not enterprise network addresses. Create two dedicated subnets using approved address ranges, then follow [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject) to select the VNet and subnets in the workspace Networking tab. Databricks-specific networking wizard screenshots are included below.

#### Databricks-specific Azure portal networking screens

[Microsoft Analytics on Azure deployment walkthrough](https://techcommunity.microsoft.com/blog/analyticsonazure/guide-for-architecting-azure-databricks-design-to-deployment/4473095) contains genuine workspace creation screenshots. The article is an older portal example; apply the current Hybrid workspace guidance above.

1. Networking: enable SCC and injection into the approved spoke.

![Workspace wizard VNet injection](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LUJEYlp1SA?image-dimensions=730x327&revision=15)

2. Select the planned host and container subnet names and CIDRs.

![Workspace wizard host and container subnet settings](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LVJuVkdZdg?image-dimensions=730x279&revision=15)

3. Review NAT, public access and the required NSG rules mode against the approved Private Link design.

![Workspace wizard public access and NSG rule mode](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LUE2MDBGNw?image-dimensions=736x148&revision=15)

4. Use the private endpoint creation panel if available in the portal wizard, or deploy endpoints after creating the workspace.

![Workspace wizard private endpoint panel](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LUIwSXBYeQ?image-dimensions=748x439&revision=15)

**New workspace compatibility checkpoint (December 2026):** Microsoft documents that new workspaces omit legacy DBFS root/mounts, Hive metastore, no-isolation shared compute, and runtimes older than 13.3 LTS. Do not design the new environment around these legacy features. Use Unity Catalog tables/volumes and supported Standard or Dedicated compute. Existing workspaces can differ. [Current workspace planning guide](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/infra-setup/create-workspaces/).

Azure portal > Create a resource > Azure Databricks > Create. Basics: select approved subscription, resource group, region, Premium tier and workspace name. Networking: enable VNet injection, select workload VNet and delegated host/container subnets, enable secure cluster connectivity (no public IP). Select NSG rule mode consistent with the Private Link design. Review + create. Validate deployment, subnet delegation, effective routes and compute startup. Do not disable public access until private UI/API and authentication paths work.

### Lab 2 — Private endpoints and DNS


#### Study first — private network components

| Component | Purpose / differentiation |
|---|---|
| Front-end Private Link | Private user/client access to workspace UI/API |
| Back-end Private Link (where configured) | Private classic compute-to-control-plane connectivity |
| Browser authentication endpoint | Supports applicable private browser sign-in path; separate from workspace API endpoint |
| Storage private endpoint (blob/dfs/file as needed) | Connects to a specific storage subresource; doesn't grant data permission |
| Private DNS zone and VNet link | Resolve the right service FQDN to its private address from connected networks |
| DNS Private Resolver inbound endpoint | Accepts DNS queries from on-premises/connected networks |
| Outbound endpoint and forwarding ruleset | Forwards matching Azure DNS queries to approved external/on-prem DNS |
| NSG / UDR / firewall / peering / ExpressRoute | Filtering, forwarding route, inspection, network adjacency and private WAN transport; none replaces DNS or authentication |

Study ingress vs egress, source/target and DNS before designing. Test name resolution, TCP reachability, authentication and authorization separately from the actual origin; a successful DNS lookup is not proof of authorized access.


#### Azure DNS Private Resolver — official portal screenshots

[Microsoft Learn source](https://learn.microsoft.com/en-us/azure/dns/private-resolver-endpoints-rulesets). The following three screenshots were directly inspected. Addresses shown are Microsoft's public example values, not enterprise addresses.

1. DNS Private Resolvers > selected resolver > Inbound endpoints > Add an endpoint. Select the dedicated delegated subnet and approved static address if required by the DNS design.

![Add inbound endpoint](https://learn.microsoft.com/en-us/azure/dns/media/private-resolver-endpoints-rulesets/static-inbound-endpoint.png)

2. Verify the inbound endpoint provisioning state and configure the enterprise DNS conditional forwarder to its approved address.

![Inbound endpoint status](https://learn.microsoft.com/en-us/azure/dns/media/private-resolver-endpoints-rulesets/east-inbound-endpoint.png)

3. For Azure-to-on-premises DNS, configure an outbound endpoint in its own delegated subnet and associate a forwarding ruleset.

![Outbound endpoint status](https://learn.microsoft.com/en-us/azure/dns/media/private-resolver-endpoints-rulesets/east-outbound-endpoint.png)

Validate resolution from both networks; avoid forwarding rules that loop back into the resolver's own VNet. Open DNS forwarding rulesets > selected ruleset > Virtual network links. Verify the intended spoke link and avoid linking a rule back to its own inbound resolver.

![DNS forwarding ruleset VNet links](https://learn.microsoft.com/en-us/azure/dns/media/private-resolver-endpoints-rulesets/ruleset-links.png)


#### Official Azure hub/spoke peering screen

![Microsoft Learn Azure portal Add peering dialog](https://learn.microsoft.com/en-us/azure/reusable-content/ce-skilling/azure/includes/media/virtual-network-create-network-peer/add-peering.png)

[Official source](https://learn.microsoft.com/en-us/azure/private-link/tutorial-dns-on-premises-private-resolver). Image verified directly. Open Virtual networks > selected VNet > Peerings > Add. Select the approved remote VNet and review forwarded traffic and gateway transit settings in both directions. The vendor example simulates on-premises using peering; do not copy its gateway settings into an ExpressRoute hub/spoke design. Validate both peering states, effective routes and DNS resolution from the client network. For DNS Private Resolver, the same tutorial documents the Basics and Inbound Endpoints tabs; a dedicated resolver screenshot was not found in that tutorial.


#### Official Azure portal screens

![Create private DNS zone — Microsoft Learn](https://learn.microsoft.com/en-us/azure/dns/media/private-dns-portal/create-private-zone.png)

![Add virtual network link — Microsoft Learn](https://learn.microsoft.com/en-us/azure/dns/media/private-dns-portal/dns-add-virtual-network-link.png)

[Image source](https://learn.microsoft.com/en-us/azure/dns/private-dns-getstarted-portal). Use the service-specific Private Link zone rather than the sample zone; leave VM auto-registration off for Private Link zones. Follow [Databricks inbound Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/front-end/front-end-private-connect) for UI/API and browser authentication endpoints, and [resolver deployment](https://learn.microsoft.com/en-us/azure/private-link/tutorial-dns-on-premises-private-resolver) for on-premises resolution. Additional generic Azure private endpoint wizard screens and resolver screenshots are included in this lab.



[Open the full-size portal mock-up](../diagrams/private-link-dns-portal-mockups.svg). These are recreated field-level illustrations, not actual screenshots. For centralized DNS, link the resolver VNet and any directly resolving VNets as required by the DNS design. For browser authentication, use the designated regional authentication workspace and select the browser_authentication subresource instead of databricks_ui_api.

#### Databricks browser authentication endpoint — Azure portal

[Microsoft Analytics on Azure source](https://techcommunity.microsoft.com/blog/analyticsonazure/guide-for-architecting-azure-databricks-design-to-deployment/4473095). From the designated regional authentication workspace, open Networking > Private endpoint connections > Add. The resource subresource must be browser_authentication; the UI/API endpoint uses databricks_ui_api instead.

![Databricks browser authentication subresource](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LWk3UFRwdw?image-dimensions=720x190&revision=15)

![Browser authentication endpoint VNet and subnet](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LVc3RVhLMg?image-dimensions=645x115&revision=15)

![Browser authentication endpoint private DNS](https://techcommunity.microsoft.com/t5/s/gxcuf89792/images/bS00NDczMDk1LWlVTTFqOA?image-dimensions=666x82&revision=15)

Use the authorized hub/transit private endpoint subnet and existing central DNS zone. Maintain the designated authentication workspace and validate browser SSO before enforcing restrictions.

#### Private endpoint creation — official Azure wizard screens

[Microsoft Learn source: Azure Relay Private Link](https://learn.microsoft.com/en-us/azure/azure-relay/private-link-service). These are genuine Azure portal screenshots of the shared private endpoint wizard, using Azure Relay as the vendor example. For our Databricks and storage design select the resource and subresource in the table below instead.

1. Resource tab: select the Databricks workspace, ADLS account or Key Vault, and the appropriate target subresource.

![Resource tab — Azure portal](https://learn.microsoft.com/en-us/azure/azure-relay/media/private-link-service/create-private-endpoint-resource-page.png)

2. Virtual Network tab: select the approved endpoint VNet and non-delegated PE subnet, not the dedicated Databricks host/container subnets.

![Virtual network tab — Azure portal](https://learn.microsoft.com/en-us/azure/azure-relay/media/private-link-service/create-private-endpoint-virtual-network-page.png)

3. DNS tab: select the centrally managed zone corresponding to the service. Check the zone group and A record after deployment.

![DNS tab — Azure portal](https://learn.microsoft.com/en-us/azure/azure-relay/media/private-link-service/create-private-endpoint-dns-page.png)

Azure portal > Private endpoints > Create > Basics: approved subscription, resource group and region. Resource: select target resource and subresource. Virtual network: select non-delegated endpoint subnet. DNS: integrate with approved central private DNS zone (avoid duplicate zones). Review + create; approve connection on target if required.

| Target | Subresource | Private DNS zone |
|---|---|---|
| Databricks workspace UI/API | databricks_ui_api | privatelink.azuredatabricks.net |
| Regional browser authentication | browser_authentication | privatelink.azuredatabricks.net |
| ADLS Gen2 | dfs | privatelink.dfs.core.windows.net |
| ADLS blob | blob | privatelink.blob.core.windows.net |
| Key Vault | vault | privatelink.vaultcore.azure.net |

Azure portal > Private DNS zones > Create > select zone name above. Virtual network links > Add > choose DNS-consuming VNet or resolver VNet according to central DNS design; disable auto-registration for Private Link zones. Private endpoint > DNS configuration: verify zone group and A record. For hybrid DNS, configure conditional forwarding via the enterprise DNS service to Azure DNS Private Resolver inbound endpoint; configure outbound forwarding rules for on-premises names as needed. Do not forward on-premises queries directly to Azure's platform DNS address.

Validate from enterprise client and actual compute using nslookup on original service FQDN, then HTTPS or storage API access. Check private address resolution, endpoint approval, peering, effective routes, firewall logs and application authorization. A private endpoint does not itself disable public access. Keep regional browser authentication endpoint lifecycle independent of disposable workspaces.

### Lab 3 — Account console and NCC


#### Study first — account and serverless connectivity

| Component | Scope / responsibility |
|---|---|
| Entra Global Administrator | Initial Azure Databricks account bootstrap when appropriate; not routine platform role |
| Databricks account admin | Account identities, workspaces, regional governance and account configuration |
| Workspace admin | Local workspace administration; not inherently account admin |
| Metastore / workspace assignment | Regional governance database and its association with approved workspace(s) |
| NCC | Azure account-level regional construct for managed serverless connectivity; workspace attachment and destination endpoint rules |
| Endpoint request / approval / established | Databricks creates request; Azure destination owner approves; verify established and actual workload reachability |
| Serverless network policy | Supported outbound network restrictions; not the NCC, identity grant or usage policy |

Check region, workspace assignment, required subresources, DNS/connectivity and storage authorization independently. Compare classic VNet routes with managed serverless reachability. Do not assume workspace Owner has account console access.


#### NCC private endpoint rules — verified official screenshot

![Databricks NCC private endpoint rules showing ESTABLISHED status](https://learn.microsoft.com/en-us/azure/databricks/_static/images/security/network/serverless-network-security-endpoints.png)

[Official source](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/serverless-private-link). Account console > Security > Network connectivity configurations > Add network configuration. Match the workspace region, attach the NCC under Workspaces > Update workspace, then add endpoint rules using the destination resource ID and subresource (blob or dfs as required). Approve the pending request in Azure resource > Networking > Private endpoint connections. Return to NCC and verify ESTABLISHED as pictured; test from serverless compute. This image was directly retrieved from the official article. Creation-dialog images were not present in that article.


#### Official Databricks account console

![Account console — Microsoft Learn](https://learn.microsoft.com/en-us/azure/databricks/_static/images/administration-guide/account-console-azure.png)

[Image source](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts). The vendor capture uses older navigation labels; follow current documentation for Security > Network connectivity configurations and Catalog > metastore. [NCC and storage configuration](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure). NCC screenshots appear below; the specific SCIM credential screen remains unverified.



[Open full-size mock-ups](../diagrams/databricks-account-console-mockups.svg). These are recreated field-level illustrations, not actual screenshots; labels and available settings vary by tenant.

| Administration task | Navigation and configuration | Validation |
|---|---|---|
| Workspace inventory | Account console > Workspaces > select workspace; review region and federation | Confirm correct environment and identity federation |
| Account identities | User management > Groups; locate Entra-provisioned group | Compare membership with Entra provisioning logs |
| Workspace access | Workspaces > selected workspace > Permissions; assign approved account group as User or Admin | Test ordinary member login and verify unassigned user denied |
| Metastore assignment | Catalog > Metastores > regional metastore > Workspaces; assign intended workspace | Verify Catalog Explorer and catalog bindings; assignment alone does not grant data access |
| NCC | Security > Network connectivity configurations; create regional NCC, attach workspace, add endpoint rule | Approve connection on target Azure resource; verify established status and serverless connectivity |
| SCIM | Entra admin center > Enterprise applications > approved SCIM app > Provisioning; test connection and scope assigned groups | Review provisioning logs, verify account group membership and test removal in DEV |

#### NCC end-to-end portal walkthrough — vendor example screens

[Databricks Industry Solutions Starter Journey](https://databricks-solutions.github.io/starter-journey/docs/03-data-access-etl/cloud-object-storage/azure/) is a legacy illustrated guide superseded by current [Microsoft Learn serverless private connectivity instructions](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/serverless-private-link). Screenshots are useful for navigation; follow current documentation if labels differ.

1. In the account console, open Security and find network connectivity configurations.

![Account console Security and NCC](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/28_ncc.png)

2. Add a regional NCC. Choose the same region as the workspace.

![Add network connectivity configuration](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/29_ncc_endpoint.png)

3. Copy the business ADLS resource ID from Azure, then add a private endpoint rule for the required subresource.

![Add NCC private endpoint rule](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/30_ncc.png)

4. In Azure, open the target business storage account's Networking > Private endpoint connections. Approve the expected pending Databricks connections.

![Azure storage pending private endpoint connections](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/33_ncc.png)

![Azure storage approve private endpoint](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/34_ncc.png)

5. In the Databricks account console, select Workspaces > workspace > Update workspace. Select the regional NCC and save the association.

![Workspace networking NCC selection](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/35_ncc.png)

![Save workspace NCC association](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/36_ncc.png)

Confirm the endpoint rules are established and validate access from a serverless notebook/job. Classic compute private endpoints remain separate.

#### Metastore administration

[Databricks Industry Solutions illustrated metastore admin guide](https://databricks-solutions.github.io/starter-journey/docs/02-account-workspaces/metastore-admins/set-admin-group/) (legacy screenshots; use [current metastore documentation](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-metastore)).

![Assign metastore administrator group](https://databricks-solutions.github.io/starter-journey/img/set-admin-group/4.png)

![Review metastore admin and workspace assignment configuration](https://databricks-solutions.github.io/starter-journey/img/set-admin-group/5.png)

Verify the existing regional metastore and designated account-level admin group. Assign only intended workspaces; enable automatic assignment only if the enterprise policy calls for it.

#### Account-level workspace permissions — actual Databricks UI

![Databricks Add workspace permissions](https://learn.microsoft.com/azure/databricks/_static/images/identity/add-workspace-permissions.png)

[Source: identity best practices](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/best-practices). Select the existing synchronized account group and assign the workspace role approved for its persona. Workspace access is distinct from catalog privileges, compute permissions and Azure RBAC.

Use the account-level SCIM configuration as the proposed reference; confirm the actual existing connector scope before changing anything. Keep credentials out of documentation. Workspace admins, account admins and metastore admins are distinct roles. Use least privilege and approved group assignments; do not grant account administrator to ordinary developers.

Official references: [Identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/), [SCIM provisioning](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/), [Unity Catalog setup](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/setup-uc), [Serverless Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/serverless-private-link).

Account console > Workspaces: inspect workspace region, identity federation and metastore assignment. Security > Network connectivity configurations > Add: choose regional NCC and name; attach to same-region workspace. NCC > Private endpoint rules > Add: enter target storage resource ID and dfs/blob subresource as required. Azure storage > Networking > Private endpoint connections: approve. Verify established state and test from serverless compute. Do not confuse NCC endpoints with customer VNet endpoints.

### Lab 4 — Entra identity management, SCIM and team onboarding


#### Study first — identity, role and access layers

| Concept | Meaning / exact control examples |
|---|---|
| Entra SSO | Human authentication; not resource authorization |
| AIM / SCIM | Identity provisioning approaches; AIM on-demand synchronization where supported vs SCIM provisioning connector; assess actual account settings before enabling |
| Identity federation | Account principal assignment to workspaces, distinct from provisioning and SSO |
| User / group / service principal | Person, membership-based access, workload identity |
| Workspace assignment and entitlements | USER/ADMIN assignment as applicable and workload capabilities; review inherited entitlements |
| Azure RBAC | Azure resource-plane roles and data-plane roles where applicable; not Databricks UC privileges |
| Databricks ACL and UC grants | Resource use, job permissions and data privileges; separate checks |
| OAuth M2M / workload identity federation | Non-human authentication; use supported federated credentials or M2M, distinguish from managed identity and storage RBAC |

Study a complete joiner/mover/leaver request: group owner, approval, identity synchronization, workspace assignment, entitlement, resource permission, UC grant, effective test and offboarding. Do not test least privilege as admin.


#### Account identity federation and team access design

Identity federation is the account-to-workspace assignment model, not a second sign-in method or a directory synchronization protocol. New Azure Databricks workspaces have federation enabled and it cannot be turned off. For an older workspace, verify federation before planning migration.

```mermaid
flowchart TD
  E[Microsoft Entra ID] -->|Account SCIM: users and groups| A[Databricks account identity store]
  E -->|Enterprise SSO| U[Human users]
  C[CI/CD and scheduled workloads] -->|OAuth M2M or workload identity federation| S[Service principals]
  S --> A
  U --> A
  A -->|Account group membership| G[Account groups]
  G -->|USER assignment and explicit entitlements| D[DEV workspace]
  G -->|Approved USER assignment and entitlements| Q[QA workspace]
  G -->|Separately approved assignment| P[PROD workspace]
  A -->|Scoped admin assignment| M[Platform administrators]
  G -->|Unity Catalog grants| UC[Catalogs, schemas, tables and volumes]
  D -->|Object ACLs and compute permissions| D1[DEV jobs and compute]
  P -->|Authorized run-as principals| P1[Production jobs and compute]
  UC -->|Workspace bindings and data privileges| D
  UC -->|Workspace bindings and data privileges| Q
  UC -->|Workspace bindings and data privileges| P
```

| Identity type | Platform engineering use | Provisioning and authentication |
|---|---|---|
| User | Individually attributable interactive work | Entra identity; account SCIM provisioning and enterprise sign-in |
| Account group | Durable access assignment for teams, compute and data | Entra security group synchronized at account level; manage membership at the source |
| Service principal | Non-interactive jobs, pipelines, deployment and integrations | Register and assign approved automation identity; use OAuth M2M or supported workload identity federation, prefer short-lived credentials |
| Workspace-local group | Legacy workspace-only authorization | Inventory and migrate to account groups; not eligible for Unity Catalog grants |

**Capacity planning:** Microsoft documents a baseline account limit of 10,000 total users and service principals combined and 5,000 groups. Accounts created on or after November 17, 2025 have higher account limits of 50,000 combined identities and 10,000 groups. Each workspace has its own documented limit of 10,000 combined users and service principals and 5,000 groups. Confirm the account-specific limits before large-scale provisioning. Account-level identity management requires an eligible plan.

| Authorization checkpoint | What it controls | What it does not grant automatically |
|---|---|---|
| Entra group membership / SCIM | Account identity and membership provisioning | Workspace access, compute permissions or data access |
| Workspace assignment (USER / ADMIN) | Membership in the designated workspace; ADMIN is privileged | For ordinary users, all entitlements, data grants or compute access |
| Explicit workspace entitlements | Approved workspace, SQL or consumer access and unrestricted compute creation where authorized | Permission to every job, warehouse or data object |
| Object ACL | Access to a specific job, policy, warehouse, notebook or compute resource | Unity Catalog privileges |
| Unity Catalog RBAC / ABAC and bindings | Data privileges and additional access restrictions | Azure portal resource management or direct storage authorization |
| Azure RBAC | Azure management-plane or data-plane resource permissions according to role | Databricks account or workspace permissions |

**Lab exercise — onboard a development team from scratch**

1. In Entra, create or identify the approved enterprise development group (illustrative name: `grp-data-developers`). Assign it to the existing account SCIM enterprise application; verify direct members and successful provisioning. SCIM does not synchronize nested groups or service principals. This reference design uses account-level Entra SCIM; AIM is a separate option, not a requirement to enable a second provisioning route.
2. In Databricks Account console > User management > Groups, locate the synchronized group and confirm its membership and source. Do not make manual membership changes to an externally managed group.
3. Account console > Workspaces > selected DEV or QA workspace > Permissions > Add permissions: assign the account group as USER. Repeat only for approved workspaces; assign explicit entitlements through the applicable workspace assignment or admin settings UI.
4. Apply scoped project ACLs, approved compute policy CAN USE, and Unity Catalog DEV/QA grants. Do not grant unrestricted compute creation merely to run an approved job or attach to approved compute.
5. Keep production deployment separate: use an approved production service principal with only deployment/run-as access required, and independently approved job data permissions. Development team human access in PROD is limited to approved operational visibility without production data grants or direct storage data access. See the [team onboarding guide](development-team-onboarding.md) for development, platform administration, governance, business and support roles.
6. Test with a non-admin identity: verify DEV access, only permitted compute and data operations, and denial of unauthorized production data and administrator operations. Capture evidence without personal IDs or tokens.

**Lab exercise — mover and leaver verification**

| Event | Operator action | Evidence and acceptance test |
|---|---|---|
| Joiner | Approved Entra group membership and SCIM sync | Provisioning logs, group membership, target workspace assignment and positive/negative access tests |
| Mover | Remove obsolete group membership; add approved destination role | Reconcile effective inherited grants, direct grants and workspace access; check old data access is denied |
| Leaver | Remove assignments or disable identity through approved identity process; review active access and tokens | Verify SCIM change, revoke credentials/sessions as appropriate, test removed access, transfer ownership and ensure automation does not depend on a human principal |

**Legacy migration:** Inventory workspace-local groups, object ACLs, entitlements, ownership and group memberships. Map each legacy group to its approved account group, migrate grants using supported tooling, test as a regular user, then retire redundant legacy groups after sign-off. Do not try to migrate or delete built-in workspace system groups `users` and `admins` as ordinary team groups. Avoid broad grants to built-in groups; review inherited access before removing any legacy group or entitlement.

**Interview explanation:** “We keep Entra as the source of truth and synchronize approved groups into the Databricks account using SCIM. Identity federation lets me assign those same account groups to the required workspaces. After that I configure explicit entitlements, compute policies, object permissions and Unity Catalog privileges independently. We use service principals for unattended jobs and deployments. When someone moves teams or leaves, I validate the identity synchronization and verify effective access is removed, rather than maintaining separate users in every workspace.”

Official references: [Identity management and limits](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/), [identity best practices](https://learn.microsoft.com/en-us/azure/databricks/administration-guide/users-groups/best-practices), [account group assignments](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/manage-groups), [Entra SCIM](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad), [legacy groups](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/workspace-local-groups), [OAuth token federation](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-federation).

#### Account provisioning runbook — SCIM versus AIM

The reference platform uses Microsoft Entra ID as its authoritative directory and account-level SCIM for approved users and groups. Automatic Identity Management (AIM) is the alternative native integration; the presence of an AIM toggle or generated SCIM token does not prove that a provisioning workflow is healthy. Do not change the established mechanism absent an approved migration.

```mermaid
flowchart LR
  E[Microsoft Entra ID]
  E -->|Scheduled provisioner| S[Entra enterprise app]
  S -->|Account SCIM API and scoped token| A[Databricks account identities]
  E -->|Native integration and JIT| I[AIM]
  I --> A
  A -->|Federated assignment| D[DEV]
  A -->|Federated assignment| T[QA]
  A -->|Federated assignment| P[PROD]
```

The two paths are alternatives for steady-state identity ownership; limited coexistence during an approved AIM migration follows the vendor migration instructions.

![Official Azure Databricks account-level SCIM architecture](https://learn.microsoft.com/en-us/azure/databricks/_static/images/identity/account-level-scim-diagram-azure.png)

[Source: Azure Databricks SCIM provisioning](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/).

| Decision | Account-level Entra SCIM | Entra AIM |
|---|---|---|
| Setup | Entra provisioning application and Databricks SCIM token | Account console integration with Entra |
| Identity types | Directly scoped users and groups | Users, groups and Entra service principals |
| Nested group membership | Connector does not traverse nested groups; scope the relevant leaf groups explicitly | Supported |
| Synchronization | Entra provisioning schedule | Databricks native directory resolution and sync, with mandatory just-in-time provisioning |
| Credential lifecycle | Protect and rotate SCIM token | No separate SCIM connector token |
| Operational posture | Retain working enterprise connector; auditable group scope | Native option for a new federated estate or approved migration; review JIT, group visibility and denylist |

The Azure implementation focuses on Entra. Other cloud/IdP combinations in training material must be verified against the documentation for that cloud and provider before adoption. AIM defaults on for Azure Databricks accounts created after August 1, 2025. It requires identity-federated workspaces. Account limits are covered in the preceding identity federation section; verify connector-specific and workspace limits with the account team for larger estates.

**Lab 4A — Configure account-level Entra SCIM from scratch**

Prerequisites: Databricks Premium account, account admin, Entra Cloud Application Administrator and appropriate Entra licensing (Premium for group provisioning). Use a sandbox account or approved change window. Reuse an existing healthy account connector; do not generate a second token merely to rehearse this procedure.

| Step | Console / action | Configuration and validation |
|---|---|---|
| 1 | Databricks Account console > Security > Identity provider setup | Under Identity provider sync (SCIM), generate a token if a new connector is approved. Copy the displayed Account SCIM URL and secret securely. Use an approved account-admin service principal token owner where operationally appropriate. |
| 2 | Entra admin center > Enterprise applications | Create a gallery application using **Azure Databricks SCIM Provisioning Connector**. Give it an environment-appropriate name. |
| 3 | Enterprise app > Provisioning | Select Automatic provisioning. Set the tenant URL to the copied Account SCIM URL and the secret field to the scoped SCIM token. Test connectivity; save only when successful. |
| 4 | Enterprise app > Users and groups | Assign approved pilot users or direct-member security groups. Review provisioning scope and attribute mappings; use the enterprise-approved application assignment/sign-in settings. |
| 5 | Enterprise app > Provisioning | Start provisioning and inspect the provisioning logs, including failures, skipped objects and membership operations. Wait for the scheduled cycle rather than assuming immediate sync. |
| 6 | Databricks Account console > User management | Reconcile users and groups with the source membership and stable external IDs. Verify expected identities arrive without duplicate principals. |
| 7 | Account console > Workspaces > Permissions | Assign the synchronized pilot group to the permitted workspace; apply its explicit entitlements and object/data grants separately. Validate using a regular user rather than an admin. |

The SCIM token is scoped to the account provisioning API, not a general-purpose Databricks personal access token or Azure service principal secret. Example endpoint shape (copy actual value from console): `https://accounts.azuredatabricks.net/api/2.1/accounts/<account-id>/scim/v2/`. Do not save credentials in Git, notebook outputs, tickets or screenshots. Entra application sign-in restrictions and provisioning scope are separate from each other and from Databricks workspace assignment.

**Token rotation:** Account console > Security > Identity provider setup > SCIM > Manage; generate the replacement with the approved owner, update the Entra connector within the documented 24-hour overlap, test the new connection, observe a successful provisioning cycle and confirm the old credential expires. For compromised credentials, follow the incident procedure and escalate rather than relying on the overlap. Record owner and rotation date, not the token value.

**Lab 4B — Verify native Entra AIM**

1. Check the account's existing AIM and SCIM configuration; inventory external IDs and workspace federation. Run the readiness report before an approved migration.
2. If the change is approved, configure AIM in the account console using the controls described below. Review group visibility, the access denylist, and organizational sign-in boundaries; JIT cannot be disabled independently.
3. In a federated test workspace, search for the approved Entra group under identity management and assign the minimum required entitlement. Test direct and nested membership in controlled test groups; verify a separately approved service principal can be resolved and assigned as intended.
4. Compare account identity status, workspace assignment and effective access with the source directory. An externally discoverable principal is not automatically a workspace administrator or granted access to business datasets.

![Official Azure Databricks AIM workspace group onboarding screen](https://learn.microsoft.com/en-us/azure/databricks/_static/images/identity/seamless-onboarding-add-group-workspace.png)

[Source: Azure Databricks automatic identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/).

**Lab 4C — Retire legacy workspace-level SCIM**

| Stage | Change and exit criterion |
|---|---|
| Inventory | Identify each old workspace connector, assigned users, groups, local group ACLs, workspace federation status and existing account identity IDs. |
| Prepare | Enable identity federation on legacy workspaces as required; configure the replacement account connector with all intended principals in its scope. |
| Verify | Reconcile account identities and memberships, pilot workspace access and external IDs against the inventory. |
| Cut over | Stop the workspace-level provisioners only after account provisioning is verified. **Do not first remove their assigned users and groups**: doing so can deactivate workspace users. |
| Migrate | Move legacy local group permissions to appropriate account groups and validate entitlements, object ACLs and UC privileges. Follow the vendor migration process rather than deleting groups prematurely. |
| Close | Retire unused connector credentials after controlled validation and record sign-off. Avoid persistent duplicate provisioning ownership. |

For SCIM-to-AIM (a different migration), use the readiness report and official Entra-specific migration procedure linked below; do not reuse the workspace-level shutdown sequence blindly.

**Lab 4D — Offboarding and access removal**

| Action | Scope and consequence |
|---|---|
| Remove membership in one business group | Removes that group's inherited access when synchronized; account presence and other access paths may remain. |
| Remove workspace assignment | Removes that workspace membership (check inherited alternatives); does not delete the account user. |
| Remove user from account-level SCIM application | Provisioner deactivates the identity across the account and workspaces; verify other in-scope memberships if removing an entire group. |
| Deactivate account user | Blocks authentication while preserving principal permissions and owned resources. Existing tokens remain stored but unusable while inactive; explicitly revoke them to prevent reuse after reactivation. Owned compute may keep running and scheduled jobs may fail. |
| Delete account user | Removes access across workspaces; can stop compute, break jobs and invalidate libraries or owner-credential dashboards. Re-adding within 90 days can restore previous permissions under the current Azure Databricks documented behavior, so deletion is not a guaranteed permanent grant purge. |

Run the leaver workflow in a non-production test group first. For a real leaver, coordinate with IAM to block the identity using the sanctioned process, confirm provisioning convergence and effective access denial, revoke personal tokens, inspect active compute and scheduled workloads, transfer job/query/dashboard and data ownership, replace human run-as identities with approved service principals, review direct Azure roles and shared credential exposure, and remove source connector scope where required before any account deletion. Permanent deletion requires approval and a completed dependency review; otherwise the provisioner may recreate the user. Preserve audit evidence in the restricted operational store.

| Evidence checkpoint | Pass criterion |
|---|---|
| Entra provisioning logs | Expected object and membership operations succeeded |
| Account identity and workspace assignment | Correct group/source/status, no unintended workspace entitlement |
| Effective access tests | Pilot can access approved DEV/QA assets; no unauthorized PROD data or admin access |
| Leaver test | Removed identity cannot authenticate or use old credentials; workload continuity verified |
| Audit and change record | Actor, time, approval, validation and remediation documented; no credentials or personal data exported to this repository |

Official references: [Entra account SCIM setup](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad), [SCIM token rotation and legacy connector migration](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/), [Entra AIM](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/), [User deactivation and deletion](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/users). These are lab procedures and expected evidence, not results of a live deployment.

#### Authentication and credential governance — Entra SSO, OAuth and PATs

Provisioning establishes identity; authentication proves its identity; authorization controls what that principal can do. In this Azure reference design, Microsoft Entra ID provides interactive login for the account console and workspaces by default. Do not transplant the standalone Databricks password, email OTP, SAML setup or break-glass instructions from another cloud into Azure. Check the account's displayed authentication settings and use the enterprise Entra recovery process. [Azure authentication and access control](https://learn.microsoft.com/en-us/azure/databricks/security/auth/).

```mermaid
flowchart TD
 H[Developer or analyst] -->|Entra SSO and Conditional Access| UI[Databricks workspace UI]
 H -->|Interactive browser authorization| U[OAuth U2M]
 P[CI/CD workload] -->|Trusted issuer JWT| F[Databricks federation policy]
 F -->|Token exchange| M[Short-lived OAuth token]
 S[Approved integration service principal] -->|Client credentials if federation unavailable| M
 U --> API[Workspace or account API]
 M --> API
 UI --> AUTH[Workspace assignment, entitlements and ACLs]
 API --> AUTH
 AUTH --> UC[Unity Catalog privileges and bindings]
 L[Legacy PAT exception] -->|Workspace-scoped authentication| API
```

| Scenario | Authentication choice | Permission controls |
|---|---|---|
| Data engineer using browser | Entra SSO, Conditional Access and MFA | Workspace group assignment, entitlements, job and compute ACLs, UC grants |
| Engineer running CLI interactively | Databricks OAuth U2M | Same user permissions; no shared PAT |
| GitHub Actions deployment | Databricks workload identity federation | Dedicated environment-specific deployment SP and federation policy |
| Azure DevOps deployment | Azure Resource Manager service connection with Entra workload identity federation | Scoped Entra application identity and Databricks workspace assignment; approve PROD independently |
| Azure-hosted automation | Supported Azure managed identity authentication | Register/assign identity and scope Databricks permissions; distinct from Access Connector identity for storage |
| External application without federation support | Databricks OAuth M2M, scoped secret where supported | Restricted application principal and credential inventory |
| Legacy integration | Time-limited PAT exception only where necessary | Workspace token permissions, approved scopes and revocation plan |

**Lab 4E — Interactive SSO, Conditional Access and emergency access**

1. Confirm Azure Databricks sign-in using the organization's Entra tenant and the account identity from Lab 4A. Entra login and SCIM synchronization are separate processes.
2. IAM team: in Entra admin center > Protection > Conditional Access > Policies, inspect or propose the applicable policy for Databricks sign-in. Confirm target resources, pilot groups, licensed capabilities, required MFA/authentication strength, managed device or approved network conditions. Test in report-only mode and review Entra sign-in logs before enforcement.
3. Validate from an authorized corporate client; for a private workspace, confirm its front-end Private Link and DNS path independently. Authentication does not make an unreachable private workspace reachable.
4. Maintain approved cloud emergency-access accounts with independent phishing-resistant authentication, secure custody and monitored use. Coordinate Entra emergency-access policy exceptions with IAM; test the recovery path periodically. Ensure the intended Databricks recovery authority and network path are also available. Do not assume Entra recovery bypasses an Azure Databricks network restriction or a full identity provider outage.
5. Test a permitted ordinary user, denied access, and an emergency-access exercise under change control. Save redacted sign-in and audit evidence.

Official guidance: [Azure Databricks security baseline](https://learn.microsoft.com/en-us/security/benchmark/azure/baselines/azure-databricks-security-baseline), [Conditional Access MFA policy](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-mfa-strength), [Entra emergency access](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

**Lab 4F — OAuth U2M and M2M**

| Method | Implementation |
|---|---|
| U2M | Use the Databricks CLI browser login and named profile; the CLI/SDK handles short-lived access token refresh. Do not copy token caches or use personal profiles for unattended automation. |
| M2M | Create or identify the approved service principal in the account, assign it to the target workspace, grant only required resource permissions, and use OAuth client credentials. Databricks OAuth secrets are not the same as Entra app registration client secrets or SCIM tokens. |
| Token endpoint | Workspace: workspace URL + `/oidc/v1/token`; account: account host + `/oidc/accounts/<account-id>/v1/token`. Use unified authentication rather than manually storing bearer tokens. |
| Lifetime | OAuth access tokens generally last one hour; client secret expiry is a separate setting. Up to five Databricks OAuth secrets per service principal support planned rotation. |

Example U2M smoke test (replace workspace hostname):

```bash
databricks auth login --host https://adb-<workspace-id>.<deployment-id>.azuredatabricks.net --profile dev
databricks current-user me --profile dev
```

M2M fallback: Account console > User management > Service principals > selected principal > Credentials & secrets (or Workspace Settings > Identity and access > Service principals > Manage > Secrets). Generate a short-lived secret using the approved API scopes when available. Store securely in the deployment secret store, not this repository. Configure `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` and `DATABRICKS_AUTH_TYPE=oauth-m2m` for a workspace client. For account operations use account host and `DATABRICKS_ACCOUNT_ID`. Verify the expected service principal with a harmless identity call and test a permitted and prohibited operation.

Rotation: provision new secret, distribute securely, validate each consumer, revoke previous secret, record expiry and accountable owner. OAuth-secret expiry monitoring needs its own alerting; PAT expiry notifications do not cover those secrets.

Official guidance: [OAuth U2M](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-u2m), [OAuth M2M and scoped secrets](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-m2m).

**Lab 4G — Secretless workload identity federation**

```mermaid
sequenceDiagram
 participant CI as Protected CI environment
 participant IDP as Trusted OIDC issuer
 participant DB as Databricks token endpoint
 participant API as Databricks API
 CI->>IDP: Request workload JWT
 IDP-->>CI: Signed short-lived JWT
 CI->>DB: Exchange JWT, target service principal
 DB->>DB: Verify issuer, signature, audience, subject and policy
 DB-->>CI: Short-lived Databricks OAuth token
 CI->>API: Request as deployment principal
 API-->>CI: Authorized response
```

For workload-specific federation, an account admin binds a policy to the deployment service principal. An account-wide policy instead trusts an issuer for broader identity mappings; do not use it as a substitute for tightly bounded environment-specific automation. See [federation policy configuration](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-federation-policy).

GitHub Actions implementation:

- Create separate development and production deployment principals, grant workspace memberships and required bundle deployment permissions, and configure protected GitHub environments and approvals.
- Account console > User management > Service principals > selected service principal > Federation policies (use supported CLI if needed). Configure issuer `https://token.actions.githubusercontent.com`, approved audience (Databricks account ID is recommended for this provider) and exact subject for the protected environment. Verify the actual subject format: newer or renamed/transferred GitHub repositories may include numeric repository and organization identifiers. Do not configure broad wildcard repository trust.
- Example account-admin CLI command using a reviewed local JSON policy file: `databricks account service-principal-federation-policy create <numeric-service-principal-id> --json @federation-policy.json --profile account-admin`. The policy JSON contains `oidc_policy` with `issuer`, `audiences`, and `subject`. Use the numeric principal ID in the policy API, application/client ID in the workload.
- For an authentication test, use an approved pinned CLI installation, then run the following workflow fragment (environment and repository variables must already exist):

```yaml
permissions:
  id-token: write
  contents: read
jobs:
  validate-identity:
    runs-on: ubuntu-latest # use an approved private-network runner for private workspaces
    environment: dev
    env:
      DATABRICKS_AUTH_TYPE: github-oidc
      DATABRICKS_HOST: ${{ vars.DATABRICKS_HOST }}
      DATABRICKS_CLIENT_ID: ${{ vars.DATABRICKS_CLIENT_ID }}
    steps:
      # Install the organization-approved pinned Databricks CLI first.
      - name: Verify workload identity
        run: databricks current-user me
```

For Azure DevOps, configure a workload-identity-federated Azure Resource Manager service connection under Project settings > Service connections. Authorize the specific pipeline, assign the associated Entra service principal in Databricks and use `AzureCLI@2` with the preconfigured service connection. Run Databricks CLI within that task using the authenticated Azure CLI session. This is an Entra-based authentication route, not necessarily the same Databricks federation policy used for GitHub. A self-hosted Azure runner may use a supported managed identity instead.

Verify network reachability, environment separation, exact issuer/audience/subject, expected principal ID, least-privilege deployment access, production approvals and rejection of an unauthorized branch/environment. Do not print OIDC JWTs or access tokens in build logs. WIF replaces stored secrets, not access control or network security.

Official guidance: [GitHub Actions federation](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/provider-github), [Azure DevOps authentication](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/auth-with-azure-devops), [Azure managed identity authentication](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/azure-mi-auth).

**Lab 4H — PAT governance and credential lifecycle**

| Control | Platform administration activity |
|---|---|
| Account token inventory | Account console > Security > Token report. Filter by workspace, owner, expiration and last usage, including inactive identities and tokens with no expiry; export to a restricted operational location when necessary. |
| Restrict token creation and use | Workspace token permissions, controlled exception groups and narrowly scoped tokens where supported. Remove broad permissions after testing affected integrations. |
| Enforce shorter lifetime | Workspace configuration key `maxTokenLifetimeDays` applies to new PATs. A 30-day exception maximum is an illustrative local standard, not a universal vendor requirement. Existing credentials require separate review. |
| Disable legacy authentication | Workspace Settings > Advanced > Personal Access Tokens. Pilot before production; confirm Partner Connect and external integrations are compatible. Disabling PATs blocks use but does not delete them: unexpired tokens can become usable again if re-enabled. |
| Revoke | Account token report or workspace token management API. Revoke stale, leaked or departed-user credentials immediately according to incident/termination procedures; Databricks automatically revokes PATs unused for at least 90 days. |
| Expiry alerts | PAT email notifications approximate seven days before expiry; used SP PATs with lifetime over seven days generate admin notifications. Separately track OAuth secret expiry. |

Example desired workspace configuration (illustrative, apply only after checking integrations):

```hcl
resource "databricks_workspace_conf" "pat_guardrails" {
  custom_config = {
    maxTokenLifetimeDays = "30"
    enableTokens         = "false"
  }
}
```

If an approved integration still requires PATs, keep `enableTokens` enabled in that workspace and use narrowly scoped token permissions and lifetime controls rather than falsely declaring migration complete. Review actual plan, change impact and current provider support.

**December 2026 credential lifecycle change:** The announced new default for new PATs and Databricks service principal OAuth secrets without explicit lifetimes is 14 days: effective for accounts created on or after December 17, 2026, and for existing accounts from March 15, 2027. The new 365-day maximum takes effect for all accounts on March 15, 2027. Existing issued credentials retain their original expiry; over-limit PAT requests are shortened, whereas over-limit OAuth-secret requests fail. Review pipelines and Terraform that omit lifetimes or assume a two-year maximum. Confirm tenant-specific rollout before modifying production. [Official upcoming changes](https://learn.microsoft.com/en-us/azure/databricks/release-notes/whats-coming).

| Troubleshooting symptom | Check first |
|---|---|
| User exists but cannot sign in | Entra account status, Conditional Access result, network/DNS, account activation |
| Login succeeds but workspace is unavailable | Target workspace assignment, explicit entitlements, ingress restrictions |
| CLI/API 401 | Host, auth type, token expiry/issuer/audience, credential status |
| CLI/API 403 | Principal assignment, object ACL, API scope, UC grants and applicable ingress policy |
| Production pipeline fails after rotation | Correct environment secret reference, expiration, role and network access; never emit secret values in diagnostics |
| WIF rejects pipeline | Exact subject, issuer, audience, protected environment and SP-bound federation policy |

Official references: [PAT governance and token report](https://learn.microsoft.com/en-us/azure/databricks/admin/access-control/tokens), [token permissions](https://learn.microsoft.com/en-us/azure/databricks/security/auth/api-access-permissions), [legacy token scopes](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/pat).

**Evidence pack:** record approved SSO/Conditional Access decisions, redacted sign-in log, expected CLI identity, deployment and denied-access test, token inventory counts and exception owners, rotation test and audit events. No actual credentials or company-specific identifiers belong in this repository. These are implementation procedures, not claims of a completed live deployment. Official pages linked here provide the source instructions; exact authentication/token-report portal screenshots were not verified in the retrieved documentation.

#### Account console — Automatic Identity Management (AIM)

Navigation: Account console > Security > Identity provider setup > Identity management.

| Setting | Configuration decision / check |
|---|---|
| Enable Automatic Identity Management | Inspect the current toggle; use the approved Entra-backed identity model. AIM uses Microsoft Graph and just-in-time provisioning. |
| Control which groups are visible in Databricks | Review Manage filters. No filters means all groups are discoverable; filters are not a user sign-in restriction or a substitute for workspace permissions. |
| Deny automatic access for specific identities | Review Manage identities. The account-wide denylist can block selected users, groups and service principals, including transitive group members. Approve any changes and test impact. |
| AIM readiness report | Run as account admin and investigate identity external-ID mismatches, group membership drift and non-federated workspaces before migration or cutover. |
| Identity provider sync (SCIM) | Check whether a token exists, then independently verify the Entra enterprise application's provisioning status, scope, recent successful synchronization and provisioning logs. A generated token alone does not establish that synchronization is running. |

AIM and account-level SCIM can run in parallel during a planned migration. SCIM continues to manage its original identities while the team validates AIM. Do not disable an existing connector or revoke a token merely because AIM is enabled. Reconcile external IDs against Entra object IDs, assess nested group membership and service principals, update name-based automation to use stable identifiers, and test workspace access, Unity Catalog grants, job run-as and group removal. Follow the official SCIM retirement sequence after approval; stale SCIM-origin memberships may need separately approved cleanup. Account identity provisioning is separate from workspace entitlement and data authorization.

Official documentation: [AIM overview](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/), [group visibility filters](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/group-visibility-filters), [account access denylist](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/account-access-denylist), [readiness report](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/readiness-report), [SCIM-to-AIM migration](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management/migrate-to-aim).



**Verified documentation checkpoint:** [Account-level SCIM setup](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad) requires an account admin and Entra Cloud Application Administrator. SCIM does not synchronize nested groups or service principals; automatic identity management is a separate option and defaults on for accounts created after August 1, 2025. Do not change an existing identity architecture without approval. The official SCIM article contains no configuration screenshots in its retrieved content.


#### Official identity provisioning walkthrough

[Microsoft Learn: Configure SCIM provisioning](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad). Account console > Security > Identity provider setup > generate SCIM token. In Entra Enterprise applications, add the Azure Databricks SCIM Provisioning Connector, configure automatic provisioning with the account URL and secret token, test connection, scope approved identities and verify provisioning logs. Never publish the token. AIM is another supported provisioning mechanism that can coexist with SCIM during an approved migration; verify the existing identity model before changing it. A generic Entra provisioning screen is included below; a Databricks-specific SCIM form remains unverified.



[Open full-size configuration panels](../diagrams/databricks-workspace-admin-mockups.svg). Illustrative mock-ups, not live screenshots. Labs 4–6 share these panels; navigation labels may vary.

| Task | Configuration | Validation |
|---|---|---|
| Entitlements | Workspace Settings > Identity and access > Groups > manage entitlements; enable approved workspace/SQL access and restrict unrestricted compute creation | Review explicit and inherited entitlements, including migrated users-clone group where present; test as ordinary developer |
| Compute policy | Compute > Policies > create or edit > Permissions; grant CAN USE to approved account groups | Attempt compliant and prohibited configurations |
| Shared all-purpose compute | Compute > Create compute; select approved policy, Standard access mode and worker limits | Verify access isolation and auto-termination |
| Job compute | Jobs & Pipelines > job > edit compute and Run as; use approved job policy and service principal | Test execution identity, data grants and support permissions independently |
| Unity Catalog RBAC | Catalog Explorer > catalog/schema/table > Permissions > Grant; use account groups and least privilege | Verify USE CATALOG, USE SCHEMA and object privileges; test denied PROD data access |
| ABAC | Define governed tag and assignment rights; classify columns; create compatible masking/filter UDF; configure policy at approved scope | Test tagged and untagged objects, included and excluded principals; confirm base grants and supported compute |
| Serverless usage | Workspace Settings > Compute > Serverless usage policies > Manage; create cost tags and assign approved principals | Confirm attribution in system.billing.usage; budgets and alerts are separate, not hard caps |
| SQL warehouses | SQL Warehouses > create/edit > permissions; configure size and auto-stop, grant CAN USE | Test authorized analyst access and denied unauthorized access |

Do not confuse workspace entitlements, compute ACLs, job run-as permissions and Unity Catalog privileges. They are independent controls. Support operators should receive only the job permissions required for their duties; job output and logs may contain sensitive information. Use the existing team onboarding matrix for DEV/QA/PROD and preserve production data isolation.

Official references: [Compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies), [ABAC](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac/), [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies).

#### Entra application provisioning — official portal screens

![Microsoft Entra enterprise applications gallery](https://learn.microsoft.com/en-us/entra/identity/users/media/domains-manage/enterprise-apps.png)

[Source: enterprise application group assignment](https://learn.microsoft.com/en-us/entra/identity/users/groups-saasapps). Locate the approved Databricks SCIM enterprise application. Assign approved groups under Users and groups.

![Microsoft Entra provisioning credentials example](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/media/plan-auto-user-provisioning/userprovisioning-admincredentials.png)

[Source: automatic provisioning planning](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/plan-auto-user-provisioning). This is a generic Entra provisioning screen, not the Databricks-specific connector. Use the Databricks Account SCIM URL and token instead of the sample credentials; test connectivity, scope approved assignments, verify attribute mappings and provisioning logs.

Use Microsoft Entra ID with SCIM as the reference provisioning mechanism; confirm whether existing connector is account-level before changing it. Entra admin center > Enterprise applications > approved Databricks SCIM application > Provisioning: configure approved SCIM endpoint and credential, test connection, scope to assigned users/groups, start provisioning and review logs. Users and groups > Add assignment: select approved groups. Protect and rotate provisioning credentials; allow parallel AIM and SCIM only under a validated migration plan. Account console > User management: verify synchronized identities; Workspaces > selected workspace > Permissions: assign approved account groups as users or admins. Workspace Settings > Identity and access: verify entitlements. SSO is authentication, SCIM is provisioning, workspace assignment is authorization.

#### Explicit workspace entitlements — current official UI

![Add workspace principal and explicit entitlements](https://learn.microsoft.com/en-us/azure/databricks/_static/images/security/system-groups/migration-flow-1-add-user-dialog.png)

[Microsoft Learn: workspace entitlement control](https://learn.microsoft.com/en-us/azure/databricks/security/auth/system-group-entitlements-migration). The new entitlement behavior was enforced September 14, 2026 for commercial Azure Databricks workspaces. Built-in users and admins groups have locked entitlements. The users group no longer automatically grants authoring and SQL access. During group workspace assignment, explicitly choose the required access level.

| Persona | Typical access entitlement (subject to approval) | Extra permissions |
|---|---|---|
| DEV/QA engineer | Workspace access, SQL access only if needed | Project ACL, compute policy CAN USE, approved UC grants |
| BU analyst | Databricks SQL access | Approved warehouse CAN USE and UC query privileges |
| Report consumer | Consumer access only where supported | Approved shared dashboard or app |
| Support | Only access needed for approved monitoring | Narrow object ACL; no unrestricted compute |
| Workspace admin | Admin role; inherent privileged access | Separate approval and periodic review |
| Service principal | Explicitly approved workload requirements | Job run-as, scoped compute, data and deployment permissions |

![Workspace entitlement migration verification setting](https://learn.microsoft.com/en-us/azure/databricks/_static/images/security/system-groups/migration-flow-5-setting-new.png)

Inspect Settings > Advanced > Access control and Settings > Identity and access > Groups. In an existing migrated workspace, check the users-clone group before making changes: it may preserve legacy entitlements. Never delete it blindly. Terraform/API workspace assignments must explicitly specify required entitlements; do not update locked built-in group entitlements. Preserve migrated groups when coordinating SCIM.

#### Entitlement governance and delegated administration

**Lab 4I — Assign explicit entitlements and validate effective access**

Entitlements are per-workspace capabilities. They are separate from account membership, workspace assignment, Azure RBAC, object permission levels and data privileges. Use approved account groups synchronized from Entra through the account SCIM connector, and select only the capabilities required by the group in each workspace.

```mermaid
flowchart TD
 E[Entra security groups] -->|SCIM| A[Databricks account groups]
 A -->|DEV, QA or PROD assignment| W[Workspace membership]
 W --> X[Explicit workspace entitlements]
 X --> P[Compute policy and warehouse permissions]
 X --> O[Notebooks, jobs and dashboard ACLs]
 P --> U[Unity Catalog grants and ABAC]
 O --> U
 Q[Azure resource and storage RBAC] -. Independent control .-> U
```

| Entitlement | API value | Purpose / control |
|---|---|---|
| Workspace access | `workspace-access` | Authoring workspace features; object ACLs and compute permissions still apply. |
| Databricks SQL access | `databricks-sql-access` | SQL authoring experience; requires approved warehouse ACL and data permissions for queries. |
| Consumer access | `workspace-consume` | Consumption experience for permitted shared artifacts. Grant this alone for consumer-only users; validate shared data credentials and supported consumption operations. |
| Allow unrestricted cluster creation | `allow-cluster-create` | Bypasses the requirement to use a constrained compute policy. Avoid for ordinary users. |
| Allow pool creation | `allow-instance-pool-create` | Provision pools, a cost-sensitive platform function. Pool attachment/use is a separate ACL. |

Workspace admins have inherent authoring, unrestricted cluster and pool creation privileges. The system admin group's entitlements are locked; an admin can manage entitlements. Compute policies do not by themselves constrain a privileged administrator.

The following example supplements the [enterprise team access model](development-team-onboarding.md#21-enterprise-team-and-persona-access-model). All names are illustrative; assign in the approved environment only.

| Persona | Workspace | SQL | Consumer-only | Unrestricted cluster | Pool creation | Additional controls |
|---|---|---|---|---|---|---|
| DEV/QA engineer | Yes | If required | No | No | No | Approved standard compute policy CAN USE, project ACLs, nonprod UC grants |
| BU analyst | No unless authoring notebooks required | Yes | No | No | No | Approved SQL warehouse CAN USE; approved UC consumption views |
| BU report consumer | No | No | Yes | No | No | Shared dashboard or app permissions; validate viewer and shared credential design |
| Production observer / L1 support | Only if needed | Only if needed | If shared reporting sufficient | No | No | Sanitized status and monitoring, no direct PROD data |
| L2 operations | If needed | If needed | No | No | No | Job CAN VIEW; CAN MANAGE RUN only on approved recovery workloads |
| Governance / data steward | If needed | If needed | No | No | No | Governed-tag and catalog privileges per responsibility, no routine data reads |
| FinOps / security audit | If needed | If reporting requires SQL | If shared reporting sufficient | No | No | Scoped cost and audit reports; account billing role only if approved |
| Workspace administrator | Inherent | Admin capability | Not consumer-only | Inherent | Inherent | Environment-specific privileged access, review and auditing |
| Deployment / run-as SP | As workload requires | If workload requires SQL | No | No | No | Scoped automation and data grants; separate identities for deployment/runtime |

Portal steps:

1. Ensure the intended Entra group is synchronized into the account. Account console > Workspaces > selected workspace > Permissions > Add permissions: choose the account group and set approved entitlements explicitly. Do not grant Admin access to ordinary groups.
2. Workspace Settings > Identity and access > Groups > Manage > selected group: inspect the entitlement toggles. Repeat for a sample user to detect inherited access. A selected but disabled toggle indicates inheritance; change the source group/entitlement or membership after checking other members and grants.
3. Grant only the required compute policy, instance-pool ACL, SQL warehouse or job permissions, and separately grant Unity Catalog privileges. A SQL access entitlement does not imply access to a warehouse or table.
4. Use the official assignment screen and verification screenshots in the preceding section. Test an ordinary engineer, analyst, consumer and support principal separately. Check denied access and inherited grants rather than testing only with an administrator.

**Infrastructure as code:** Azure Databricks recommends IAM v2 workspace assignment resources that explicitly include entitlements at assignment. Example for an existing account-synchronized DEV group, using a compatible, pinned provider and the configured account provider:

```hcl
resource "databricks_account_iam_workspace_assignment_v2" "dev_engineers" {
  provider     = databricks.account
  workspace_id = var.dev_workspace_id
  principal_id = var.dev_engineer_group_id
  entitlements = ["WORKSPACE_ACCESS"]
}
```

The workspace-scoped alternative is `databricks_workspace_iam_workspace_assignment_v2`. Validate the supported entitlement enums and provider version, import existing assignments before management, and review the plan. Do not manage the same assignment or entitlement in two Terraform resources; deleting an assignment resource can remove direct workspace access. Do not use legacy examples that attach entitlements to the locked `users` group. For compatibility, assignments made without entitlements through some legacy API/Terraform paths can still receive old built-in defaults: test that consumer-only access remains consumer-only.

Official sources: [Manage entitlements and API values](https://learn.microsoft.com/en-us/azure/databricks/security/auth/entitlements), [consumer access](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/consumers/), [account IAM v2 Terraform](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/account_iam_workspace_assignment_v2), [workspace IAM v2 Terraform](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/workspace_iam_workspace_assignment_v2).

**Lab 4J — Audit the 2026 entitlement migration and retire the clone safely**

| Date | Commercial Azure Databricks rollout |
|---|---|
| June 15, 2026 | Workspace opt-in available |
| July 27, 2026 | Default migration for undecided workspaces |
| September 14, 2026 | Explicit entitlement behavior enforced; opt-out removed |

As of December 24, 2026, this is a completed commercial rollout, not a future migration deadline. Azure Government workspaces are excluded from this change. In migrated workspaces, the `users` group has no entitlements; the `admins` group retains locked admin entitlements. A local group with default name `users-clone-<TIMESTAMP>` preserves old access. It contains the directly assigned users, SPs and account groups; nested members may be covered through those account groups without appearing individually in the clone.

```mermaid
flowchart LR
 A[Old users group defaults] -->|Automatic migration| B[Workspace-local clone]
 B --> C[Inventory direct members and inherited entitlements]
 C --> D[Approved account groups with explicit entitlements]
 D --> E[Positive and negative access tests]
 E -->|Approved staged removal| F[Retire redundant clone]
 E -->|Failed test| B
```

| Step | Operator activity | Acceptance criteria |
|---|---|---|
| 1 | Settings > Advanced > Access control | Confirm current entitlement mode using the official screenshot above. |
| 2 | Settings > Identity and access > Groups | Inventory clone name, ID, entitlements and direct members; check renamed groups, nested membership, object ACLs and any automation dependencies. |
| 3 | Compare group assignment and actual effective access | Identify engineers, BI users, consumers, support and outdated access, with roles approved by the relevant owners. |
| 4 | Apply explicit account-group entitlements | Ensure every legitimate principal has the intended access independently of clone; avoid copying historical excessive rights. |
| 5 | Test a controlled pilot | Engineer can use approved compute; consumer cannot author; BI can query only approved data; old unauthorized grants are denied. Validate service principal jobs. |
| 6 | Remove redundant clone memberships/entitlements in batches | Re-test effective permissions, including other group paths; retain rollback membership and entitlements inventory. |
| 7 | Retire clone only after review | Confirm no needed ACLs, permissions or provisioning dependencies, secure sign-off and check drift after SCIM and IaC cycles. |

Coordinate with IAM: if workspace-level provisioning or another sync removes unrecognized local groups, preserve the clone until its dependencies are removed. Do not blindly remove the clone or delete the built-in system groups. See [official migration and clone behavior](https://learn.microsoft.com/en-us/azure/databricks/security/auth/system-group-entitlements-migration).

**Lab 4K — Service principal Manager versus User: production separation of duties**

```mermaid
flowchart TD
 AA[Account admin] -->|Grant Manager role| PM[Privileged platform identity admin]
 AA -->|Grant User role on specific SP| DP[Production deployment SP]
 PM -->|Manage role assignments| R[Production runtime SP]
 DP -->|Set approved Run as| J[Production job]
 J -->|Runs as runtime SP| R
 R -->|Minimum UC privileges| X[Approved production datasets]
 S[Support operator] -->|Approved job ACL only| J
```

| Role | Scope and responsibility |
|---|---|
| Service Principal Manager | Account-level role on a particular SP; administer its role grants. Creator normally receives it automatically; account admins have it across the account. |
| Service Principal User | Separate role on the SP enabling approved job run-as usage. Does not inherently grant broad Azure roles or Databricks workspace admin rights. |

Manager does not automatically inherit User. However, a Manager can manage the SP's roles, including granting themselves User: do not treat the two roles as an immutable separation of duties. Limit managers, require independent review of privileged grant changes, audit the role assignments, and use protected production deployment environments.

Implementation:

1. Account console > User management > Service principals. Register or locate separate development/production deployment and runtime principals. The SCIM connector does not synchronize Entra SPs; onboard those through the approved independent process.
2. Choose the production runtime SP > Permissions > Grant access. Assign Manager to the narrowly authorized platform identity role and User to the production deployment principal that must set job Run as. Do not grant User to system `users`, all engineers, or general support teams.
3. Assign the runtime SP to the intended workspace, grant explicitly required entitlements, approved compute and job permissions, plus narrow UC runtime rights. Assign the deployment SP only the job deployment permissions, entitlements and other privileges it requires. Do not share personal credentials.
4. In Jobs & Pipelines > selected job > settings > Run as, choose the approved runtime SP as an authorized deployer. Start the approved test run in nonproduction with an equivalent pattern; validate the recorded job run identity and data privileges.
5. Verify a manager without a separate User grant cannot simply select the SP as Run as; demonstrate the approved deployer can; verify an unrelated engineer cannot select it. A support operator approved to trigger an existing job can cause its configured Run as identity to operate, so restrict CAN MANAGE RUN to approved jobs and protect job parameters.

Sources: [Service principal roles and portal steps](https://learn.microsoft.com/en-us/azure/databricks/security/auth/access-control/service-principal-acl), [service principal management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/service-principals).

**Lab 4L — Restrict workspace admins and reduce standing privilege**

`RestrictWorkspaceAdmins` is administered by account admins. Current Azure documentation exposes three independent workspace fields: `status` (ownership/run-as restriction), `disable_gov_tag_creation` and `disable_domain_creation`. Account-wide configuration is also documented; it supersedes workspace values as a whole when any restriction is enabled. Check availability for the account and avoid competing account/workspace-level automation.

| Action | Expected restriction under RESTRICT_TOKENS_AND_JOB_RUN_AS |
|---|---|
| Reassign job, query or legacy alert ownership | Workspace admin can assign ownership to themselves, not arbitrary principals through this permission. |
| Change job Run as | Workspace admin can choose themselves or an SP on which they hold User. |
| Credential issuance | Restrict and test SP on-behalf-of token operations under current account rules and token policy; do not rely on this setting alone to prevent privilege escalation. |
| Create governed tags | Independently restrict with `disable_gov_tag_creation` when governance owns classification, subject to explicitly delegated CREATE permission. |
| Create domains | Independently restrict with `disable_domain_creation` when supported and approved. |

Workspace-level sandbox example: account admin who is a member of the target workspace, using a correctly authenticated workspace CLI profile:

```bash
databricks settings restrict-workspace-admins get --profile dev-admin
```

Inspect the current effective values and ETag. With approval, update only the status using the returned ETag:

```bash
databricks settings restrict-workspace-admins update --profile dev-admin --json '{
  "setting": {
    "setting_name": "default",
    "restrict_workspace_admins": {
      "status": "RESTRICT_TOKENS_AND_JOB_RUN_AS"
    },
    "etag": "<etag-from-get>"
  },
  "allow_missing": true,
  "field_mask": "restrict_workspace_admins.status"
}'
```

Re-read to validate. Account-wide equivalent begins with `databricks account settings-v2 get-public-account-setting restrict_workspace_admins`; a patch replaces all three fields, so preserve their existing intended values and review all workspace impacts. Disable conflicting workspace-level Terraform management without destroying intended settings before enforcing the account override.

Optional privileged-access pilot: Databricks assumable RBAC roles (where enabled) allow an empty account group to act as a workspace admin role. Grant the approved support eligibility group Assume on the empty role, assign that role to the workspace/admins group, test role switching and remove redundant standing admin assignments only after successful validation. Do not make the support team direct members of the admin role group. Role assumption replaces active permissions for the role session; it does not by itself provide approval or automatic time-bound elevation. Maintain the independent enterprise approval, auditing and emergency recovery process. See [official role administration tutorial](https://learn.microsoft.com/en-us/azure/databricks/security/auth/rbac/use-role-for-admin-tasks).

Official source: [Restrict workspace admins](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace-settings/restrict-workspace-admins).

**Evidence pack for module 3.4**

| Test | Expected result |
|---|---|
| New ordinary developer | Use permitted cluster policy, cannot create unrestricted cluster or pool |
| Analyst / report consumer | Analyst can use approved SQL warehouse; consumer-only user cannot author notebooks or queries |
| Migrated clone pilot | Required access preserved after removing obsolete entitlement source; over-entitled access eliminated |
| Production deployer | Set approved Run as and deploy approved job, not unrelated runtime identities |
| Workspace admin restrictions | Rejected ownership/run-as changes beyond allowed scope; governance/domain controls tested where applicable |
| Privilege review | No broad Service Principal User assignments, no unnecessary standing admin, documented exceptions |
| Audit | Capture group and principal IDs securely, before/after permissions, actor and timestamps, denied requests and rollback results; use approved audit reporting |

These are proposed and testable reference procedures, not live environment results. The official entitlement screenshots are included immediately above; exact SP-role and admin-restriction portal screenshots have not been verified in the retrieved pages.

#### SCIM reconciliation evidence

![Entra provisioning log download options](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/media/howto-download-logs/provisioning-logs-download-options.png)

[Source: Entra provisioning logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/howto-download-logs). Verify approved group sync, inspect failure/skipped entries, reconcile source membership and Databricks account assignment, then validate a removal. Treat log exports as restricted evidence.

Use the [team onboarding guide](development-team-onboarding.md) for development, admin, governance, business, support and deployment personas. DEV/QA approved data access; PROD development group has no direct data grants or storage data-plane roles, and deployments run through separately authorized identities. Azure resource Reader does not imply data access. For ADF assign scoped Azure roles; distinguish authoring, monitoring, deployment and runtime managed identity permissions. Validate inherited roles and group memberships, including indirect access.

### Lab 5 — Access Connector and Unity Catalog


#### Study first — storage and data governance

| Component | Purpose |
|---|---|
| Azure Access Connector / managed identity | Azure identity for approved UC storage access; distinct from human SSO |
| Storage RBAC and ADLS private path | Cloud authorization and network connectivity; both independent of UC permission |
| Metastore, catalog, schema, table/view/volume | Governance hierarchy, environment boundaries and data assets |
| Storage credential / external location | Credential references authorized cloud identity; location maps a cloud path to a credential |
| Managed vs external data | UC manages managed data lifecycle; external data remains at externally managed location |
| USE CATALOG, USE SCHEMA, SELECT, MODIFY | Navigate parent objects, read or write authorized data; grant only necessary privileges |
| Workspace binding | Limits which workspaces can access bound objects; does not grant data permission |
| Governed tag, UDF, ABAC policy | Classification, filtering/masking logic, dynamic policy scope/subjects; distinct from ordinary RBAC |

Read the [Lab 5A study section](databricks-unity-catalog-rbac-lab.md#0-study-first--unity-catalog-authorization) before the hands-on synthetic authorization test. Know which owner can grant each permission and compare the allowed and denied ordinary personas.


**Databricks administration track — [Lab 5A: Unity Catalog RBAC hands-on](databricks-unity-catalog-rbac-lab.md).** Practice on an existing AWS serverless workspace using synthetic finance data, group grants, admin/non-admin verification, revocation and audit evidence. No Azure storage or network deployment is needed. Includes a cloud and compute architecture nuance section for the later Azure build.

[Unity Catalog administration runbook](account-console-workspace-lifecycle.md#8-unity-catalog-administration-regional-governance-and-storage) — regional metastores, default admin privileges, environment bindings, managed storage resolution and legacy Hive migration.

#### ABAC — actual vendor UI, step by step

Source: [Microsoft Learn ABAC tutorial](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac/tutorial) and [tag assignment](https://learn.microsoft.com/en-us/azure/databricks/database-objects/tags). The following five image URLs were individually opened successfully.

1. Governance administrator: Catalog > Govern > Governed Tags > Create governed tag. Example key pii, allowed values ssn and address.

![Official governed tag creation](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/create-tag-policy-abac.png)

2. Data steward: assign the approved tag to the appropriate column. Requires ASSIGN on the tag and appropriate object privileges.

![Official tag assignment dialog](https://learn.microsoft.com/en-us/azure/databricks/_static/images/policies/assign-governed-tags.png)

3. Data engineer: create the masking UDF in Unity Catalog. Governance policy administrator: catalog > Policies > New policy > Column mask. Choose principals and scope; use an approved test group instead of all account users for initial rollout.

![Official policy principals and scope](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-clm-principals-and-scope.png)

4. Match the classified columns.

![Official column tag condition](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-clm-column-conditions.png)

5. Select the UDF and test it before saving the policy.

![Official masking function selection](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-clm-masking-function.png)

Validate as a restricted user and an approved exempt user with base SELECT privileges. For row filtering, use the following actual UI sequence from the same official ABAC tutorial.

1. Catalog > Policies > New policy > Row filter. Choose the approved group and catalog/schema scope.

![ABAC row filter principals and scope](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-rlf-principals-and-scope.png)

2. Select the approved Boolean SQL UDF; true retains a row and false hides it.

![ABAC row filter function](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-rlf-row-filter-function.png)

3. Test the function against approved synthetic inputs.

![ABAC row filter function test](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-rlf-function-test.png)

4. Map the function parameter using governed column tags, then create the policy.

![ABAC row filter parameter mapping](https://learn.microsoft.com/en-us/azure/databricks/_static/images/abac/abac-tutorial-rlf-map-function-parameters.png)

Run positive and negative SQL tests using distinct group members; verify that base grants still determine whether a user can query the table. GitHub browser rendering has not been tested.


#### Official illustrated ABAC lab

[Microsoft Learn: Configure ABAC tutorial (actual UI screenshots)](https://learn.microsoft.com/azure/databricks/data-governance/unity-catalog/abac/tutorial) — use the governed tag creation screenshot and follow the sample table and policy exercise. [Tag assignment dialog screenshots](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/tags) show governed and system tags. In Catalog > Govern > Governed Tags, create a test classification tag with allowed values. Delegate ASSIGN to stewards and APPLY TAG on approved objects; separate policy ownership from classification. Validate masks and filters with included and excluded test identities. [Governed tag permissions](https://learn.microsoft.com/en-us/azure/databricks/admin/governed-tags/manage-permissions). The direct row-filter, masking and tag image URLs are embedded above.


#### Official external location creation screen

![Create external location — Microsoft Learn](https://learn.microsoft.com/en-us/azure/databricks/_static/images/getting-started/starter-journey/azure/external_location_form.png)

[Image source and full workflow](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure). Create the access connector and managed identity, assign storage data permissions at approved scope, create the storage credential, then select it in this form. Test the connection before granting users access. Additional Access Connector, IAM and ABAC screenshots are included in this lab.

#### Databricks-specific storage credential and IAM screens

[Databricks Industry Solutions ADLS illustrated walkthrough](https://databricks-solutions.github.io/starter-journey/docs/03-data-access-etl/cloud-object-storage/azure/) (legacy screenshots, with current Microsoft Learn instructions below).

![Access Connector Basics](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/03_access_connector_fill.png)

![Storage Blob Data Contributor selection](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/22_iam_stg.png)

![Select the Access Connector managed identity](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/23_1_iam_stg.png)

After identity/RBAC configuration, use Catalog Explorer > Create a credential. Select Storage credential and Azure Managed Identity. Paste the connector resource ID, not its principal ID.

![Storage credential create dialog](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/19_1_storage_cred.png)

![Storage credential Access Connector ID](https://databricks-solutions.github.io/starter-journey/img/azure/object_storage_external_location/19_2_storage_cred.png)

Then create the external location and test it; restrict credential privileges to authorized platform principals.

#### Access Connector and Azure IAM — official portal screens

![Access Connector managed identity configuration](https://learn.microsoft.com/en-us/azure/databricks/_static/images/unity-catalog/access-connector-managed-id.png)

[Source: connect ADLS to Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/storage-credentials). Enable the approved managed identity and record the connector Azure resource ID.

Open the target ADLS resource or container > Access control (IAM) > Add role assignment.

![Azure IAM add role assignment menu](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/add-role-assignment-menu.png)

![Azure IAM role selection](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/roles.png)

Select Storage Blob Data Contributor at the approved scope. For a single container, use Storage Blob Delegator at account scope plus Storage Blob Data Contributor at container scope, as documented. For file events, review separate queue and Event Grid permissions rather than granting unnecessary broad roles.

![Azure IAM Members tab](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/members.png)

![Azure IAM managed identity selection](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/role-assignments-portal/select-managed-identity.png)

[Source: Azure RBAC role assignments](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal). The role/identity shown in the generic example is not our required role. Choose the Access Connector's managed identity, review and assign. Next use the connector resource ID in Catalog > Create a credential > Azure Managed Identity.

Azure portal > Access Connector for Azure Databricks > Create: select region and managed identity. Storage account/container > Access control (IAM) > Add role assignment: grant connector identity the required Storage Blob Data role at the narrowest supported scope. Configure network reachability separately. In Catalog Explorer create storage credential using connector resource ID, then external location using approved abfss URL and credential. Assign catalogs to workspaces as required. Grant account groups only necessary privileges.

```sql
GRANT USE CATALOG ON CATALOG dev TO `grp-dev-engineers`;
GRANT USE SCHEMA ON SCHEMA dev.ingestion TO `grp-dev-engineers`;
GRANT SELECT, MODIFY ON TABLE dev.ingestion.sample TO `grp-dev-engineers`;
SHOW GRANTS ON TABLE dev.ingestion.sample;
```

For ABAC: account governance administrator defines governed tags and delegates assignment; steward classifies columns; engineer creates and tests compatible SQL UDFs; authorized policy administrator creates row-filter or column-mask policy at appropriate catalog/schema/table scope using governed-tag conditions and principal scope. Validate supported compute/runtime and feature availability. Test as an ordinary authorized user and an excluded/unauthorized user. ABAC masking/filtering does not substitute for base SELECT grants. [ABAC policies](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac/policies).

#### Unity Catalog RBAC — catalog ownership and grants

[Databricks Industry Solutions illustrated ownership guide](https://databricks-solutions.github.io/starter-journey/docs/04-governance/uc-assets-ownership/) (legacy screenshots; use [current Microsoft Learn privilege instructions](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/)). Open Catalog Explorer > selected catalog > Permissions > Grant.

![Catalog Permissions tab](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/11.png)

![Grant privileges dialog](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/12.png)

![Review catalog permissions](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/13.png)

The vendor example grants a preset; choose the narrowest approved privileges instead. For BU analytics, typically grant USE CATALOG, USE SCHEMA, and SELECT on approved consumption objects, not broad catalog-wide write access. Repeat at schema/table scope where necessary. Verify inherited privileges and test with a non-admin identity.

![Storage credential grant dialog](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/7.png)

For a storage credential, keep privileges restricted to the platform provisioning group; avoid granting direct storage access to business users. ABAC masks and filters are evaluated alongside base privileges. If considering newer ABAC GRANT/DENY policies, evaluate feature maturity, runtime requirements and security review first. [CREATE POLICY reference](https://learn.microsoft.com/en-us/azure/databricks/sql/language-manual/sql-ref-syntax-ddl-create-policy).

### Lab 6 — Classic compute policies and serverless usage


#### Study first — compute administration

Start with the detailed [Lab 6 study reference](databricks-compute-administration-lab.md#0-study-first--compute-administration-concepts-and-policy-reference).

| Topic | Learn before the exercise |
|---|---|
| Compute types | All-purpose, jobs, pools, serverless, SQL warehouse; select workload and execution plane first |
| Classic policy components | Family, exact attribute path, value type, rule type, allowed value, resource count, tags, libraries and ACL |
| Rule types | Fixed, forbidden, allowlist, blocklist, regex, range, unlimited; default is not enforcement |
| Classic configuration categories | Runtime, access mode, driver/worker types, scaling, termination, pools, Spark configs, init scripts, logging and cloud-specific options |
| Serverless usage policy | Name, workspace scope, cost tags, User/Manager; no classic VM attribute restrictions |
| Separate controls | UC privileges, job ACL and run-as, network policy/NCC, warehouse sizing/ACL, budgets and billing system tables |

For every practical policy, identify the readable setting plus exact JSON key, rule type, value, owner and validation result. Use section 0 in the detailed lab as the revision sheet; actual test results stay separate.


**Hands-on exercise:** [Lab 6 — Classic compute policies and serverless administration](databricks-compute-administration-lab.md) follows the existing AWS finance lab, with practical policy configuration, non-admin tests, serverless cost attribution and cleanup.

#### Compute selection and access-mode administration

Choose the workload's compute type first, then its security access mode (for classic clusters), then the policy and execution identity. These are separate controls.

| Compute resource | Execution plane | Platform engineering use |
|---|---|---|
| Serverless notebooks, jobs and pipelines | Databricks-managed serverless plane | Preferred where supported by networking, libraries, workload and cost requirements; no VM sizing or DBR selection |
| All-purpose compute | Classic plane in the Azure subscription | Interactive development, debugging and workloads requiring classic configuration; enforce idle shutdown |
| Jobs compute | Classic plane in the Azure subscription | Scheduled workloads requiring classic networking or runtime capabilities; job-created clusters normally terminate after execution |
| Instance pools | Classic plane in the Azure subscription | Pre-warmed instances for classic cluster startup and scaling; idle pool instances still incur Azure VM costs even when Databricks DBUs are not charged |
| SQL warehouses | Serverless for serverless warehouses; classic plane for Pro and Classic warehouses | SQL, BI and dashboards; govern size, concurrency, auto-stop and CAN USE separately |

```mermaid
flowchart TD
  W[Workload] --> S{SQL or BI?}
  S -->|Yes| Q[SQL warehouse: serverless preferred if supported]
  S -->|No| C{Serverless compatible and approved?}
  C -->|Yes| SL[Serverless notebook, job or pipeline]
  C -->|No| I{Interactive or scheduled?}
  I -->|Interactive| A[All-purpose compute]
  I -->|Scheduled| J[Jobs compute]
  A --> M{Classic access mode}
  J --> M
  M --> ST[Standard: individual user isolation]
  M --> D[Dedicated: assigned user or group]
  ST --> P[Approved compute policy and UC permissions]
  D --> P
```

**Apply this to our reference architecture:** the development team can use serverless or approved Standard all-purpose compute. Production jobs use serverless where the required private connectivity and dependencies are supported, otherwise approved classic jobs compute. For an on-premises Oracle ingestion workload, use classic VNet-injected compute if the serverless private network path is not supported or approved. Do not assume that the spoke NSGs and UDRs govern serverless egress; review NCC and the serverless network controls separately.

| Classic access mode | Standard (formerly Shared) | Dedicated (formerly Single User) |
|---|---|---|
| Execution security | Lakeguard isolates users on shared compute | Compute assigned to a user or supported group; group assignment uses the group's data permissions |
| Suitable workloads | Collaborative SQL, Python and supported Scala workloads | Classic ML runtimes, GPU, R and workloads using unsupported Standard APIs |
| Governance | Each user must have appropriate Unity Catalog privileges | Scope the assigned principal carefully; group permissions can differ from an individual member's grants |

Standard mode does not support R, RDD APIs, Scala SparkContext/sqlContext, DBR ML or GPU-enabled classic compute. API and language restrictions vary by runtime; consult the current limitation matrix. Prefer DataFrame APIs and approved dependencies; reserve Dedicated compute for a justified exception. Dedicated group access is not the same isolation model as Standard. Do not assign broad groups to Dedicated production compute.

**Workspace configuration procedure**

1. Workspace > Compute > Create compute. Choose an approved compute policy and workload type.
2. For classic compute, open Advanced and review Access mode. Select Standard or Dedicated deliberately. If the policy permits Auto, verify the resolved access mode.
3. Configure the supported runtime, node type, worker range, tags and idle termination. For scheduled workloads, configure job compute and the job's run-as service principal.
4. For Dedicated group compute, verify current runtime prerequisites, group membership, compute permissions, workspace object permissions and group Unity Catalog access.
5. Workspace admin > Settings > Compute > Enforce User Isolation (where the setting is available). Prevent creation/start of legacy No isolation shared compute. Existing running legacy clusters require a controlled restart/migration; the setting does not make them compliant while running. Newly created workspaces may no longer offer the legacy mode.
6. Test with representative non-admin users, including a negative UC access test and an attempt to create compute outside the approved policy.

The classic cluster API exposes the access-mode selection through `data_security_mode`. The serverless jobs performance setting is unrelated to the Standard classic security access mode.

#### Runtime lifecycle, Photon and serverless environments

| Control | Platform engineer action |
|---|---|
| Classic Databricks Runtime (DBR) | Maintain a supported LTS allow-list in compute policies; validate dependency and Spark compatibility in DEV/QA before promoting to production |
| Runtime upgrades | Track support deadlines, regression tests, workload owners and an approved upgrade window; use non-LTS only for justified requirements |
| Photon | Review the engine setting, benchmark representative workloads and compare elapsed time and total cost, rather than assuming a higher DBU rate necessarily means higher total cost |
| Serverless environment version | Pin an applicable supported version for jobs/notebooks, test dependencies, and track version retirement independently of classic DBR upgrades |

Example supported LTS releases from the official Azure Databricks runtime table (review availability before configuring policies):

| Runtime | Apache Spark | Initial release | End of support |
|---|---|---|---|
| 17.3 LTS | 4.0 | 22 October 2025 | 22 October 2028 |
| 18 LTS | 4.1 | 10 June 2026 | 10 June 2029 |

Do not assume all GA releases automatically become LTS. Follow the release-specific lifecycle and published dates; the newer lifecycle has a feature phase followed by LTS support measured from initial GA, whereas earlier non-LTS releases generally have a six-month support period.

Photon is enabled for serverless compute and SQL warehouses. The classic compute and classic pipeline UI also enable Photon by default, but the setting can be configured; check the actual deployed configuration and policy. For classic compute creation via API, explicitly configure `runtime_engine: PHOTON` if required; pipeline API configurations use `photon: true`. Measure any performance/cost improvements using representative workloads.

Serverless notebooks and jobs use environment versions, not classic DBR selection. In a notebook, open the Environment panel; for a job, configure the environment and associate the appropriate task with it. In applicable job definitions, use `environments[].spec.environment_version` and the task's `environment_key`. Pin approved dependencies and test version upgrades. Databricks manages the underlying server independently of the client environment version.

#### Compute administration acceptance checks

| Test | Expected outcome |
|---|---|
| Development user creates classic compute | Only authorized policies, approved runtime and size limits are available |
| Two Standard compute users query governed data | Each receives only the data permitted by their own Unity Catalog grants and policies |
| Dedicated access | Only approved principals can use compute; verify the assigned identity's data privileges |
| Production scheduled job | Approved run-as service principal, appropriate compute selection and termination behavior |
| Serverless job | Approved environment, network path, dependencies, usage policy and billing attribution |
| SQL warehouse | Approved user group has CAN USE; scale and auto-stop configured |
| Runtime maintenance | Supported versions and tested upgrade plan; exceptions recorded |

Official configuration references:

- [Choose compute](https://learn.microsoft.com/en-us/azure/databricks/compute/choose-compute), [job compute](https://learn.microsoft.com/en-us/azure/databricks/jobs/compute), [instance pools](https://learn.microsoft.com/en-us/azure/databricks/compute/pool-index), [SQL warehouse types](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/warehouse-types).
- [Standard compute](https://learn.microsoft.com/en-us/azure/databricks/compute/standard-overview), [limitations](https://learn.microsoft.com/en-us/azure/databricks/compute/access-mode-limitations), [Dedicated compute](https://learn.microsoft.com/en-us/azure/databricks/compute/dedicated-overview), [Dedicated group access](https://learn.microsoft.com/en-us/azure/databricks/compute/group-access), [Enforce User Isolation](https://learn.microsoft.com/en-us/azure/databricks/security/enforce-user-isolation).
- [Runtime releases and support dates](https://learn.microsoft.com/en-us/azure/databricks/release-notes/runtime/releases), [runtime lifecycle](https://learn.microsoft.com/en-us/azure/databricks/release-notes/runtime/databricks-runtime-ver), [Photon](https://learn.microsoft.com/en-us/azure/databricks/clusters/photon).
- [Serverless environments and dependencies](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/dependencies), [environment version release notes](https://learn.microsoft.com/en-us/azure/databricks/release-notes/serverless/environment-version/).

#### Official UI screenshots — hands-on practice

Source: Microsoft Learn / Azure Databricks documentation. These are vendor example screens, not our environment. Use Azure-compatible VM types and the approved policy rather than copying the screenshot's example values.

![Official Databricks create compute form](https://learn.microsoft.com/en-us/azure/databricks/_static/images/compute/simple-form.png)

[Source: Compute configuration reference](https://learn.microsoft.com/en-us/azure/databricks/compute/configure). In Compute > Create compute, locate General, Performance, Tags and Advanced. Select the approved policy, runtime, worker type and autoscaling range. Review access mode and auto-termination. Test with a non-admin group member.

![Official Databricks policy compliance screen](https://learn.microsoft.com/en-us/azure/databricks/_static/images/administration-guide/policy-compliance.png)

[Source: Create and manage classic compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies). Open Compute > Policies > Create policy; review family, definitions, tags and libraries. After creation, open permissions and assign the approved group. Use the policy overview to inspect compliance of existing resources; review impact before enforcing changes.

For identity provisioning, follow the verified [account-level SCIM walkthrough](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad): account console Security > Identity provider setup; configure the SCIM connector in Entra Enterprise applications, test the connection and scope groups. Never capture tokens in screenshots.

For networking, use the verified [Azure private endpoint portal walkthrough](https://learn.microsoft.com/en-us/azure/private-link/create-private-endpoint-portal) for the Basics, Resource, Virtual Network and DNS sequence. Its target is App Service; substitute the Databricks or storage subresources in Lab 2.

Existing illustrative panels remain supplemental until official screenshots for each remaining task are located. External image rendering in GitHub has not been tested.

#### Classic policy creation — current official UI

![New classic compute policy definition form](https://learn.microsoft.com/en-us/azure/databricks/_static/images/admin-cluster-management/new-policy-form.png)

[Source: compute policy definition reference](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition). Under Definitions, configure expected limits or use Edit definition as JSON. After creating the policy, use its overview > See all permissions to grant CAN USE to approved groups. Policy permissions are independent of an existing cluster's CAN ATTACH TO, CAN RESTART and CAN MANAGE permissions.

| Example policy | Purpose | Controls |
|---|---|---|
| Personal development | Isolated individual exploration | Small approved node type, short idle termination, approved runtime |
| Shared all-purpose | Interactive development team | Standard access mode, approved worker bounds, autoscale, tags, idle termination |
| Power user | Approved higher-demand interactive workloads | Larger allowed capacity, explicit approval, tagging and DBU limits |
| Job | Automated DEV/QA/PROD workflows | Job workload constraint, approved limits and runtime; separate run-as identity |

Do not use the deprecated no-isolation shared cluster mode for new workspaces. Verify policy enforcement using a representative non-admin; inspect existing compute after edits because policy definitions are not necessarily retroactively enforced.

Workspace > Compute > Policies > Create policy: choose policy family or custom definition. Example classic policy fragment (merge with approved runtime, VM and access-mode constraints):
```json
{
  "autotermination_minutes": {"type":"fixed","value":20},
  "autoscale.max_workers": {"type":"range","maxValue":8},
  "custom_tags.CostCenter": {"type":"fixed","value":"EXAMPLE"}
}
```
Assign CAN USE to approved groups; remove unrestricted cluster creation where appropriate. For shared all-purpose compute choose Standard access mode where compatible; Dedicated is for approved workloads. Job compute uses a separate policy and run-as identity; verify startup, library compatibility, permissions and termination. For SQL warehouses configure size, auto-stop and CAN USE separately.

For serverless, workspace Settings > Compute > Serverless usage policies > Manage > Create: configure cost attribution tags and workspace availability. These are account-level resources administered through workspace settings. On the policy Permissions tab, grant User to approved groups and Manager only to delegated administrators. Select applicable policy on supported workloads. Usage policies attribute cost, not hard spending caps. Configure budgets/alerts separately and validate attribution in system.billing.usage. [Usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies).

#### Classic compute policy administration — guardrails and lifecycle

Compute policies constrain classic compute configuration. They do not grant data access, replace compute ACLs or control serverless SQL warehouse sizing. A user with CAN USE on a policy can create compute governed by that policy without the unrestricted creation entitlement. The ability to attach to another user's compute is a separate permission.

```mermaid
flowchart LR
  ID["Microsoft Entra groups / SCIM"] --> WS["Workspace assignment and entitlements"]
  WS --> CHECK{"Unrestricted cluster creation?"}
  CHECK -->|No| ACL["Approved policy CAN USE"]
  CHECK -->|Yes| EX["Unrestricted policy also available — monitor exceptions"]
  subgraph P["Platform-owned policy catalog"]
    PER["Personal: controlled single node"]
    SH["Shared: Standard access"]
    POW["Power user: Dedicated / ML"]
    JOB["Jobs: scheduled automation"]
  end
  ACL --> PER & SH & POW & JOB
  PER & SH & POW & JOB --> RULE["JSON guardrails: runtime, access, node type, size, DBU/h, tags"]
  RULE --> CLASSIC["Classic compute in BU spoke"]
  EX --> CLASSIC
  CLASSIC --> UC["Unity Catalog RBAC / ABAC"]
  CLASSIC --> COST["Billing and compliance review"]
  WS --> SERVER["Serverless workloads — separate usage policies"]
  SERVER --> COST
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class ID,WS,CLASSIC azure
  class ACL,PER,SH,POW,JOB,RULE,UC,SERVER dbx
```

| Policy family | Approved persona / use | Example enterprise configuration |
|---|---|---|
| Personal Compute | Individual engineers with an approved need | Single node, limited node size, short idle termination, per-user count cap |
| Shared Compute | Development teams on interactive classic compute | Standard access mode, group permissions, LTS, autoscale bounds and fixed tags |
| Power User Compute | Approved advanced data science / ML practitioners | Dedicated access, larger approved nodes, explicit exception, DBU/h cap |
| Job Compute | Scheduled production and non-production workloads | Approved run-as service principals, job-specific policy and tested pinned LTS |

Power User Compute is not a Power BI policy. BI users use SQL warehouses with CAN USE and least-privilege UC grants. See [client connectivity runbook](databricks-client-connectivity-runbook.md).

Start with the appropriate policy family for conventional workloads; review inherited rules and apply specific overrides. For non-standard configurations use a custom policy. Track family changes and overrides through change control rather than assuming inherited defaults are the approved configuration forever.

**Restrict Personal Compute and unrestricted access**

1. Account console > Settings > Feature enablement > Personal Compute. Choose Delegate for workspace-level governance, rather than granting the default policy to everyone.
2. Workspace > Compute > Policies > Personal Compute > permissions. Review broad grants and retain CAN USE only for approved groups. Adjust idle shutdown, allowed nodes and limits where supported. The built-in policy's name, cluster type, mode and access mode cannot be overridden. For more substantial changes, create a separate approved policy.
3. Workspace admin > Settings > Identity and access > Users or Groups (manage entitlements). Review Unrestricted cluster creation for all users and their inherited groups. Remove unnecessary access through the approved process; check both direct and inherited entitlements.
4. Workspace admins have access to every policy by default and unrestricted creation access. A policy does not force a privileged admin or unrestricted user to select it. Keep admin assignments narrow and audit exceptions, including compute created by automation identities.

**Policy JSON rule reference**

| Rule | Effect | Example |
|---|---|---|
| fixed | Enforce one value, optionally hide it | `{"type":"fixed","value":30,"hidden":true}` |
| forbidden | Prevent an optional attribute from being supplied | `{"type":"forbidden"}` |
| allowlist | Restrict to a known set | `{"type":"allowlist","values":["A","B"],"defaultValue":"A"}` |
| blocklist | Reject specified values, permit other valid values | `{"type":"blocklist","values":["A"]}` |
| range | Bound numeric input | `{"type":"range","minValue":1,"maxValue":4,"defaultValue":2}` |
| regex | Match an approved string pattern | `{"type":"regex","pattern":"^[a-z0-9-]+$"}` |
| unlimited | Leave attribute unconstrained, optionally set default | `{"type":"unlimited","isOptional":true,"defaultValue":"example"}` |

A default is not an enforcement rule. For API-created compute, explicitly enable `apply_policy_default_values: true` where supported when relying on policy defaults, or supply compliant values. A fixed value is enforced; no general rule locks every undocumented attribute.

**Worked custom policy: shared development compute in Azure**

Use the following as a custom policy definition (not a blind merge into a family with conflicting worker-count rules). Azure VM IDs and limits are illustrative; query the workspace's supported node types, check regional quota, validate the maximum DBU rate, and confirm runtime compatibility before publishing. Choose explicitly approved supported LTS versions in production instead of a moving latest-runtime alias.

```json
{
  "cluster_type": {"type":"fixed","value":"all-purpose"},
  "data_security_mode": {"type":"fixed","value":"USER_ISOLATION"},
  "spark_version": {"type":"fixed","value":"auto:latest-lts"},
  "node_type_id": {"type":"allowlist","values":["Standard_D4ds_v5","Standard_D8ds_v5"],"defaultValue":"Standard_D4ds_v5"},
  "driver_node_type_id": {"type":"fixed","value":"Standard_D4ds_v5"},
  "autoscale.min_workers": {"type":"fixed","value":1},
  "autoscale.max_workers": {"type":"range","minValue":1,"maxValue":4,"defaultValue":2},
  "num_workers": {"type":"forbidden"},
  "instance_pool_id": {"type":"forbidden"},
  "autotermination_minutes": {"type":"fixed","value":30,"hidden":true},
  "custom_tags.team": {"type":"fixed","value":"data-engineering"},
  "custom_tags.env": {"type":"fixed","value":"dev"},
  "dbus_per_hour": {"type":"range","maxValue":10}
}
```

The example demonstrates Standard access (`USER_ISOLATION`), one driver, autoscaling workers, blocked pool use, automatic idle termination, mandatory tags and an hourly DBU ceiling. This is not a comprehensive production security baseline: review init scripts, Spark configuration, log destinations, libraries, network controls, data access and any remaining configurable attributes. The 10 DBU/h cap is a design example, not a guarantee that all node/worker combinations fit.

| Virtual attribute | Purpose |
|---|---|
| `cluster_type` | Scope to `all-purpose`, `job` or `dlt` (classic Lakeflow pipeline compute) |
| `dbus_per_hour` | Maximum hourly DBU consumption permitted for the compute configuration, including the driver; use range with maxValue only |

The DBU cap is not a CAD/USD spending cap. Azure VM and other costs are separate; long-running resources and multiple concurrently running resources can still produce high total spend. Combine with resource count limits, auto-termination, tags, billing monitoring and account budgets.

**Create and grant the policy — hands-on**

- Compute > Policies > Create policy. Name and describe it; choose family with overrides or Custom for the definition above. Review Definitions.
- Advanced options > Max compute resources per user: set an approved limit (for example 2). This is per user and policy, not a workspace spend or concurrency quota. Reducing the limit does not terminate already-running resources.
- Libraries > Add library: select tested pinned packages or approved UC volume artifacts, with compatible access mode and package/network permissions. Policy-managed libraries prevent users from managing compute-scoped libraries on affected compute; job task libraries can be disabled when policy libraries are configured. Test dependency impact before rollout.
- Create > policy overview > permissions. Grant CAN USE to the approved development group or job service principal. Do not grant general unrestricted creation. Deploy a separate job policy and configure job run-as independently.
- From a non-admin test account, Compute > Create compute > select the policy. Confirm the locked/hidden fields, permitted worker and node settings, and successful runtime startup.

**Update existing compute safely**

Changing policy JSON does not automatically rewrite existing compute by default. Inspect the policy's All-purpose and Jobs lists, review Compliance and preview Enforce. For running interactive resources, choose Enforce on next restart or schedule Restart and enforce after workload-owner approval. For jobs, enforcement updates saved compute settings; validate future runs. Automatic enforcement is documented as Beta and must be enabled in Previews before relying on it. Never assume a policy change immediately stops non-compliant resources.

| Validation | Expected |
|---|---|
| User outside authorized group | Cannot choose the policy |
| Non-admin with approved policy | Can create compliant compute without unrestricted entitlement |
| Unapproved VM type or workers > 4 | Configuration rejected |
| Dedicated/no-isolation access attempt | Rejected by fixed Standard rule |
| Hourly DBU limit exceeded | Rejected configuration |
| Third resource when limit is two | Creation blocked; existing resources not proactively terminated |
| UC access | Allowed object succeeds, unauthorized object denied independently of compute policy |
| Policy version changes | Compliance inspected, approved enforcement tested, rollback plan recorded |
| Job libraries and runtime | Test successful execution, dependency resolution and run-as before promoting |
| Cost management | Tags appear in billing records; review usage, idle resources and unrestricted exceptions |

Official sources: [Policy families](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-families) · [Personal Compute administration](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/personal-compute) · [Policy definition and virtual attributes](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition) · [Create/manage policy, libraries, compliance](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies).

#### Financial services compute policy scenarios

These are illustrative bank and insurance platform use cases, not evidence of any named institution's actual implementation or regulatory compliance. Size, DBU rates and VM availability must be validated in each Azure region and workload. Each policy is a separate approved configuration; the following fragments complement base definitions rather than constituting complete deployable security policies.

| Request / business use | Compute and access | Guardrails | Why it matters |
|---|---|---|---|
| Retail banking data engineering — develop transaction ingestion and reconciliation | Shared classic Standard, DEV/QA developers | LTS allowlist, fixed Standard access, approved Azure node types, 1–4 workers, idle 30 min, max 2 resources per user, mandatory BU/env tags, DBU/h limit | Prevent expensive unrestricted development; support collaboration without sharing user credentials |
| Finance analyst — investigate a general-ledger variance in a notebook | Personal Compute, approved analyst only, non-prod | Single-node family, low approved VM limit, idle 15 min, max 1 resource/user, no unrestricted create | Limit idle costs and scope individual compute; read only governed/sample data; routine BI uses a warehouse instead |
| Credit-risk / actuarial modelling — Monte Carlo or model training | Power User, Dedicated for approved risk scientists | ML LTS, approved memory/GPU nodes where required, bounded workers, per-user cap, approved libraries, higher DBU/h ceiling with approval | Specialized compute without opening unrestricted creation; group Dedicated means group data permissions, not per-user isolation |
| Daily transaction reconciliation and month-end close | Classic Job Compute, CI-owned run-as service principal | Job-only, pinned tested LTS, on-demand nodes, fixed driver, bounded autoscaling, fixed chargeback tags, reviewed libraries | Predictable deadlines; no interactive production cluster; manage job concurrency, timeout and retry separately |
| Financial transaction CDC / fraud data preparation | Classic Lakeflow pipeline compute where required | Pipeline-compatible policy, worker bounds and tags; approved node types, applicable DBU cap; fixed production identity in pipeline settings | Avoid uncontrolled pipeline capacity while respecting supported pipeline settings; serverless pipelines use separate governance |
| Regulatory reporting and Power BI consumption | Serverless SQL warehouse, Pro only if classic network requirement | Warehouse CAN USE, size/scale, auto-stop, query monitoring; UC grants and masks; BI SSO or approved refresh identity | BI consumers need no classic cluster creation; source-level and report-level security are independent |

```mermaid
flowchart LR
  subgraph TEAMS["Financial institution — approved Entra groups / workload principals"]
    DEV["Data engineering"]
    FIN["Finance analysts"]
    RISK["Credit risk / actuarial"]
    SP["Production automation"]
    BI["Reporting consumers"]
  end
  DEV --> SH["Shared Standard"]
  FIN --> PER["Personal exception"]
  RISK --> POW["Power User Dedicated"]
  SP --> JOB["Job / pipeline"]
  BI --> WH["SQL warehouse"]
  SH & PER & POW & JOB --> RULES["Classic policy rules + CAN USE"]
  RULES --> C["Classic compute"]
  WH --> W["Warehouse sizing / usage controls"]
  C & W --> UC["UC catalog binding, RBAC, ABAC"]
  UC --> DATA["Approved financial data / consumption views"]
  C & W --> MON["Cost / audit / query and job monitoring"]
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class DEV,FIN,RISK,SP,BI,DATA azure
  class SH,PER,POW,JOB,WH,RULES,C,W,UC,MON dbx
```

**Scenario A — Development onboarding**

Use the custom shared example above. Grant policy CAN USE only to the approved non-production developer group, remove unrestricted entitlement and broad Personal Compute grant as appropriate. Allow raw or masked development data only through UC grants; production permission is a separate approval. Test that disallowed VM, five workers or wrong access mode cannot create compute, and that two different users get their own authorized data on Standard.

**Scenario B — Limited finance notebook exploration**

Override the Personal family within its supported fields. For example fix idle timeout to 15 minutes and allow only a small approved VM; set Max compute resources per user to one in the policy UI. Do not override the built-in policy's cluster or access mode. If no notebook work is required, omit this grant and use SQL warehouse CAN USE instead.

```json
{
  "autotermination_minutes": {"type":"fixed","value":15,"hidden":true},
  "node_type_id": {"type":"allowlist","values":["Standard_D4ds_v5"],"defaultValue":"Standard_D4ds_v5"}
}
```

**Scenario C — Credit risk and actuarial power users**

Use the Power User family for classic ML, confirm Dedicated assignment and the approved ML runtime. This is a separate higher-capacity exception policy. Require business approval, a cost estimate, a per-user resource limit and a lifespan/review date. Pin required approved libraries using the policy Libraries tab; confirm library source access and compatibility. Do not use a general-purpose shared cluster to bypass Dedicated requirements.

Illustrative overrides for a CPU-memory modelling workload (GPU configurations require their own allowlist and cost evaluation):

```json
{
  "spark_version": {"type":"fixed","value":"auto:latest-lts-ml"},
  "node_type_id": {"type":"allowlist","values":["Standard_E8ds_v5","Standard_E16ds_v5"],"defaultValue":"Standard_E8ds_v5"},
  "dbus_per_hour": {"type":"range","maxValue":40},
  "custom_tags.team": {"type":"fixed","value":"risk-modelling"}
}
```

Use a reviewed explicit runtime for validated production models. Check the family worker bounds and driver type; do not simply widen all limits. On Dedicated group compute, review the group's actual UC permissions.

**Scenario D — Production month-end reconciliation**

A scheduled job loads ledger data, reconciles payments, writes controlled finance outputs and publishes reports. Production job creation and deployment are CI-controlled; run-as is a dedicated service principal with appropriate UC source/target grants. Job compute normally terminates after the run. On-demand Azure instances reduce exposure to spot evictions; no promise of finishing by a deadline without workload testing.

```json
{
  "cluster_type": {"type":"fixed","value":"job"},
  "azure_attributes.availability": {"type":"fixed","value":"ON_DEMAND_AZURE"},
  "custom_tags.env": {"type":"fixed","value":"prd"},
  "custom_tags.workload": {"type":"fixed","value":"ledger-reconciliation"},
  "dbus_per_hour": {"type":"range","maxValue":60}
}
```

Merge only compatible rules into the selected Job family. Also pin tested LTS, approved worker and driver types/worker range; test maximum DBU fits. Job timeouts, retries, maximum concurrent runs, monitoring, scheduling and run-as are separate workload settings. Cost caps do not ensure deadline completion: right-size using previous approved test runs. For month end, create a separately approved time-limited capacity exception with reviewed limits rather than removing controls.

**Scenario E — Lab sandbox and attribute rule selection**

Use lower-consequence examples to teach remaining rule types:

```json
{
  "node_type_id": {"type":"blocklist","values":["Standard_NC6s_v3"]},
  "custom_tags.cost_center": {"type":"regex","pattern":"^FIN-[0-9]{4}$"},
  "custom_tags.purpose": {"type":"unlimited","isOptional":true,"defaultValue":"exploration"},
  "instance_pool_id": {"type":"forbidden"}
}
```

This is an alternative sandbox fragment, not merged with the shared node allowlist. A blocklist excludes only named types and is weaker than an allowlist; do not use it as the only VM restriction for production or as a blanket GPU ban. The regex checks tag format, not whether the cost center is valid or authorized. Production cost-center tags should be assigned by the platform. Unlimited is a convenience default, not a control. The existing shared example illustrates fixed, range and allowlist; together all seven rule types are demonstrated. Configure applicable DBU bounds and resource counts elsewhere in the sandbox policy.

**Scenario F — Change incident and compliance**

A finance team discovers an idle development cluster and multiple costly interactive resources, or an administrator changes a job policy before month end. Review policy ACLs, unrestricted entitlements, inherited grants, billing tags, running resources, and the Compliance column. Notify workload owners, test changed policy in non-prod and schedule enforcement to avoid interrupting close-critical workloads. If urgent capacity is approved, audit who approved the exception and when it expires. Removing policy access alone does not terminate existing compute. Monitor changes using audit and billing data; validate cost after the change.

**Regulated-data boundary:** Compute policies are configuration guardrails only. Financial institutions also require approved data classification, UC least privilege, workspace bindings, ABAC/row filters/masks as applicable, network segmentation, encryption, audit, identity lifecycle, resilience and applicable compliance controls. Review the [compliance security profile](https://learn.microsoft.com/en-us/azure/databricks/security/privacy/security-profile) with security/compliance owners for regulated workloads. Policies alone do not establish PCI or other regulatory compliance.

#### Serverless usage policy — actual Databricks UI

![Create serverless usage policy](https://learn.microsoft.com/en-us/azure/databricks/_static/images/serverless-compute/usage-policy-ui.png)

[Source: serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies). Workspace admin: select approved workspace bindings and cost tags (for example BU and environment). Grant access to the appropriate team and ensure existing workloads are explicitly updated. This feature is documented as Public Preview; confirm availability. For budget alerts, account console > Usage > Budgets > Create budget. [Official budget guide](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/budgets).

#### Serverless governance — access, performance modes and chargeback

Serverless administration has three independent controls: access to a compute object, cost-performance configuration on the workload, and attribution/monitoring. Serverless usage policies are not permission boundaries or hard spending limits. Unity Catalog, workspace permissions and serverless networking remain separate controls.

```mermaid
flowchart LR
  ID["Entra users / groups / workload principals"] --> ACL["Serverless compute object CAN USE"]
  ACL --> INT["Interactive notebooks / Connect"]
  ACL --> AUTO["Automated jobs / Lakeflow pipelines"]
  AUTO --> MODE{"Performance target"}
  MODE --> STD["STANDARD"]
  MODE --> FAST["PERFORMANCE_OPTIMIZED"]
  STD & FAST & INT --> ATTR["Resource usage policy + tags"]
  ATTR --> BILL["system.billing.usage"]
  BILL --> PRICE["Effective list price / cost reconciliation"]
  PRICE --> BUD["Budgets, alerts and BU chargeback"]
  BUD --> REVIEW["FinOps + platform review"]
  REVIEW -. Feedback .-> MODE
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class ID,BUD azure
  class ACL,INT,AUTO,STD,FAST,ATTR,BILL,PRICE dbx
```

**Serverless access administration (where the compute objects are available)**

The current Azure Databricks management documentation describes two built-in objects: Default Interactive Compute (notebooks/Databricks Connect), and Default Automated Compute (jobs and Spark Declarative Pipelines on Lakeflow). All workspace users initially have CAN USE; a workspace admin can limit the grants. This is separate from serverless usage policy access and from SQL warehouse permissions.

![Official Databricks serverless compute object list](https://learn.microsoft.com/en-us/azure/databricks/_static/images/serverless-compute/serverless-compute-objects.png)

1. Workspace > Compute > Serverless tab. Review both objects and their Edit permissions menus.
2. For interactive compute, grant CAN USE to approved development groups. For automated compute, retain access for approved job and pipeline run-as identities and any principals needed to operate those workloads.
3. Before removing the broad All Users grant, inventory existing workloads and dependencies, test with representative users, and prepare an approved rollback. Loss of access can break notebook attachment and automated workloads.
4. Reserve CAN MANAGE for delegated platform admins. Validate UC access, NCC/network paths and SQL warehouse access independently.
5. Where approved and supported, evaluate serverless rate limits (Beta) for automated compute objects. These constrain supported autoscaling, not total account spending.

[Official access management](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/manage-serverless-compute). Vendor screenshot; verify availability in the workspace.

**Performance modes for supported serverless automated workloads**

| Control | Performance optimized | Standard |
|---|---|---|
| API value | `PERFORMANCE_OPTIMIZED` | `STANDARD` |
| Startup | Typically under a minute | Typically 4–6 minutes, dependent on availability |
| Scaling | Faster warm capacity | May scale up more slowly |
| Billing | More DBUs for comparable workload in exchange for speed | Fewer DBUs for comparable workload; same SKU and unit rate |
| Default | Jobs and pipelines default to performance optimized, unless configured otherwise | Deliberate choice for batch work meeting SLA |

Evaluate Standard first for scheduled, backfill and overnight work. Choose Performance Optimized when measured runtime and startup needs justify it, not simply because a workload runs in production. No fixed percentage of savings is guaranteed. The setting does not apply to interactive serverless notebooks, classic tasks, SQL warehouses themselves or AI Runtime tasks. Certain refresh operations have their own performance-mode settings.

**Portal and automation procedure**

- Jobs & Pipelines > select a job with serverless tasks > Job details > Performance optimized. Turn off for Standard. CAN MANAGE on the job is required; applies to subsequent runs.
- For a triggered pipeline, choose performance target on the schedule/job that runs it. Manually triggered and built-in continuous pipeline runs normally use performance optimized, with documented exceptions. To configure continuous pipeline standard mode, use a continuous job as documented.
- In Declarative Automation Bundles, set `performance_target: STANDARD` on the job resource with a compatible CLI; alternatively configure the Jobs API or Terraform if that is the approved ownership model. Do not manage the same job in two systems.
- Current Jobs API supports setting `performance_target` in one-time `runs/submit` requests. Omitting the field uses performance optimized. Run-now or repair may override just that run; job reset must preserve the intended setting. Older guidance saying one-time runs cannot use Standard is superseded.

Illustrative Jobs API update body for `POST /api/2.2/jobs/update` (use approved OAuth and a real job ID):

```json
{
  "job_id": 123456789,
  "new_settings": {
    "performance_target": "STANDARD"
  }
}
```

**Financial services performance-mode experiment**

| Workload | Initial choice | Validation |
|---|---|---|
| Overnight ledger reconciliation before next-morning reporting | Standard if completion window permits | End-to-end time including startup, data reconciliation, downstream availability, DBUs per successful run |
| Time-sensitive fraud feature processing or payment data arrival | Performance Optimized if justified | Data freshness, p95 start/end-to-end latency, queueing, DBUs |
| Historical risk data backfill | Standard | Batch completion, resource limits, correct output, cost |
| Month-end close nearing reporting deadline | Performance Optimized exception where benchmark supports | SLA attainment versus incremental DBUs; approval and expiry |

Run equivalent work with the same input snapshot, output validation and comparable concurrent load in both modes. Record job and run IDs, start-to-finish time, status, result checks and billed usage. Example only: 100 DBUs in performance optimized versus 60 DBUs in standard is 40% DBU reduction (and list cost reduction if the SKU/rate is the same), not an observed result. Do not switch a regulated workload before the business acceptance test passes.

**Usage policy assignment — resource-level attribution**

The earlier serverless usage policy portal procedure remains applicable: Workspace Settings > Compute > Serverless usage policies > Manage. Policies are account-level objects with optional workspace bindings; managers administer policies and Users can select them. Billing admins have account-wide access; other admins/managers are scoped by permissions. The feature is documented as Public Preview.

| Case | Administrative action |
|---|---|
| Single accessible policy | It is automatically applied to newly created supported resources |
| Multiple accessible policies | Select the correct policy explicitly; the fallback is alphabetical, which can charge the wrong BU |
| Existing notebooks/jobs/pipelines | Manually update the resource's policy setting; a new principal grant does not retroactively apply it |
| Job runs a notebook | The job's usage policy takes precedence for that run |
| Policy tag changes | Affect new usage; not currently running or historical usage |
| Deleted policy | Stored asset policy ID can remain, but no policy tags apply; migrate assets before deletion |

Select the policy from Notebook Environment / compute menu, Job details, or Pipeline configuration. For an automated workload, verify run-as permissions and the resource-assigned policy and confirm actual emitted billing tags (do not assume a principal's assignment alone guarantees all usage is tagged).

Use a consistent generic schema: `bu`, `team`, `cost_center`, `env`, `application`. Classic policy fixes tags; SQL warehouses define tags on creation; supported serverless assets attach usage policies. Pool-backed compute propagates workspace and pool tags to Azure VMs, not cluster custom tags; pool and cluster tags can be used for DBU attribution. Tag pools explicitly. Do not put sensitive identifiers in tag values.

**Billing corrections and allocation quality checks**

The preceding FinOps SQL examples must aggregate signed usage quantities across ORIGINAL, RETRACTION and RESTATEMENT records. Retractions negate the original amount; restatements provide corrected usage. Do not filter to ORIGINAL alone or discard negative records, even for daily monitoring. For chargeback, group by the chosen allocation keys and effective pricing time window, reconcile late corrections and actual invoice totals, and report unallocated spend instead of silently discarding it.

Find missing required tags across all DBU usage (rolling 30 days):

```sql
SELECT workspace_id,
       billing_origin_product,
       sku_name,
       SUM(usage_quantity) AS net_unallocated_dbus
FROM system.billing.usage
WHERE usage_date >= date_sub(current_date(), 30)
  AND usage_unit = 'DBU'
  AND (
    coalesce(trim(custom_tags['bu']), '') = ''
    OR coalesce(trim(custom_tags['cost_center']), '') = ''
    OR coalesce(trim(custom_tags['env']), '') = ''
  )
GROUP BY 1, 2, 3
HAVING SUM(usage_quantity) <> 0
ORDER BY net_unallocated_dbus DESC;
```

Compare two chosen serverless job run IDs (replace placeholders with authorized test IDs, verify the product and SKU for the experiment):

```sql
SELECT workspace_id,
       usage_metadata.job_id AS job_id,
       usage_metadata.job_run_id AS run_id,
       sku_name,
       SUM(usage_quantity) AS net_dbus
FROM system.billing.usage
WHERE usage_unit = 'DBU'
  AND usage_metadata.job_run_id IN ('<standard-run-id>', '<optimized-run-id>')
  AND workspace_id = '<workspace-id>'
GROUP BY 1, 2, 3, 4
ORDER BY run_id, sku_name;
```

Apply the time-aware list price join in the FinOps section for estimated costs. Account budgets for ordinary compute notify at up to four monthly thresholds (USD list price); billing/notification delays mean they are not real-time controls. Monitor daily trends and anomalies in addition to budget alerts. Reconcile Azure charges and Databricks estimates without double counting.

**Acceptance tests:** approved interactive group can execute; unauthorized group cannot; production service identity can run an approved job; Standard and optimized runs both return correct results and meet their SLA if selected; expected usage-policy tags appear for new and migrated jobs; untagged spend is reported; signed billing corrections reconcile; budget notifications reach accountable owners. All examples are illustrative and require workspace testing.

Official references: [Serverless performance modes](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/performance-modes) · [Serverless compute access administration](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/manage-serverless-compute) · [Usage policies, role and assignment behavior](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies) · [Tag propagation](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/usage-detail-tags) · [Billable usage system table](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/billing) · [Cost monitoring SQL](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables).

#### Account budgets and operational review

In the account console, open Usage > Budgets > Create budget. Choose the workspace and cost attribution tags; configure monthly thresholds and approved recipients. Ordinary compute budgets alert rather than terminate usage. Use a separate Azure Cost Management budget for cloud resource spend; it is not a substitute for Databricks DBU attribution.

![Databricks budget status list example](https://www.databricks.com/sites/default/files/inline-images/image4_63.png?v=1779199898)

![Databricks budget details example](https://www.databricks.com/sites/default/files/inline-images/image9_10.png?v=1779199898)

[Source: Databricks Unity Gateway budgets article](https://www.databricks.com/blog/introducing-ai-spend-controls-unity-ai-gateway). These are actual account budget monitoring screens for the specialized Unity Gateway use case, not general compute budget creation. For ordinary compute use Resource types: All and approved monthly notifications; do not assume that the special Unity Gateway blocking behavior applies. [Current Azure Databricks budget procedure](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/budgets).

#### Instance pools and SQL warehouse administration

Instance pools solve classic compute start and scale latency; SQL warehouses serve SQL and BI workloads. They are distinct resources. Serverless compute and SQL warehouses do not attach to customer-managed classic instance pools.

**Pool lifecycle architecture**

```mermaid
flowchart LR
  subgraph AZ["BU Azure subscription — classic compute VNet"]
    VM["Azure VM capacity / quota"] --> POOL["Instance pool: ready VMs, maximum capacity"]
    POOL -->|Acquire driver / worker| JOB1["Reconciliation job cluster"]
    POOL -->|Acquire driver / worker| JOB2["Payment ingestion job cluster"]
    JOB1 -->|Release| POOL
    JOB2 -->|Release| POOL
    POOL -->|Excess idle exceeds TTL| DEL["Release Azure instances"]
  end
  POLICY["Platform-owned job policy + pool ACL"] -. Controls .-> JOB1
  POLICY -. Controls .-> JOB2
  POOL --> B["Idle: Azure infrastructure cost, no DBUs"]
  JOB1 --> COST["Attached: DBU + Azure infrastructure"]
  JOB2 --> COST
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class VM,DEL,B azure
  class POOL,JOB1,JOB2,POLICY,COST dbx
```

| Pool setting | Operational meaning |
|---|---|
| Minimum idle instances | Warm capacity retained continuously; idle timeout does not terminate these minimum instances |
| Maximum capacity | Total idle plus allocated instances, not a worker limit for each cluster; if exhausted, provisioning or scaling can fail |
| Idle instance auto termination | Releases excess idle instances above the minimum after the configured period |
| Instance type | All instances in a given pool share that VM type; separate pools can be used for driver and workers |
| Preloaded runtime | Preloads the chosen supported runtime to reduce launch time for matching clusters; test actual startup |
| Azure availability | On-demand for predictable processing; spot or fallback for approved interruption-tolerant workloads |
| Tags | Pool tags for Azure infrastructure attribution; also tag the consuming compute for Databricks attribution |

**Create and administer a classic pool**

1. Workspace > Compute > Pools > Create Pool. By default pool creation is restricted to workspace admins; review the Allow pool creation entitlement and delegate only when necessary.
2. Enter a clear environment/workload name, approved Azure VM type, availability, minimum idle, maximum capacity, idle timeout, runtime preload and tags. Confirm regional vCPU quota, subnet capacity, policy compatibility and supported SKU.
3. Create > pool > Permissions. Grant CAN ATTACH TO to authorized groups or service principals; CAN MANAGE to platform operators. Pool access does not independently grant cluster creation or UC access.
4. In Compute > Create compute or job compute settings, select the allowed pool in Driver Type and Worker Type. For API configuration use `driver_instance_pool_id` and `instance_pool_id`. Create a separate pool-enabled policy; do not try to attach a pool to the earlier example policy that forbids pools.
5. Run a test job, measure time to ready, verify instances return after termination, and confirm idle capacity and actual charges. Test a capacity exhaustion scenario only in non-prod.
6. Before deleting a pool, inventory jobs and clusters using it, migrate consumers, then delete through Databricks. Existing running clusters can lose ability to scale and stopped clusters using a deleted pool cannot start.

![Official Databricks pool permissions](https://learn.microsoft.com/en-us/azure/databricks/_static/images/compute/pool-acl.png)

[Source: Connect to pools](https://learn.microsoft.com/en-us/azure/databricks/compute/pool-index). Vendor UI example.

Illustrative policy fragment for an explicitly approved driver and worker pool; substitute actual IDs securely at deployment and review conflicting node-type rules:

```json
{
  "cluster_type": {"type":"fixed","value":"job"},
  "driver_instance_pool_id": {"type":"fixed","value":"<approved-driver-pool-id>"},
  "instance_pool_id": {"type":"fixed","value":"<approved-worker-pool-id>"}
}
```

For spot workers use a separate on-demand driver pool; an all-spot pool used for both driver and workers exposes both to eviction. For deadline-critical banking jobs, favor on-demand pools where startup latency justifies standing cost. Validate runtime, resilience and fallback behavior.

**Pool economics and capacity example**

Three simultaneous reconciliation jobs each need one driver and up to four workers. If they share one on-demand pool, peak allocation is 15 instances. A design with two additional warm idle instances would need up to 17 total pool capacity, subject to Azure quotas/subnet headroom and actual workload concurrency. Two always-idle VMs consume 1,440 VM-hours over 30 days, even with no Databricks DBUs for those idle instances. If classic startup latency is acceptable, start with min idle zero and measure; if serverless meets the workload requirements, consider it instead. Size maximum capacity for demand and fault tolerance, not only cost.

**SQL warehouse architecture — size vs concurrency**

```mermaid
flowchart LR
  BI["Power BI / Tableau / SQL clients"] --> Q["SQL warehouse query queue"]
  Q --> SMALL["Cluster 1 — selected size"]
  Q --> NEXT["Cluster 2 — same size"]
  Q --> MORE["Additional clusters up to configured max"]
  SMALL --> UC["Unity Catalog governed data"]
  NEXT --> UC
  MORE --> UC
  MON["Query profile + queue time + billing"] -. informs .-> Q
  SIZE["Increase size if single query is resource-bound"] -.-> SMALL
  SCALE["Increase max clusters for concurrent load"] -.-> MORE
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class Q,SMALL,NEXT,MORE,UC,MON dbx
```

| Warehouse type | Compute location | Admin selection |
|---|---|---|
| Serverless | Databricks-managed compute plane | Recommended for supported BI/SQL workloads; IWM manages query admission and rapid autoscaling |
| Pro | Customer Azure subscription, classic compute plane | For requirements that need classic networking, unavailable serverless features or validated exceptions |
| Classic | Customer Azure subscription, classic compute plane | Basic entry-level SQL workloads where required; fewer performance features |

Both Pro and Serverless have Photon and Predictive I/O. Serverless adds Intelligent Workload Management. All warehouse types have a workspace hostname and warehouse-specific HTTP path for client connectivity. See [the Power BI and client connectivity lab](databricks-client-connectivity-runbook.md).

**Create and configure a warehouse**

Workspace > SQL Warehouses > Create SQL warehouse. Select name and type, size, min/max cluster count, auto-stop and tags. To modify an existing warehouse, use its Edit action. Check the actual workspace's options and pricing. Pro and classic need Azure vCPU quota and customer subnet capacity; allow headroom for service reprovisioning and autoscaling.

![Official Databricks SQL warehouse configuration](https://learn.microsoft.com/en-us/azure/databricks/_static/images/compute/sql-warehouse-config.png)

[Source: Create a SQL warehouse](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create-sql-warehouse). Vendor example; actual UI may differ.

| Setting | Meaning / guidance |
|---|---|
| Cluster size | Per-cluster resources; typically 2X-Small through 4X-Large, with 5X-Large in Public Preview for Pro/Serverless. Benchmark representative workload before choosing; there is no universal smallest size recommendation. |
| Minimum clusters | Baseline while warehouse is running; one is a reasonable starting point for many workloads |
| Maximum clusters | Horizontal concurrency scale ceiling; measure queueing and query profile before increasing |
| Auto-stop Serverless | Default 10 minutes, UI minimum 5 minutes; API can configure 1 minute |
| Auto-stop Pro / Classic | Default 45 minutes, minimum 10 minutes; balance idle cost against slower restart |
| Statement timeout | Warehouse-level query timeout where supported; coordinate BI/ETL long-running requests |
| Tags | Business unit, environment, application and cost center |

A maximum cluster setting is not an absolute transient node cap: during periodic recycling, an old and replacement cluster can overlap. Confirm Azure capacity and actual cost. Auto-stop applies after inactivity; active queries or result fetching may keep a warehouse running.

**Warehouse permissions — current ACL model**

| Permission | Typical use |
|---|---|
| No permissions | No usable warehouse access |
| CAN VIEW | Authorized read-only support visibility, including supported monitoring and query history; cannot execute queries |
| CAN USE | BI/analyst groups and approved service principals; run queries |
| CAN MONITOR | Delegated troubleshooting/power users, including execution and query history/profile access |
| CAN MANAGE | Platform administrators responsible for configuration, lifecycle and ACL |
| IS OWNER | Owner permission; assigned automatically to creator, review ownership |

Use the warehouse menu > Permissions. Grant groups instead of individual users. CAN MONITOR is not a read-only role; grant CAN VIEW where appropriate and restrict exposure of query metadata. Warehouse ACLs are independent from SQL entitlements, catalog workspace binding and UC privileges. Validate with non-admins.

**Financial services operational cases**

| Scenario | Initial configuration (illustrative) | What to test and improve |
|---|---|---|
| Morning finance BI refresh and dashboard surge | Shared Serverless warehouse, Small or Medium after benchmark, min 1 / max 3, auto-stop 10 min | Measure p95 response, queue time, refresh and cost; increase max only for concurrency bottleneck |
| Monthly regulatory reporting / heavy individual SQL | Isolated warehouse if SLA or segregation requires; benchmark Medium/Large | Review spill, scan, joins and query plan; increase size only when resource-bound |
| Federated data source reachable only over approved classic hybrid route | Pro warehouse; min 1, bounded max and idle stop selected against cold-start SLA | Confirm private egress, database latency, Azure quota and data authorization |
| High-frequency classic jobs that cannot use serverless | On-demand warm pool with approved minimum idle and capacity | Compare ready time and cost per successful run; reduce unused warm VMs |
| Noncritical testing jobs | Separate spot worker pool with on-demand driver; or serverless if supported | Measure eviction/retry impact; do not apply to deadline-critical workloads without approval |

Avoid one warehouse per Power BI user. Shared warehouses can improve utilization, while separate warehouses may be justified for workloads with different isolation, SLA or cost allocation requirements. Compare query performance and full cost before/after a change.

**Runbook checks**

- Pool: authorized user can attach; unauthorized user cannot; pool capacity, idle TTL and node quota are recorded; supported runtime and driver allocation verified; warm-idle Azure cost tracked.
- Warehouse: approved BI group CAN USE, support visibility least privilege, unauthorized group denied; SQL query and refresh test; test single-query spill vs concurrency queue; verify auto-stop and billing tags.
- Operational evidence: monitor warehouse Running clusters, query history/profile, start/stop/scale events, and billing. Capture before/after cost and response time; do not claim savings before measurement.

Official references: [Pool creation and ACL](https://learn.microsoft.com/en-us/azure/databricks/compute/pool-index) · [Pool configuration](https://learn.microsoft.com/en-us/azure/databricks/compute/pools) · [Pool best practices](https://learn.microsoft.com/en-us/azure/databricks/compute/pool-best-practices) · [Warehouse types](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/warehouse-types) · [Warehouse settings and ACL](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create-sql-warehouse) · [Sizing and queuing](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/warehouse-behavior).

#### Financial services FinOps — prevent, measure, optimize

The platform engineer owns technical guardrails and operational remediation; the business unit and FinOps own cost allocation, budget and workload value. Optimize cost per successful business outcome while protecting production SLAs and security controls.

```mermaid
flowchart LR
  BU["BU owner + FinOps: budget, SLA and cost centre"] --> P["Platform engineer: compute policies, tags, quotas, auto-stop"]
  P --> C["Classic compute / serverless / SQL / jobs"]
  C --> DB["Databricks billing + query/job/compute system tables"]
  C --> AZ["Azure Cost Management: VM, disk, storage, network and shared services"]
  DB --> DASH["BU chargeback / anomaly dashboard / alerts"]
  AZ --> DASH
  DASH --> TRIAGE["Support: identify owner, cause and business impact"]
  TRIAGE --> OPT["Right-size, tune workload, remove idle usage, test"]
  OPT --> P
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class AZ,BU azure
  class DB,P,C,DASH,OPT dbx
```

| Platform area | Prevention / optimization | Operational evidence |
|---|---|---|
| Classic interactive | Restrict Personal and Unrestricted; enforce approved VM types, LTS, autoscale bounds, DBU/h, resource counts, idle termination | Policy compliance, node utilization, actual idle time, cluster ownership |
| Classic scheduled compute | Prefer jobs compute over leaving all-purpose clusters running for schedules; reuse only as justified; set job timeouts, bounded retries, concurrency and right-sized workers | Cost per successful run, retries, p95 duration, failure rate |
| Serverless notebooks/jobs/pipelines | Choose appropriately; attach serverless usage policy and tags to supported workloads; set job timeout, avoid excessive concurrency; evaluate performance mode / rate limits where supported | Billing by workload, identity, runtime, environment and tags |
| SQL warehouses | Set auto-stop, suitable size and maximum clusters; use Serverless where approved and benchmark; consolidate or isolate workloads based on concurrency and SLA | Queue time, execution/fetch time, idle/ready time, query history and cost per query |
| BI consumption | Optimize DirectQuery/Import choice, refresh frequency, query folding and aggregation; avoid excessive refreshes or runaway query fans | Power BI refresh history and query warehouse monitoring |
| Pools | Keep minimum idle instances low or zero where startup SLA allows; configure pool idle termination; delete unused pools after review | Idle Azure VM spend (idle pool instances are still billed by Azure) |
| Storage / network | Monitor data growth, redundant copies, logging retention, unnecessary cross-region transfers and inactive endpoints; apply approved retention rules | Azure cost by meter/resource, storage capacity, backup and retention obligations |
| Commitments / discounts | Finance and cloud owners evaluate reserved/savings plan capacity for eligible stable Azure compute and Databricks commitment discounts after baselining | Effective billed cost and utilization of commitments |

Never disable network isolation, audit logs, governance or required redundancy just to save money. Production month-end, reconciliation and regulatory workloads must remain protected by SLA-aware change control.

**1. Provision cost attribution up front**

Maintain generic tags such as `bu=finance`, `env=prd`, `cost_center=FIN-0001`, `application=ledger`, `owner_team=data-platform`. Use policy-fixed tags for classic compute, warehouse tags, and serverless usage policies for supported workloads. Confirm tags in actual usage records. Do not include personal or regulated data in tags. Historic records cannot gain tags retroactively; allocate untagged cost explicitly rather than dropping it.

**2. Configure two complementary budget systems**

- Databricks account console > Usage > Budgets > Create budget. Filter by workspace and resource tags; choose resource types All for standard compute. Enter monthly thresholds in USD and approved notification recipients. Example USD 10,000 monthly budget with notifications at 50%, 80%, 100% and 120%: USD 5,000, 8,000, 10,000 and 12,000. These thresholds are illustrative, not a recommendation based on measured cost.
- Azure portal > Cost Management > select subscription or approved resource scope > Budgets > Add. Set budget amount, actual and forecast notifications, and accountable owners. Separately analyze Azure VM/disk, storage, networking, firewall, private endpoints and monitoring costs.
- The ordinary budgets notify; they do not stop workloads automatically. Databricks has specialized blocking controls for some AI use cases, not general SQL/cluster budget blocking. Do not implement destructive automatic production shutdown at a threshold.
- Databricks bills and Azure billing views can overlap for Databricks charges. Reconcile against invoices and distinguish list-price estimates from actual effective negotiated charges. Avoid double counting; convert currencies consistently.

**3. Monitor usage and estimate cost with system tables**

Grant approved read access to the relevant system schemas/tables for the FinOps reporting identity. Create an AI/BI dashboard and SQL alerts using the following example queries. Treat missing tags as unallocated, include signed usage corrections, and distinguish SKU/unit metrics. These are read-only examples, not executed against a live account.

```sql
SELECT usage_date,
       workspace_id,
       coalesce(custom_tags['bu'], 'unallocated') AS business_unit,
       coalesce(custom_tags['env'], 'unallocated') AS environment,
       sku_name,
       SUM(usage_quantity) AS dbus
FROM system.billing.usage
WHERE usage_date >= date_sub(current_date(), 30)
  AND usage_unit = 'DBU'
GROUP BY 1, 2, 3, 4, 5
ORDER BY usage_date DESC, dbus DESC;
```

Estimate USD list cost using the effective price for each usage record. Check price currency, unmatched SKU/time ranges and workspace scoping; do not treat this as an invoice. Use the cost system table if approved and available (Beta, includes add-on costs).

```sql
SELECT u.workspace_id,
       coalesce(u.custom_tags['bu'], 'unallocated') AS business_unit,
       coalesce(u.custom_tags['env'], 'unallocated') AS environment,
       u.sku_name,
       SUM(u.usage_quantity * p.pricing.effective_list.default) AS estimated_usd
FROM system.billing.usage u
JOIN system.billing.list_prices p
  ON u.cloud = p.cloud
 AND u.sku_name = p.sku_name
 AND u.usage_unit = p.usage_unit
 AND u.usage_end_time >= p.price_start_time
 AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE u.usage_date >= date_sub(current_date(), 30)
  AND p.currency_code = 'USD'
GROUP BY 1, 2, 3, 4
ORDER BY estimated_usd DESC;
```

Drill down using:

| Table / source | What to review |
|---|---|
| `system.billing.usage` | SKU, workspace, workload metadata, tags and run-as identity where populated |
| `system.billing.list_prices` | Historical list prices and currency |
| `system.compute.node_timeline` | Classic CPU/memory utilization and node lifetimes where available |
| `system.compute.clusters` | Historical cluster settings and owner (join by workspace/cluster and relevant time) |
| `system.query.history` | SQL / supported query durations, queue and scan/fetch patterns, client identity |
| `system.compute.warehouse_events` | SQL warehouse start/stop and scale events |
| `system.lakeflow.job_run_timeline` | Job outcomes, duration and repeat failures |
| Azure Cost Analysis | Infrastructure bills, shared network, storage and other Azure charges |

System table availability and permissions may vary; do not expose raw query text or sensitive metadata to an unrestricted dashboard audience.

**4. Control newer serverless capabilities independently**

Serverless usage policies attribute usage, not impose a general spend ceiling. Serverless notebooks have a default interactive query timeout (documented as 2.5 hours); workspace admins can adjust it in Settings > Compute > Serverless interactive queries, and users can override it for a notebook. Validate the timeout and workload needs. Where approved, the Serverless Compute Rate Limit Beta can cap Spark executor autoscaling for supported jobs/pipelines through automated compute objects; each workload receives its own limit and it is not a monthly financial cap. Review availability, interactions and cost impact before enabling previews.

**5. Operate the cost incident workflow**

| Frequency | Platform engineer action |
|---|---|
| Daily | Review prior-day DBUs and list cost, budget thresholds, top workspaces/jobs/warehouses, untagged usage and anomalies |
| Weekly | Identify idle clusters, overly large nodes, retry storms, SQL query bottlenecks and unexpectedly persistent warehouses; agree remediation with owners |
| Monthly | Reconcile actual Azure and Databricks invoices, charge back to BUs, review approved exceptions and capacity needs |
| Quarterly | Review policies and access, lifecycle/upgrade plans, commitment utilization and unit-cost improvement |

For a spike: identify when and where it started, whether spend is justified (for example month-end), correlate with recent deployments and query/job run IDs, and confirm criticality. For approved non-prod idle resources, terminate through supported Databricks controls; do not directly delete VMs in the managed resource group. For PROD, coordinate with the incident owner before canceling jobs, stopping warehouses or changing capacity. Tune, retest SLA and security, compare before/after cost per successful run and document the outcome.

**6. Illustrative cost-saving cases**

| Scenario | Action | How to verify |
|---|---|---|
| 20 development clusters left idle two excess hours each on 22 workdays | Reduce idle termination to approved 15–30 minutes and restrict cluster count | 880 avoided cluster-hours; at an illustrative 5 DBU/h, 4,400 DBUs avoided plus eligible Azure VM cost. Use measured idle hours and rates for actual savings. |
| Finance overnight reconciliation executes on a permanently running shared cluster | Move scheduled runs to job compute or validated serverless; size by measured run duration | Compare successful-run cost and SLA, including startup and retries |
| BI team refreshes a large semantic model every 15 minutes without a freshness requirement | Agree refresh cadence and incremental strategy; optimize queries | Cost per refresh, freshness SLA, warehouse ready/fetch time |
| Risk modelling creates multiple oversized GPU clusters | Require Dedicated Power User policy, approved GPU family, per-user count and expiration of exception | Actual GPU utilization and model-training cost; do not replace necessary GPU workload with an incompatible resource |
| Repeated failures re-run full ingestion | Add checkpoints/idempotency, bounded retries, timeout and alerts | Fewer repeated compute hours and correct reconciliation counts |

Official sources: [Databricks cost management controls](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/) · [Cost system tables and example queries](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables) · [Account budgets](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/budgets) · [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies) · [Warehouse monitoring](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/monitor) · [Azure Cost Management budgets](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets).

### Lab 6A — Client connectivity and integration support


#### Study first — integration building blocks

| Concept | Meaning |
|---|---|
| Server hostname and HTTP path | Identify workspace endpoint and target SQL warehouse/compute API route |
| JDBC/ODBC, SQL REST, SDK | Driver- or API-based methods used by approved clients |
| OAuth U2M / M2M | Interactive user sign-in / non-human identity authentication |
| Ingress private link vs outbound data connectivity | Client-to-workspace and compute-to-source are distinct paths |
| Warehouse CAN USE and UC grants | Execution permission and data authorization separately |
| Import vs DirectQuery | Refreshes cached semantic model vs on-demand queries; identity and network may differ |
| CloudFetch | Result delivery path that can introduce additional network dependencies |

For each request identify source client, runtime identity, route/DNS, endpoint, connector, required permissions, result path and monitoring. See the [client study section](databricks-client-connectivity-runbook.md#0-study-first--client-connectivity-concepts).


[Open the Databricks client connectivity runbook](databricks-client-connectivity-runbook.md) for architecture diagrams, Power BI, Tableau, JDBC/ODBC, Python, dbt, SQL REST, ADF job invocation and external data connectivity. The request-to-closure procedure includes private network paths, SCIM/UC permissions, hostname and HTTP path handoff, CloudFetch, service identities and troubleshooting. Official Power BI connection screenshots are included.

### Lab 7 — Automation and operational acceptance


#### Study first — deployment and support controls

| Component | Meaning / practical verification |
|---|---|
| AzureRM and Databricks providers | Separate cloud and account/workspace IaC scopes; authenticate to each approved target |
| Terraform module / state / plan | Reusable infrastructure definition, managed-resource mapping, proposed changes; secure remote state and review drift |
| Workload federation / deployment principal | CI/CD access without long-lived secrets where supported; scope to target environment |
| Diagnostics / Azure Monitor / Log Analytics | Collect resource/platform telemetry; select supported categories and retention |
| Databricks system tables | Audit, billing, jobs and query evidence; authorize and scope queries |
| Budget / alert / incident | Cost visibility, condition notification, accountable response; not identical to permissions or automatic stop |
| Acceptance / rollback | Positive and negative tests, approved evidence, restore prior configuration without breaking dependencies |

Explain the release sequence: validate → plan → approval → apply → identity/network/data/compute checks → monitoring evidence → handover. No apply or infrastructure provisioning without approval.


[Monitoring configuration and official portal walkthroughs](07-operations.md#monitoring-implementation-official-portal-walkthroughs): Azure diagnostics, Log Analytics, networking, ADF, jobs, classic/serverless compute, SQL warehouses, audit and alert setup.

#### Operational acceptance gates

Record Terraform plan review, approved deployment identity, workspace network and DNS checks, identity provisioning and reconciliation (AIM and/or SCIM as approved), compute policy enforcement, Unity Catalog positive and negative access tests, and serverless billing attribution. Store sanitized evidence per environment; do not store secrets or actual network addresses. Mark each gate PASS, FAIL or NOT TESTED. Do not claim deployment acceptance until all mandatory gates pass.

Use Terraform modules for workspace, VNet/subnets, private endpoints, DNS zone groups/links, access connector, role assignments and supported Databricks account/workspace resources. Separate AzureRM, Databricks account and workspace provider configurations; use federated CI identities and protected remote state. Run fmt, validate, plan, peer review, approved apply and post-deployment tests. Never store credentials in code or state unnecessarily. Validate provider versions and resource support before implementation.

Capture positive/negative tests for DNS, private UI login, classic/serverless storage, Oracle connectivity, workspace assignments, UC grants/masks, compute restrictions, job run-as and billing tags. Review Azure Monitor, firewall logs and Databricks audit/system tables. For rollback, restore approved prior configuration via reviewed IaC change; avoid deleting shared DNS zones or endpoints.

### Visual completion checklist

| Lab | Official visual coverage | Remaining specific screens |
|---|---|---|
| 1 | VNet/subnet and Databricks Networking wizard | Current workspace Basics form |
| 2 | Generic endpoint wizard, Databricks browser authentication endpoint, DNS zone/link, resolver, peering | Separate UI/API endpoint form |
| 3 | NCC creation, endpoint approval, workspace attachment; account workspace permissions; metastore admin | Live workspace/metastore assignment evidence |
| 4 | Entra gallery, generic provisioning, provisioning logs, explicit workspace entitlements and migration check | Databricks-specific SCIM credential screen |
| 5 | Access Connector, IAM, storage credential, external location, UC grant dialogs, tags, ABAC masks and row filters | Live policy verification |
| 6 | Compute creation, classic policy definition/compliance, serverless usage policy, budget monitoring | Exact policy permissions modal and general compute budget creation screenshot |
| 7 | Written operational gates | Live execution evidence (not tested) |

Images are vendor documentation examples, not client infrastructure or deployment evidence. GitHub inline rendering has not yet been verified.

### Official screenshot-based practice references

- [Azure private DNS quickstart — portal screenshots](https://learn.microsoft.com/en-us/azure/dns/private-dns-getstarted-portal): VNet creation, address space and subnet configuration. Use our approved placeholder-based network design rather than copying vendor sample addresses.
- [Connect ADLS to Unity Catalog — illustrated external location form](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure): follow the Access Connector, managed identity, IAM, storage credential and external location sequence. The official external location screenshot shows storage type, URL and credential selection.
- [Account-level Entra SCIM configuration](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad): verified written instructions for Security > Identity provider setup and Entra enterprise application provisioning; screenshot not confirmed.

These links point to vendor documentation containing the indicated visual references or written steps. Existing mock-ups remain illustrative; official screenshot links are embedded above. Browser rendering still needs verification.
