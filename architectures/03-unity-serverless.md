# 04C · Serverless compute — Unity Catalog

![UC serverless networking and credentials](../diagrams/04c-uc-serverless.png)

[Vector SVG](../diagrams/04c-uc-serverless.svg) · [Editable Draw.io](../diagrams/04c-uc-serverless.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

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

## Architect interview explanation

"With serverless, Databricks operates the compute network. I control customer-side workspace access separately, and use the regional account-level NCC plus supported endpoint approval and egress rules for private outbound connectivity. Unity Catalog offers the governance layer and the storage credential provides identity. I don't claim that Azure Firewall, UDRs or NSGs from a classic spoke directly govern the managed runtime."

Related: [UC classic](02-unity-classic.md), [private DNS](02a-private-dns.md), [identity](03-identity.md), [deployment](06-deployment.md).

## Official references

- [Serverless private connectivity](https://learn.microsoft.com/azure/databricks/security/network/serverless-network-security/serverless-private-link)
- [Serverless network policies](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/network-policies)
- [Azure cloud storage setup](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure)
- [UC storage credentials](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)

For eligible hybrid connectivity, evaluate [private connectivity to an internal VNet via supported Private Link service design](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/pl-to-internal-network), including quotas and pricing.
