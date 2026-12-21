# 04A · Classic compute — Hive metastore and legacy access

Historical pattern for migration analysis, not recommended for new deployments.

![Legacy classic compute](../diagrams/04a-legacy-classic.png)

[Vector SVG](../diagrams/04a-legacy-classic.svg) · [Editable Draw.io](../diagrams/04a-legacy-classic.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## Purpose and reading the diagram

Explain an existing Hive-metastore and legacy Spark OAuth configuration so that an engineer can identify its authentication and network paths during migration to Unity Catalog. This is deliberately a historical architecture, not a recommended greenfield setup.

| Diagram element | Role |
|---|---|
| Databricks-managed workspace UI/API | Users or schedulers submit commands and jobs to the control plane. Their access is separate from storage authorization. |
| SCC relay | Cluster-initiated control channel to managed services. Back-end Private Link is illustrated; SCC and Private Link are different settings. |
| Hive metastore | Resolves names, schema and table locations; it does not store data or mint the Azure OAuth token. |
| Customer Azure workload and spoke | Dedicated VNet-injected host and container subnets. Driver coordinates execution; workers process data. |
| Private endpoint subnet | UI/API inbound, optional classic back-end endpoint, and storage DFS/Blob endpoints. Different purposes even if placed in approved shared endpoint subnet. |
| Service principal | Runtime application identity registered in Entra; obtains appropriate access token using approved client credentials. |
| Key Vault | Protects the legacy secret. Integration and secret scope permissions must be established independently. |
| ADLS Gen2 | Stores data files; evaluates storage network access and authorization. |

### Trace the three distinct paths

- **Workspace and orchestration:** approved client → private UI/API endpoint → managed workspace. Browser SSO may need separate regional browser authentication. The driver/workers initiate SCC over HTTPS; the example depicts an appropriate back-end PE for the classic control path. The control plane does not open public inbound ports on SCC-enabled VMs.
- **Metadata and credential:** Spark resolves the Hive table metadata, retrieves any needed SPN secret through the supported secret scope, and independently authenticates with Entra for storage. The diagram's credential association does not imply that Hive or Key Vault relays data.
- **Storage traffic:** from Spark runtime through approved DNS/NSG/routing to the applicable DFS or Blob endpoint, then ADLS. The two endpoints serve different subresources; the runtime does not need to forward every packet from one endpoint to the other. Azure evaluates the SPN token and data role/ACL. For direct access or mounts, govern access to compute and secret scope as well as storage.

## Flow and design decisions

1. User or job identity authenticates to the workspace; Databricks control plane orchestrates classic compute in customer VNet. Hive metastore resolves table metadata, not OAuth tokens or storage authorization.
2. Driver and workers execute Spark. Legacy direct ABFSS or DBFS mount configuration can use SPN OAuth (client ID, tenant, secret retrieved securely), SAS or account key as supported. Credential passthrough uses the user's identity on supported legacy compute; treat it as deprecated. DBFS mounts and root are deprecated; availability depends on workspace and runtime.
3. For SPN OAuth the runtime obtains an Entra token and sends it to ADLS. Azure Storage evaluates data-plane roles/ACLs. SAS and keys use different authorization models; Hive table permissions do not substitute for storage authorization. Do not call a service principal a system-assigned managed identity.
4. Network/data path is separate: runtime → DNS/routing/NSG → private DFS/Blob endpoints → ADLS storage. It need not traverse Key Vault, Hive or Entra on each data packet.

Example legacy Spark properties (illustrative only; no values or secrets):
```text
spark.hadoop.fs.azure.account.auth.type.<storage>.dfs.core.windows.net OAuth
spark.hadoop.fs.azure.account.oauth.provider.type.<storage>.dfs.core.windows.net org.apache.hadoop.fs.azurebfs.oauth2.ClientCredsTokenProvider
spark.hadoop.fs.azure.account.oauth2.client.id.<storage>.dfs.core.windows.net <application-id>
spark.hadoop.fs.azure.account.oauth2.client.secret.<storage>.dfs.core.windows.net {{secrets/<scope>/<secret-name>}}
spark.hadoop.fs.azure.account.oauth2.client.endpoint.<storage>.dfs.core.windows.net https://login.microsoftonline.com/<tenant-id>/oauth2/token
```

## Portal/lab sequence

Provision classic workspace with two delegated subnets, SCC, storage private endpoints/DNS. Create dedicated SPN, assign data role at minimum scope, store secret in approved scope. Compute → applicable legacy policy/access mode → Advanced options → Spark config. Use a test path with non-sensitive sample data. Resolve table metadata separately; inspect mount dependencies without revealing credentials.

## Validation and limitations

Test DNS, TCP 443, token acquisition and authorization separately (read/write only against approved lab location), then negative access with unauthorized identity. Rotate or retire secret; do not publish it or grant unrestricted cluster access. Legacy direct access may bypass UC governance. Migrate mounts/table locations and cluster settings to UC external locations, privileges and supported compute; avoid new mounts.

## Diagnostic and migration checklist

| Symptom | Verify |
|---|---|
| Cluster startup fails | Subnet capacity, SCC dependency reachability, workspace settings and platform-required rules. |
| Table resolves but data fails | Table location, runtime path, DNS and storage connectivity, credential and permissions. Metastore success does not prove storage access. |
| OAuth fails | Correct tenant, app identity, secret scope authorization and secret lifecycle; never print secret/token. |
| Storage returns 403 | Service network settings, applicable SPN data role/ACL, credential type and storage response error code. |
| Migration to UC changes behavior | Ownership, location/credential registrations, supported compute, job principal, grants and direct-storage bypass. |

Inventory all legacy mounts, Spark properties, secrets, external paths and principals; classify consumers and dependencies. Prepare approved UC external locations and identities, migrate a limited dataset and compare permissions/outputs, roll out workload by workload, and retire secrets or excessive direct data roles when no consumers remain. Maintain a tested recovery path and do not publish actual source endpoints or credentials.

## Architecture review and design decision questions

The following are realistic illustrative design-review scenarios, not observed client deployments. Select or revise the reference decision against the actual requirements and capture the evidence before approval.

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| An existing Hive-metastore workload uses Spark OAuth credentials and must keep running. Retain legacy access or migrate to UC? | Retain temporarily for unsupported dependencies/continuity but carry secret and bypass risk; migrate eligible tables/jobs to UC for governed privileges and storage credential management, requiring compatibility testing. | Use legacy pattern only as a controlled transition; inventory dependencies, prioritize migration by risk and business impact, and decommission unused direct credentials after cutover. | Mount/table/job inventory, compatibility matrix, staged migration and rollback/reconciliation results. |
| A Hive table points to ADLS via ABFSS. Should the workload access storage with a service principal, SAS/shared key, or a governed credential? | Legacy OAuth SPN supports scoped Entra permissions but needs credential management; SAS/shared keys can create broader or difficult-to-govern access; UC-governed credentials eliminate many direct access dependencies when supported. | For required legacy OAuth, use minimum approved scope and managed secret access. Avoid shared keys and broad tokens; target UC rather than expanding legacy access. | Identity and storage role/ACL inventory, secret or token lifecycle, allowed paths and unauthorized direct read test. |
| Cluster startup and storage reads have different failures. How should the network design distinguish control and data planes? | SCC with supported classic control-plane connectivity and separate data routes; Private Link may be chosen for inbound/back-end/storage according to requirements. A single private endpoint does not cover all flows. | Retain supported SCC and VNet injection baseline; explicitly decide each Private Link path and approved egress. Keep Hive metadata, token acquisition and ADLS traffic separate. | DNS/control and storage dependency map, cluster start check, authorized storage operation and targeted deny tests. |
| A shared cluster hosts many legacy jobs. How should workload identity and secret visibility be isolated? | Shared compute reduces overhead but can increase exposure to credentials/data; dedicated job compute and restrictive cluster/secret permissions increase isolation and may increase cost. | Limit shared legacy compute to compatible trusted workloads; use separate job identities, approved access-mode policy and tightly scoped secrets. Move governed workloads to UC-compatible compute. | Compute permissions, secret scope access review, job run-as inventory and credential visibility test. |
| During migration, the business needs continuity and equivalent data outputs. How should cutover be approved? | Big-bang migration is faster to complete but has higher outage/blast radius; staged coexistence and domain-by-domain cutover allow comparison but risk duplicated access paths during transition. | Use staged, time-boxed migration with explicit table ownership, grant and location mappings; compare results and access, then remove obsolete paths. | Validated table/permission reconciliation, rollback plan, output/freshness checks, exception expiry and owner sign-off. |

Record the chosen option, its rationale, consequences, open risks and validation owner using the [architecture decision record template](../docs/architecture-standards.md#architecture-decision-record-template). All decisions above remain proposed until reviewed against the target environment.

Related: [network paths](02-network-paths.md), [private DNS](02a-private-dns.md), [identity](03-identity.md), [UC classic](02-unity-classic.md).

## Official references

- [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
- [Legacy Azure storage connectivity](https://learn.microsoft.com/en-us/azure/databricks/connect/storage/azure-storage)
- [DBFS and mounts deprecation](https://learn.microsoft.com/en-us/azure/databricks/dbfs/)
