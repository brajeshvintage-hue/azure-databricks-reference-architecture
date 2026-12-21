# 04C · Serverless compute — Unity Catalog

![UC serverless networking and credentials](../diagrams/04c-uc-serverless.png)

[Vector SVG](../diagrams/04c-uc-serverless.svg) · [Editable Draw.io](../diagrams/04c-uc-serverless.drawio) · [All 12 architecture views](../README.md#12-architecture-views)


**Workspace-owned storage is distinct from enterprise ADLS:** See [04B1](04b1-workspace-resources.md) for the classic workspace managed-resource pattern. An automatic workspace connector does not establish private serverless egress to enterprise storage; evaluate workspace storage firewall/NCC support and enterprise endpoints independently. A serverless workspace has a different default storage model.

## Purpose and reading the diagram

Use eligible Databricks-managed serverless workloads while retaining private client access and private storage connectivity. This is a separate compute/network model; it is not a third customer-delegated subnet or an extension of the classic hub firewall path.

| Diagram element | Role |
|---|---|
| Customer access network/transit VNet | Private workspace user/API access through the supported front-end endpoint; DNS and browser authentication remain separate design requirements. |
| Databricks control plane | Workspace/API service and orchestration. |
| Unity Catalog | Data object visibility and privileges, credential and external location metadata. |
| Regional NCC | Account-level regional configuration attached to authorized workspaces. Requests managed private connectivity through endpoint rules. NCC is not a router or firewall packet hop. |
| Serverless compute plane | Databricks-managed processing network, outside the customer's classic VNet. Configure supported serverless egress/network policy. |
| NCC-managed private endpoint | Provider-managed endpoint request to a supported Azure resource/subresource. Customer resource owner must approve it. |
| Azure resource approval | Owner verifies and approves the intended connection. Does not assign data role or UC grant. |
| Access Connector MI | Identity association for UC storage credential. Does not forward network traffic. |
| ADLS Gen2 | Data service; receives private serverless traffic and evaluates appropriate authorization. |

### Trace control, configuration and data separately

- **Inbound:** private user reaches workspace through front-end Private Link, with DNS and Entra access. This is independent from serverless egress.
- **Configuration:** account admin creates regional NCC, attaches target workspace, requests supported resource/subresource PEs. Azure owner reviews the pending connection. Once approved and the rule reaches an established state, the supported serverless flow has private connectivity. No general VNet peering or arbitrary route is created by NCC.
- **Identity:** job or user request is evaluated by UC. The storage credential references the Access Connector identity with minimum required data scope; PE approval and storage privileges are independent layers.
- **Data:** serverless runtime connects to the target using the NCC-managed private endpoint. It does not traverse the classic customer host/container subnets or their NSGs/UDRs by default. The Access Connector is not in the packet path.

For storage, request Blob/DFS subresources as required by actual workload (some supported features require both). Check current premium/region/resource/compute eligibility, endpoint caps and egress policy capability. Direct on-premises connectivity is not inferred from a customer ExpressRoute; evaluate documented connectivity options such as Private Link service for eligible VNet resources, or keep the workload on classic compute.

## Design decisions and flow

- Serverless compute for supported SQL warehouses, notebooks, jobs and pipelines runs in Databricks-managed infrastructure, not in your VNet-injected classic subnets. Customer NSGs/UDRs do not directly govern that compute. Inbound workspace access is a separate concern.
- UC governance and a supported storage credential (managed identity via Access Connector is preferred; review SPN restrictions for selected serverless workload) still authorize storage access. Vending temporary scoped credentials is independent of the network path.
- An account-level, regional Network Connectivity Configuration (NCC) associated with the workspace configures supported serverless networking. For private egress to ADLS, add appropriate private endpoint rules (DFS and Blob when required), approve the connection on the target and allow provisioning to complete. These are not the same customer-VNet private endpoints as classic. Follow current region, workspace SKU, compute and resource type requirements.
- Configure supported serverless network policies to limit egress destinations. Do not assume customer Azure Firewall is in the serverless path or that arbitrary on-premises connectivity via ExpressRoute works. Review documented supported private connectivity for non-storage resources and restrictions; classic may remain appropriate for hybrid requirements.

### Portal/lab

1. Databricks account console → Cloud resources / Network connectivity configurations → create NCC in workspace region; attach workspace.
2. Create private endpoint rules for target storage resource IDs and subresources required. Azure storage Networking → Private endpoint connections → approve pending connection. Wait for ready/established status.
3. Configure UC credential and external location, grants or managed storage. Choose an eligible serverless workload.
4. Configure egress policy supported for the account/workspace; test blocked destinations and approved paths. Verify serverless storage firewall configuration following product guidance before disabling public paths.

### Validation and limitations

Inspect NCC attachment, endpoint status, storage endpoint approval, supported region/features and effective egress policy. Run a small non-sensitive test only in a sanctioned lab; verify UC allow/deny tests and audit records. Compare serverless cost/latency and classic hybrid requirements. A customer's front-end workspace private link does not imply serverless storage private egress. No serverless resources have been created here.

## Acceptance and troubleshooting walkthrough

| Symptom | Check first |
|---|---|
| Workspace GUI usable but serverless to lake times out | Regional NCC attachment, PE status, target storage subresource, network policy. Front-end access is not proof of serverless private egress. |
| Endpoint rule pending | Resource owner approval and correct resource ID/subresource; ensure policy permits the desired request. |
| Rule established but ADLS returns 403 | Storage network restrictions and actual UC storage credential/Azure data authorization; PE approval does not grant a role. |
| UC rejects query | Workspace binding, catalog/schema/object privileges, run-as identity, supported compute and credential type. |
| Legacy JDBC workload requires private enterprise network | Verify supported private connectivity option and source requirements; compare classic hybrid route instead of assuming NCC can use customer ER. |

In an approved lab compare authorized read, denied privilege and disallowed egress tests on actual serverless compute, with logs and endpoint status. Compare classic/serverless workload performance, feature support, endpoint/network costs, DBUs, workload isolation and operational responsibilities. Decide per workload, not solely by cost or deployment simplicity.

## Architecture review and design decision questions

The following are realistic illustrative design-review scenarios, not observed client deployments. Select or revise the reference decision against the actual requirements and capture the evidence before approval.

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| A new analytics workload has no on-premises dependencies. Should it be serverless or classic? | Serverless reduces customer compute infrastructure operation but has supported-feature, networking and cost considerations; classic supports customer-controlled network topology and broader workload-specific configuration with added operations. | Choose serverless when required features, private dependencies, policy, performance and total cost are confirmed. Keep classic for needs that are not supported by the managed model. | Workload eligibility, connectivity matrix, latency/throughput and end-to-end cost comparison. |
| A team wants all serverless traffic to pass through the customer hub Azure Firewall. Is that the correct architecture? | Classic can use customer UDR/firewall inspection; serverless operates in managed network and requires its own supported network policy/private endpoint controls. A supported private connectivity design may meet particular internal-source requirements. | Do not assume customer classic NSGs/UDRs or ER apply to serverless. If mandatory inspection cannot be demonstrated with supported serverless controls, choose classic or review requirements with security. | Supported serverless egress controls, documented source paths, allow/deny tests and security acceptance. |
| Many workspaces in one region access shared storage. Should the NCC be shared or separated by environment/trust boundary? | Shared regional NCC reduces duplicated endpoint management but can enlarge network reach; independent NCC configurations provide different connectivity ownership and isolation at additional cost/limits. | Bind only approved workspaces; separate sensitive production trust boundaries when required. Evaluate regional compatibility, quotas and shared resource access before reuse. | NCC-to-workspace mapping, endpoint resource inventory, region/limit review and cross-environment access tests. |
| A storage PE request reaches established state but the job still receives 403. Should networking or data governance be changed? | Endpoint approval establishes a network path; UC privileges and Azure storage authorization establish data access. Broad direct storage grants might bypass intended controls. | Validate the correct Blob/DFS subresource, network policy and service error first; then validate run-as, catalog bindings, location, credential and scoped storage permissions independently. | NCC rule/approval status, authorized and denied UC queries, credential scope and service error evidence. |
| An internal application is reachable from classic through ExpressRoute. Can the same source be exposed to serverless? | Use classic hybrid connectivity; consider a documented serverless private connectivity pattern to eligible internal resources where supported; redesign ingestion to land in governed ADLS for downstream serverless processing. | Select based on source type, approvals, supported connectivity, freshness and cost. Do not expose private enterprise services publicly merely to enable serverless access. | Connectivity support confirmation and source owner/security review, proof of successful private access or staged ingestion and denied unapproved egress. |

Record the chosen option, its rationale, consequences, open risks and validation owner using the [architecture decision record template](../docs/architecture-standards.md#architecture-decision-record-template). All decisions above remain proposed until reviewed against the target environment.

Related: [UC classic](02-unity-classic.md), [private DNS](02a-private-dns.md), [identity](03-identity.md), [deployment](06-deployment.md).

## Official references

- [Serverless private connectivity](https://learn.microsoft.com/azure/databricks/security/network/serverless-network-security/serverless-private-link)
- [Serverless network policies](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/network-policies)
- [Azure cloud storage setup](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure)
- [UC storage credentials](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)

For eligible hybrid connectivity, evaluate [private connectivity to an internal VNet via supported Private Link service design](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/pl-to-internal-network), including quotas and pricing.
