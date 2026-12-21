# 04B1 · Databricks workspace provisioning and managed resources

![Workspace-managed resources and enterprise storage boundaries](../diagrams/04b1-workspace-resources.png)

[Vector SVG](../diagrams/04b1-workspace-resources.svg) · [Editable Draw.io](../diagrams/04b1-workspace-resources.drawio) · [Core view 04B](02-unity-classic.md)

## 1. Purpose and ownership boundary

When an Azure Databricks classic workspace is created, Azure Databricks provisions supporting resources in a managed resource group in the customer subscription. This group is **not** the Databricks-managed control plane and is **not** the enterprise data lake. Resource composition varies by workspace configuration, provisioning path, feature enablement and compute lifecycle. The diagram illustrates a possible configuration, not a mandatory four-resource inventory or a deployed environment.

The workspace catalog created when Unity Catalog is automatically enabled can use workspace-managed storage. Separately configured enterprise catalogs can use independently managed storage for data products. A regional metastore is not necessarily dedicated to the workspace or stored in its storage account. The diagram focuses on provisioning and identity associations; see [04B](02-unity-classic.md) for the actual compute-to-storage network path and [04C](03-unity-serverless.md) for serverless connectivity.

| Azure resource | Role | Verification |
|---|---|---|
| Workspace storage account | Internal workspace data, DBFS root where present, and workspace catalog storage where applicable. | Inspect workspace managed resource group and storage containers. |
| Workspace managed identity (often named `dbmanagedidentity`) | A user-assigned workspace-support identity can appear in the managed resource group. Do not presume its operations, role assignments or association with the UC credential. | Inspect resource type, associated resources and Azure role assignments. |
| Workspace `unity-catalog-access-connector` | In the documented automatic enablement pattern, the connector is provisioned with a managed identity and a storage data role on workspace-managed storage. The diagram uses a system-assigned identity as an illustrative choice; check the actual connector identity type. | Compare connector principal with IAM roles, scope and UC credential. |
| Event Grid system topic (if present) | Represents Azure storage events and delivers them to configured subscribers. Azure Databricks managed file events can use Event Grid and Azure Storage Queues for file discovery. | Inspect source resource, event subscriptions, filters and destination. Presence alone does not establish an Auto Loader dependency. |

## 2. Workspace storage anatomy

Azure Databricks documents three categories of workspace storage: internal system data, legacy DBFS root and (where automatically provisioned) workspace catalog storage. Internal containers can include names such as `jobs`, `logs`, `meta` or `ephemeral`; their exact private implementation and contents are not a supported configuration contract. Azure Storage may also expose service-specific logging containers such as `$logs`.

The `unity-catalog-storage` container is described by Databricks for the automatic workspace catalog configuration. Do not treat it as the enterprise data lake by default. Use Catalog Explorer to identify the catalog storage root and credential association. A container's private anonymous access setting is independent of public network access, appropriately scoped Azure data authorization, firewall configuration and private endpoint reachability.

**Do not delete, independently recreate or directly manipulate workspace-managed storage or internal resources.** Use supported Azure Databricks configuration mechanisms. Workspace storage is required for workspace operations, and deletion can make the workspace unrecoverable. DBFS root and mounts are deprecated for new production data.

## 3. Automatic Unity Catalog versus enterprise provisioning

| Concern | Workspace catalog (automatic enablement pattern) | Enterprise data catalog (reference pattern) |
|---|---|---|
| Catalog | Default workspace catalog; verify actual binding and grants | Domain/environment-owned catalogs with deliberate workspace bindings |
| Storage | Workspace-managed storage, dedicated UC container | Independently managed ADLS accounts/containers and approved paths |
| Credential | Automatically configured credential and Access Connector in documented pattern | Explicitly created or referenced storage credential and approved Access Connector MI |
| Lifecycle | Dependent on workspace-managed resources | Independent from individual workspace lifecycle |
| Authorization | UC object grants and credential's Azure data authorization | UC object grants, scoped credential data authorization, environment/domain isolation |

When the automatic enablement pattern applies, Databricks provisions the workspace catalog, storage credential and external location backing its managed storage. Verify the actual mapping; a connector resource in the managed group does not prove that it has enterprise ADLS access. The built-in workspace UAMI is not implicitly the Access Connector's principal. A connector can have a system-assigned identity or an explicitly associated user-assigned identity; in the latter case the credential may need the UAMI resource ID as well.

Enterprise data access can use a separately provisioned connector to enforce lifecycle and scope boundaries. Reuse an already approved connector only if the identity, workload support, ownership and separation requirements allow it. Physical data requests go from supported compute to storage, over the appropriate network path; UC and the Access Connector govern authorization and are not packet-forwarding proxies.

## 4. File notifications and network controls

For a managed file-events setup using Azure Storage, an event subscription forwards file change notifications from Event Grid to a storage queue. The Databricks file-events service consumes file path metadata; file contents are not carried through Event Grid. Auto Loader can use managed file events for efficient detection of arriving files. Other Event Grid subscribers and event triggers are possible; inspect rather than infer the destination. A storage queue is a storage-account subresource, not necessarily a separately listed resource in the resource group.

