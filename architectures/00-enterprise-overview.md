# 00 · Enterprise Azure Databricks platform — end-to-end topology

![00 · Enterprise Azure Databricks platform — end-to-end topology](../diagrams/00-overview.png)

[Vector SVG](../diagrams/00-overview.svg) · [Editable Draw.io](../diagrams/00-overview.drawio) · [All 12 architecture views](../README.md#12-architecture-views)


The [workspace managed resource group supplement (04B1)](04b1-workspace-resources.md) distinguishes the workspace-owned resources in the Azure subscription from the vendor control plane and the independent enterprise ADLS resource boundary. The core overview intentionally abstracts internal workspace storage.

## 1. Purpose and architecture decision

This is a private-by-design enterprise data platform reference. It brings ingestion, lake storage, Spark processing and governed analytics together, while separating shared connectivity, workload resources and Databricks-managed services. It is an architecture model, not a claim about a real company's environment. The following views progressively isolate each concern; deploy only the components required by the chosen compute and access model.

## 2. Read the diagram from left to right

| Diagram boundary / component | Responsibility | Design consequence |
|---|---|---|
| Enterprise network | Human clients, private databases, file shares and upstream APIs | Source owners control availability and credentials. Network and database authorization are independent. |
| ExpressRoute circuit and gateway | Private enterprise-to-Azure connectivity using private peering | Route propagation, capacity, failover and return path are network design decisions. Private transport alone does not guarantee encryption. |
| Connectivity subscription / hub VNet | Shared Azure Firewall, gateway and DNS resolution | Central platform/network team owns the approved transit, inspection and DNS patterns. |
| Workload subscription / spoke VNet | Customer-owned classic compute network | Dedicated Databricks host/container subnets; endpoint subnet distinct from delegated compute. |
| ADF and self-hosted integration runtime (SHIR) | Independently deployed ingestion control and execution | ADF orchestrates; SHIR executes eligible copy/connectivity activity in its own host/network. It is not a Databricks container. |
| Data resource group | ADLS Gen2 and Key Vault | Storage is a service outside the VNet; private endpoint NICs are inside a VNet. Key Vault protects secrets where required. |
| Databricks-managed control plane | Workspace UI/API, job and cluster orchestration, SCC relay | Service is not deployed as a VM in the customer's hub or workload spoke. |
| Unity Catalog (UC) | Data metadata, governance, grants and credential coordination | Governs supported workloads; data packets do not travel through the catalog. |
| Serverless compute plane | Managed processing network | Separate from classic subnets. Outbound private access requires its own supported setup such as NCC. |

The bold solid connectors indicate conceptual network/data traffic; dashed connectors indicate identity and authorization relationships; thin connectors indicate configuration or association. An arrow crossing subscription boundaries does not prove that a route, permission or private endpoint exists.

## 3. End-to-end flows

1. **Interactive access:** an enterprise engineer reaches the workspace through approved private connectivity and workspace front-end Private Link where configured. DNS resolves the workspace hostname; Entra authenticates the person; browser sign-in may require a separately configured regional browser-authentication endpoint. Workspace permissions determine permitted actions.
2. **Classic startup:** the control plane coordinates driver and worker creation in the customer-managed classic VNet. The compute plane initiates SCC over HTTPS; a back-end Private Link endpoint can make that control connection private. This does not automatically provide storage connectivity.
3. **Hybrid ingestion:** ADF submits eligible activity to an authorized SHIR host. The host reaches an approved source over an enterprise route, authenticates to the source, and copies to an authorized target using its configured data connection. A Databricks job can instead retrieve JDBC data directly from Spark when approved. These are alternative runtime paths.
4. **Lake processing:** authorized Spark runtime resolves the normal storage FQDN, reaches the DFS/Blob private endpoint, and reads or writes data directly to ADLS. For UC, the catalog evaluates privileges and coordinates scoped storage credentials. Legacy direct Spark OAuth is a separate, migration-oriented pattern.
5. **Serverless processing:** eligible compute runs on the provider-managed network. UC still checks data access. A regional NCC and approved serverless private endpoint rules provide a different private route to target storage. Customer classic NSGs and UDRs are not its firewall.

## 4. Architecture planes and control ownership

| Plane | Usual owner | Control or artifact |
|---|---|---|
| Identity and authorization | Identity/security and data governance teams | Entra groups, MFA/Conditional Access, PIM, Azure RBAC, UC grants |
| Azure management and deployment | Platform engineering | Management groups, policy, resource lifecycle, reviewed Terraform |
| Connectivity | Network engineering | IPAM, peering, ER, routes, firewall and private DNS |
| Databricks control | Databricks service + account/workspace administrators | Workspace/API, cluster policy, UC metadata, run-as configuration |
| Compute and data | Data engineering + platform | Classic runtime or serverless, ADLS permissions, data quality and workload SLOs |
| Operations | Platform and data service owners | Logs, alerts, incident runbooks, cost budgets, tested recovery |

## 5. Implementation and acceptance

Start with [hub and spoke](01-foundation.md), then establish [hybrid routes](01a-hybrid-routing.md), [network rules](02-network-paths.md), [DNS](02a-private-dns.md), and [identity](03-identity.md). Select one runtime: [legacy classic](01-legacy-classic.md), [UC classic](02-unity-classic.md), or [UC serverless](03-unity-serverless.md). Add [governance](05-governance.md), [deployment](06-deployment.md) and [operations](07-operations.md) before releasing workloads. Do not disable public endpoints before legitimate private clients, browser auth and compute dependencies are verified.

Acceptance evidence: correct DNS responses from each intended source, expected next hops, firewall allow/deny evidence, successful runtime startup, allowed and denied data-access tests, distinct deployment versus runtime principals, and delivered monitoring. See [validation status](../docs/validation.md); none of the live tests has yet been performed.

## 6. Architecture review and design decision questions

The following are realistic illustrative design-review scenarios, not observed client deployments. Select or revise the reference decision against the actual requirements and capture the evidence before approval.

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| A regulated enterprise ingests on-premises Oracle data and processes cloud-native Delta tables. Which compute model should each workload use? | Classic with VNet injection: customer network controls and hybrid integration, but more infrastructure operations. Serverless: less compute infrastructure to administer, but validate supported connectivity, features and policies. Mixed: more operating models to govern. | Use UC classic for workloads requiring the documented ExpressRoute and firewall inspection path; evaluate serverless for eligible cloud-native workloads. Keep legacy classic only for migration. | Workload/source inventory, data classification, feature and connectivity compatibility matrix, comparative cost and latency test. |
| An enterprise requires all production data access to be private. Which service endpoints must be private, and from which clients? | Private workspace ingress, classic back-end control connectivity, storage PEs and serverless outbound PEs are independent choices. Public endpoints restricted by service firewall may be acceptable for other workloads. | Map and approve each dependency individually; choose the private paths for sensitive production services. Establish DNS, browser authentication and supported egress before disabling public access. | Client-to-service flow inventory, reachable private DNS responses, positive/negative connectivity and authentication tests. |
| Several domains want to reuse the same connectivity and data platform. What should be centralized? | Shared hub/DNS/guardrails simplify standards but concentrate operational dependencies. Dedicated workload resources increase autonomy, isolation and cost. | Centralize connectivity and common policy; isolate workload environments, runtime identities and data. Assign ownership of each plane and define exception process. | Subscription and ownership map, service responsibility matrix, failure-domain review and cross-environment denial tests. |
| A source is available both through an on-premises integration runtime and from Spark. Where should ingestion execute? | ADF + SHIR for supported orchestrated copy and enterprise reachability; direct Spark JDBC for approved transformations/parallel reads; CDC or managed connector where source and workload support it. | Choose by latency, data volume, source load, connector support and ownership. Avoid duplicating ingestion paths without a documented purpose. | Source-team approval, throughput/recovery test, authentication model, operational owner, data freshness acceptance. |
| The business needs resilient and cost-controlled analytics. What level of redundancy and governance is appropriate? | Single region with tested recovery is simpler and may cost less. Additional regional capacity and replicated data can improve resilience but add cost, operational and residency constraints. | Define RTO/RPO and data residency first; choose topology and storage resiliency against those requirements. Document unresolved dependencies before approval. | Business SLOs, workload and network cost model, recovery plan and approved failure/recovery exercises. |

Record the chosen option, its rationale, consequences, open risks and validation owner using the [architecture decision record template](../docs/architecture-standards.md#architecture-decision-record-template). All decisions above remain proposed until reviewed against the target environment.

## Official references

- [Azure hub-and-spoke design](https://learn.microsoft.com/en-us/azure/networking/design-guide/hub-spoke)
- [Classic compute plane networking](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/)
- [Azure Databricks Private Link concepts](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/privatelink-concepts)
- [Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/)
