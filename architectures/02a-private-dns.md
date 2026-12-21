# 02A · Private endpoints, hybrid DNS and workspace connectivity

![02A · Private endpoints, hybrid DNS and workspace connectivity](../diagrams/02a-private-dns.png)

[Vector SVG](../diagrams/02a-private-dns.svg) · [Editable Draw.io](../diagrams/02a-private-dns.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Private Link is useful only if approved clients resolve the intended service names to the intended private IPs and can reach those IPs. Use a shared DNS strategy rather than manually changing application URLs or scattering conflicting private zones. This diagram separates the DNS control path (thin connections) from HTTPS traffic (thick connections).

## 2. Component roles

| Diagram element | Purpose |
|---|---|
| Enterprise/private client | Queries the normal service FQDN; must have connectivity and data authorization for actual use. |
| Enterprise DNS | Conditional forwarding for relevant Azure public service suffixes to an approved Azure DNS resolution path. |
| Hub inbound Private Resolver endpoint | Reachable private IP receiving DNS queries; separate delegated subnet. It resolves using zones available to its VNet. |
| Private DNS zone / records | Map Private Link names to endpoint IPs, typically maintained by private endpoint DNS zone groups. |
| Spoke classic workload | Resolves names using the approved Azure DNS or custom DNS path. Peering does not automatically link a zone. |
| DFS PE and Blob PE | Distinct private endpoints for ADLS Gen2 subresources, approved by storage owner. |
| ADLS Gen2 storage | Receives requests via service Private Link after DNS resolution and TLS; checks identity/authorization. |

## 3. DNS lookup versus actual data flow

1. The enterprise client requests STORAGE_NAME.dfs.core.windows.net. Conditional forwarding routes the relevant Azure public service domain to the reachable hub resolver rather than flat-file host overrides.
2. Azure DNS resolves the service name through its Private Link alias/record chain when the correct private zone is available. The zone record must identify the intended DFS endpoint address. Blob lookup follows its own zone.
3. Classic compute resolves through its VNet's linked zones or centralized custom DNS. For Azure Private Resolver inbound resolution, link the private zones to the resolver's VNet; for direct Azure DNS resolution, link appropriate client VNets. Design outbound resolver forwarding to the enterprise for private database names if required.
4. Application HTTPS goes directly toward the resolved PE according to effective routes and NSGs. The DNS resolver is not in the HTTPS data path. The private endpoint does not itself confer a storage data role.
5. Use the normal service FQDN and TLS hostname; do not typically replace it with a direct IP or an internal Private Link alias in application configuration.

| Service | Normal FQDN pattern / subresource | Private DNS zone |
|---|---|---|
| ADLS Gen2 | STORAGE_NAME.dfs.core.windows.net / dfs | privatelink.dfs.core.windows.net |
| Blob Storage | STORAGE_NAME.blob.core.windows.net / blob | privatelink.blob.core.windows.net |
| Key Vault (if private access is needed) | VAULT_NAME.vault.azure.net / vault | privatelink.vaultcore.azure.net |
| Databricks workspace | Actual workspace URL / databricks_ui_api | privatelink.azuredatabricks.net (follow regional documented design) |

Some ADLS operations use both Blob and DFS endpoints; verify both. For Databricks, distinguish front-end user/API access, regional browser-authentication endpoints, and classic compute-to-control-plane back-end Private Link. A front-end endpoint alone will not privatize the back-end. Serverless-to-storage Private Link uses NCC rather than the classic endpoint subnet and its DNS setup.

## 4. Implementation sequence

- Design one authoritative zone strategy per relevant resolution scope; avoid duplicate competing zone instances in peered networks. Reserve resolver and PE subnet capacity.
- Storage → Networking → Private endpoints: create and approve appropriate dfs/blob connections. Associate the correct private DNS zone group; verify records. Add Key Vault or workspace endpoints only as required.
- Private DNS zones → Virtual network links: link intended resolution networks. Configure Private Resolver inbound endpoint and enterprise conditional forwarders for the documented relevant public zones; verify UDP/TCP DNS reachability. Configure outbound resolver/ruleset only if the Azure-to-enterprise DNS strategy requires it.
- Configure the workspace UI/API and browser-authentication Private Link and DNS according to regional product guidance. For back-end private connectivity, configure the appropriate classic endpoint and required workspace settings. Review potential DNS conflicts between front- and back-end contexts.
- Before disabling public access, test from enterprise hosts, private deployment runners and actual classic compute. Confirm required workspace browser redirects, API access, and Blob/DFS connectivity.

## 5. Acceptance and troubleshooting

Use an authorized DNS tool (nslookup/dig) with symbolic FQDNs substituted in the lab. Record resolver queried, CNAME chain and whether it resolves to the intended PE. Compare PE IP and connection approval in Azure. Perform TLS/TCP connectivity test plus a scoped storage access test. Never treat successful name resolution alone as proof of connectivity or authorization.

If laptop succeeds but Spark fails, compare DNS servers and zone visibility from that runtime. If FQDN returns a public address, check forwarders, links and records before changing NSGs. If DNS resolves privately but TCP times out, inspect endpoint approval, NSG/route/firewall and return path. If service returns 403, examine the service error code, credential, RBAC/ACL and storage network restrictions. If browser fails while REST succeeds, inspect browser-authentication endpoint, redirect DNS and Entra Conditional Access.

## 6. Architecture review and design decision questions

The following are realistic illustrative design-review scenarios, not observed client deployments. Select or revise the reference decision against the actual requirements and capture the evidence before approval.

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| Several spokes must resolve the same private storage account. Should each team create its own private DNS zone or consume a shared zone? | Shared authoritative zone supports consistent responses and central ownership; distributed zones can provide isolation but may create conflicting records if connected resolution scopes overlap. | Use a central zone/link strategy for shared resolution, with clear record lifecycle ownership. Use separate resolution scopes only where intentionally designed and tested. | Zone/link inventory, endpoint record ownership, lookup results from each workload and approved enterprise client. |
| Corporate users and Spark both need private endpoints. Should DNS be resolved using Azure Private Resolver or a self-managed DNS forwarder? | Managed resolver reduces VM maintenance where supported; existing approved DNS servers/forwarders may fit established enterprise policy but need availability, patching and monitoring. | Use the enterprise-standard resolver pattern; conditional forwarding must reach the resolver VNet with correct zone visibility. Avoid per-host DNS workarounds. | Conditional forwarder configuration, VNet links, DNS UDP/TCP reachability and representative client lookups. |
| ADLS filesystem operations work but some blob operations fail. Which endpoint subresources and DNS records are needed? | DFS-only may cover a limited operation set; separate DFS and Blob PEs cover operations requiring both but increase endpoint and zone management. | For the illustrated ADLS Gen2 platform, plan both required subresources and test the actual SDK/operations. Disable public access only after intended clients work privately. | DFS and Blob endpoint connection state, corresponding zone records and scoped read/write test. |
| Workspace API calls work but browser SSO fails. How should front-end, back-end and browser authentication endpoints be designed? | Front-end UI/API endpoint supports intended client access; classic back-end secures compute-control connectivity; browser authentication is an additional regional design dependency. Placement and DNS ownership must be reviewed independently. | Design and test each connection according to workspace/region needs, including browser authentication when required; do not assume one endpoint satisfies every path. | Workspace URL and browser-redirect DNS from user network, API and SSO test, cluster startup and private back-end verification. |
| An endpoint is replaced or a workspace is moved. How should DNS record changes be controlled? | Manual records can support exceptional setups but risk stale mappings; managed zone groups simplify lifecycle where supported but require coordinated ownership. | Prefer supported automated record association, inventory dependent clients and plan change/recovery windows. Keep normal resource FQDNs in application configuration. | Record replacement/rollback plan, stale-record detection, client resolution and service authorization checks. |

Record the chosen option, its rationale, consequences, open risks and validation owner using the [architecture decision record template](../docs/architecture-standards.md#architecture-decision-record-template). All decisions above remain proposed until reviewed against the target environment.

## Official references

- [Private DNS integration scenarios](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns-integration)
- [Private Resolver for on-premises workloads](https://learn.microsoft.com/en-us/azure/private-link/tutorial-dns-on-premises-private-resolver)
- [Private endpoint DNS zone values](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns)
- [Storage private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)
- [Databricks Private Link concepts](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/privatelink-concepts)