Workspace storage is a separate network dependency from enterprise storage. Review supported workspace storage firewall and private endpoint configurations, including classic/serverless and client access as applicable. Do not confuse workspace front-end Private Link, workspace storage firewall and enterprise ADLS private endpoints. Restricting access requires testing the system's supported network paths; never apply a generic deny or delete internal resources to force compliance.

## 5. Deployment responsibility

| Component | Ownership in infrastructure as code |
|---|---|
| Workspace and supported configuration | Deploy the workspace resource and configure supported networking/security options. Select a unique managed resource group name according to the chosen deployment method. |
| Automatically provisioned managed resources | Observe and verify; do not add separately managed Terraform resources for built-in components or try to overwrite service-owned configuration. |
| Enterprise ADLS, connector, and authorized roles | Deploy explicitly or consume approved existing resources. Scope authorization and manage their lifecycle independently. |
| Enterprise UC objects | Configure storage credentials, external locations, approved managed storage, bindings and grants through supported Databricks interfaces. |
| Optional file events and workspace storage protection | Configure through supported workflows, review permissions and network requirements; avoid duplicating automatically created event infrastructure. |

The [Terraform examples](../terraform/README.md) are conceptual examples. This supplement changes documentation and diagram generation only; no provider schema, plan, apply, or direct managed-resource reconciliation is introduced.

## 6. Architecture review and design decisions

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| A new workspace receives a default catalog automatically. Should production data use the workspace catalog or a domain-owned enterprise catalog? | Default enables quick exploration but ties storage lifecycle to the workspace. Separately owned ADLS/catalogs allow deliberate lifecycle and access control at additional provisioning cost. | Keep workspace catalog for sanctioned workspace-scoped usage; select independent domain/environment storage for business data requiring separate retention, lifecycle or ownership. | Catalog storage roots, ownership, lifecycle requirements, workspace bindings and retention policy. |
| A platform UAMI and UC connector coexist. Can the workspace identity be reused for enterprise ADLS? | Reuse may simplify provisioning but can conflate internal and business responsibilities; scoped connector identities add lifecycle management but improve isolation. | Use an approved UC credential and scoped connector identity; verify identity type and principal, do not grant enterprise data roles to workspace-support identities merely because they exist. | Identity association, credential-to-connector mapping, RBAC scope, UC grants, negative access test. |
| Event Grid appears in the managed resource group. Should the team manage it independently? | Service-managed file events reduce setup burden; manually provided queue/event subscriptions allow customer ownership but require support and maintenance. | Identify the actual subscriber first; manage only customer-owned components using supported configuration. | System topic source, subscription and destination, file-events configuration, permissions and ingestion test. |
| A private container is reported as evidence of private networking. Is that sufficient? | Container access control disables anonymous reads but does not establish the network path; private endpoint/firewall designs add network isolation and operational dependencies. | Verify storage network rules, approved endpoints, DNS and actual workload reachability separately. | Anonymous access settings, public network access, firewall rules, endpoint status, DNS and permitted/denied tests. |
| Terraform detects an automatically generated resource. Should it import the resource? | Importing service-owned resources risks conflicting lifecycle management. Explicitly managed resources can be imported under an approved ownership model. | Do not import or independently reconcile workspace-managed resources unless the vendor explicitly supports that ownership transition. Manage the workspace and enterprise components through supported interfaces. | Ownership inventory, provider guidance, reviewed plan and no unintended resource replacements. |

## 7. Administrator verification checklist

1. In the workspace Overview, follow **Managed Resource Group** to confirm the actual resource boundary.
2. From Access Connector Properties/Identity, identify system-assigned or user-assigned type; compare its principal privately with the workspace UAMI and role assignments.
3. In workspace storage IAM, confirm credential identity and exact data-role scope. Repeat for enterprise ADLS; do not assume they share a principal.
4. Verify the workspace catalog storage root, storage credential, external location and workspace binding in Catalog Explorer/account console. Confirm which enterprise credentials are used for each independently governed storage path.
5. Review Event Grid topic source and event subscription destination, and workspace storage network controls.
6. Obtain approved evidence of allowed and denied data access. Use generic labels in shareable documents; do not publish environment identifiers, addresses, screenshots, role-assignment exports or secrets.

## 8. Vendor references

- [Azure Databricks high-level architecture: workspace storage](https://learn.microsoft.com/en-us/azure/databricks/getting-started/high-level-architecture)
- [Enable a workspace for Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/enable-workspaces)
- [Databricks technical blog: Unity Catalog automatic enablement on Azure](https://community.databricks.com/t5/technical-blog/unity-catalog-with-automatic-enablement-part-1-azure/ba-p/117220) — describes the workspace catalog, default connector and container; this is a vendor technical article, not a guaranteed resource inventory contract.
- [Azure managed identities for Unity Catalog storage](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/azure-managed-identities)
- [Workspace storage firewall support](https://learn.microsoft.com/en-us/azure/databricks/security/network/storage/firewall-support)
- [Manage external locations and managed file events](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/manage-external-locations)
- [Azure Event Grid system topics](https://learn.microsoft.com/en-us/azure/event-grid/system-topics)
- [DBFS root recommendations](https://learn.microsoft.com/en-us/azure/databricks/dbfs/dbfs-root)

This is an illustrative reference design. Resource presence, identity associations, event subscriptions and permissions must be verified before concluding that any particular deployment implements the pattern.
