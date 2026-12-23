# Account console and workspace lifecycle — Azure Databricks

[Provisioning walkthrough](enterprise-platform-implementation-walkthrough.md) · [Identity and team onboarding](development-team-onboarding.md) · [Managed workspace resources](../architectures/04b1-workspace-resources.md) · [Operations](07-operations.md)

An Azure-focused platform administration runbook for creating, securing, operating and retiring workspaces. All steps require the relevant approved permissions; this is a reference implementation, not evidence of a live deployment.

## 1. Administration boundaries

| Layer | Console | Responsibilities |
|---|---|---|
| Azure subscription/resource | Azure portal | Workspace ARM deployment, managed RG, VNet, private endpoints, diagnostic settings, Azure RBAC and policy |
| Databricks account | [Account console](https://accounts.azuredatabricks.net) | Identity provisioning, workspace assignment, regional metastores, network connectivity configurations, account settings and usage governance |
| Workspace | Workspace UI > Settings | Entitlements, workspace ACLs, compute, SQL warehouses, workspace security and feature administration |
| Unity Catalog | Catalog Explorer or authorized API/SQL | Catalogs, schemas, credentials, external locations, bindings, grants and fine-grained access |

Account admin, workspace admin and metastore admin are distinct roles. Billing admin is a separate cost-governance role. Do not assume Azure subscription roles and Databricks roles share identical lifecycles. Azure-authorized workspace admin bootstrap can persist after Azure role removal; explicitly review and revoke Databricks assignments as part of offboarding.

[Official administrator roles and first account admin](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts) · [Access control](https://learn.microsoft.com/en-us/azure/databricks/security/auth-authz/).

## 2. Bootstrap the account (first workspace only)

| Step | Action | Evidence |
|---|---|---|
| 1 | Platform team deploys the first Azure Databricks workspace in the intended Entra tenant. | Successful ARM deployment; verify account/tenant alignment. |
| 2 | Authorized Entra Global Administrator signs in to the Databricks account console to establish the first Databricks account admin. | Account console accessible. |
| 3 | Delegate approved account administrators; use independently controlled emergency access and review assignments. | Named owners, approvals, access review. |
| 4 | Record the account ID privately from the account-console profile menu; select the correct account when managing multiple accounts. | Stable account reference for approved automation; no public IDs. |
| 5 | Configure the account-wide identity mechanism, security and Unity Catalog administration. | AIM/SCIM reconciliation and role separation. |

The Entra Global Administrator role is necessary for the initial account-admin bootstrap, not for ordinary account administration after delegation. A Databricks account is created when the first workspace is provisioned in the tenant. Moving an Azure workspace to another Entra tenant is unsupported as a way of changing its Databricks account.

[Account settings](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/) · [First account admin](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts#establish-your-first-account-admin).

## 3. Account console configuration inventory

![Account console — Microsoft Learn](https://learn.microsoft.com/en-us/azure/databricks/_static/images/administration-guide/account-console-azure.png)

[Official UI source](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts). This is a vendor screenshot; current navigation and available tabs may vary.

| Section | What to configure or review |
|---|---|
| Workspaces | Environment/BU inventory, regional metastore association, identity federation, group assignments, regional NCC attachment where required |
| User management | Users, account groups, service principals, delegated roles and approved workload identities |
| Catalog | Regional metastore ownership, workspace assignments and Unity Catalog administration |
| Security | AIM/SCIM, visibility filters and denylist, readiness report, NCC, account-level network/security policies where available |
| Usage | Budget alerts, cost attribution and approved serverless usage controls |
| Previews | Review feature eligibility and release status; enable only through approved change management |
| Settings | Account nickname, account feature settings and communication preferences |

See the detailed [AIM and SCIM procedure](development-team-onboarding.md#account-console--automatic-identity-management-aim) and [account console/NCC lab](enterprise-platform-implementation-walkthrough.md#lab-3--account-console-and-ncc).

## 4. Create and commission a workspace

| Phase | Platform engineer action | Acceptance |
|---|---|---|
| Request | Agree BU, environment, region, owner, data sensitivity, network requirements, cost allocation and compute model. | Approved request and ownership. |
| Design | Choose Hybrid (classic-capable) or Serverless workspace, subject to current regional availability and feature status. Hybrid may also support serverless compute. | Required connectivity and workload capabilities confirmed. |
| Azure foundation | Reserve RG, VNet/subnets for classic VNet injection, approved identity/network scopes and private connectivity. | Network team handoff and address plan. |
| Provision | Azure portal > Create resource > Azure Databricks, or approved Terraform workflow. Select required SKU, workspace type, network and security settings. | ARM deployment succeeds, managed resources identified. |
| Account registration | Account console > Workspaces: review the workspace, approved regional metastore, identity federation, group assignments and NCC if needed. | Correct account and region. |
| Secure workspace | Workspace Settings: apply explicit entitlements, compute controls, ACLs, feature settings, secret scope controls and operational configuration. | Least-privilege tests pass. |
| Govern data | Configure scoped Access Connector, Azure storage RBAC, credential, external location, catalog bindings, grants and ABAC where supported. | Positive/negative access tests. |
| Go live | Verify actual classic/serverless network paths, diagnostic delivery, alert notifications and cost attribution. | Operational readiness approval. |

The workspace type is distinct from the compute type. A Hybrid workspace can run classic and, where supported, serverless workloads; a Serverless workspace is a different deployment option. The latter is documented as Public Preview in the Azure portal creation procedure at review time. Assess enterprise support requirements before adopting preview features.

Official guides: [Create workspace options](https://learn.microsoft.com/en-us/azure/databricks/administration-guide/workspace/) · [Azure portal creation](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace/create-workspace) · [Classic VNet-injected walkthrough](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/infra-setup/create-workspaces/azure/manual).

## 5. Operate and change

- Maintain inventory and change history for workspace settings, metastore assignments, network changes, compute policies, job run-as identities, permissions and deployment version.
- Treat shared account objects (metastore, groups, NCC, browser authentication endpoints and enterprise storage) as separate lifecycle dependencies; never assume they belong to a disposable workspace.
- Use reviewed Terraform plans and protect critical resources against accidental replacement. Review policy and configuration drift; apply changes first in a representative nonproduction environment.
- Check workspace admin and Azure RBAC separately when onboarding/offboarding privileged users.
- Review [workspace settings](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace-settings/), [monitoring and incident handling](07-operations.md) and [access onboarding](development-team-onboarding.md).

## 6. Decommission a workspace — destructive change gate

Do not execute until the workspace owner, data owner, platform, security and network teams have approved the retirement, data retention and dependency assessment.

| Gate | Action |
|---|---|
| Inventory | Identify jobs, pipelines, notebooks, dashboards, serving endpoints, warehouse/compute, storage, secret scopes, ACLs, automation and integrations. |
| Migrate | Move required workloads, export required workspace assets/data through approved channels, recreate configuration securely and validate downstream dependencies. |
| Quiesce | Stop schedules/triggers and confirm no production dependencies. Retire approved model-serving and AI Search endpoints before deleting the workspace so billing does not continue. |
| Data retention | Inspect default workspace catalog, external storage and managed RG retention. Confirm independently owned catalogs and shared resources remain protected. |
| Approval | Obtain explicit data retention and destruction decision; check IaC state, resource locks and approved deletion plan. |
| Delete | Authorized operator uses Azure Databricks resource > Delete in Azure portal; do not delete the internal managed resources separately. |
| Reconcile | Confirm resource cleanup, preserved resources, serving charges, billing, network endpoint dependencies, permissions and inventory. Archive appropriate audit evidence. |

**Deletion is irreversible.** The service has a seven-day soft-deletion period but does not offer workspace recovery during that period. The default workspace catalog may be retained after normal deletion for automatically UC-enabled workspaces, including its underlying data and connector. Force deletion removes the workspace catalog and associated data permanently; it is not a routine cleanup action. Do not force-delete a workspace catalog unless explicitly approved, backed up and verified. Shared regional resources and independently owned data require separate disposition decisions. Serving endpoints can continue generating charges during soft deletion unless removed beforehand.

[Official workspace deletion and retention procedure](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace/delete-workspace).

## 7. Platform administration study checklist

| Course-level topic | Practical reference |
|---|---|
| Platform architecture and administration roles | Sections 1–3; [enterprise architecture](../architectures/00-enterprise-overview.md) |
| Compute administration | [Provisioning Lab 6](enterprise-platform-implementation-walkthrough.md#lab-6--classic-compute-policies-and-serverless-usage) |
| Identity administration | [Team onboarding](development-team-onboarding.md) |
| CI/CD administration | [Delivery architecture](../architectures/06-deployment.md) |
| Workspace administration and security | Sections 4–6; [operations](07-operations.md) |

Public training reference: [Databricks Platform Administration](https://customer-academy.databricks.com/learn/course/external/view/elearning/1230/databricks-platform-administration). The course is cloud-agnostic; the Azure-specific procedures here reference Microsoft Learn. These are original operational notes and not a reproduction of course slides.

## 8. Unity Catalog administration: regional governance and storage

### 8.1 Regional metastore and environment isolation

A Unity Catalog metastore stores governance metadata and access policies, not the table data itself. Use a single regional metastore per Databricks account, sharing it among eligible workspaces in that region. Review existing assignments under **Account console > Catalog > metastore > Workspaces**; use the metastore configuration to inspect automatic workspace assignment.

```mermaid
flowchart TB
 M[Canada Central metastore]
 M --> D[finance_dev catalog]
 M --> Q[finance_qa catalog]
 M --> P[finance_prod catalog]
 M --> W1[DEV workspace]
 M --> W2[QA workspace]
 M --> W3[PROD workspace]
 D -. isolated binding .-> W1
 Q -. isolated binding .-> W2
 P -. isolated binding .-> W3
 P --> B[bronze schema]
 P --> S[silver schema]
 P --> G[gold schema]
```

This illustrative design uses catalog bindings for environment isolation plus grants for identity authorization. Ordinary catalogs can be accessed from attached workspaces unless restricted; an isolated catalog denies requests from unbound workspaces even if a principal has a grant. Use read-only bindings for explicitly approved consumers when appropriate. Neither bindings nor grants replace underlying Azure storage/network controls. Do not confuse a catalog binding with the workspace's regional metastore attachment.

[Workspace-catalog binding](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/access-control/workspace-catalog-binding) · [Metastore administration](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-metastore) · [Environment workspace design](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/infra-setup/create-workspaces/).

### 8.2 Automatic enablement and default privileges

Azure Databricks began automatic Unity Catalog enablement on November 9, 2023 (the cloud-agnostic course's November 8 date corresponds to AWS). Inspect actual attachment and grants; older workspaces may have been migrated later, and an existing regional metastore may already have an assigned admin.

| Inspect | Expected starting posture for automatically enabled workspaces |
|---|---|
| Metastore | Reuse or automatic provisioning of the regional metastore; an automatically created metastore has no assigned metastore admin initially. Metastore-level managed storage is optional. |
| Workspace catalog | Usually provisioned with its own managed storage and workspace association; workspace admins are default owners. |
| Metastore grants | Workspace-admin system group has default creation privileges including CREATE CATALOG, CREATE EXTERNAL LOCATION, CREATE STORAGE CREDENTIAL and CREATE CONNECTION. This does not grant access to other owners' objects or Azure storage by itself. |
| Workspace catalog grants | Workspace users get USE CATALOG and object-creation privileges in its default schema; inspect actual grants and any main catalog rather than assume access. |
| Privilege reconciliation | Review default ownership, catalog visibility and group entitlements. If revoking a default grant from the generated _workspace_admins_ group, it cannot subsequently be granted back to that same group; restore equivalent approved access via a different principal if required. |

Official sources: [Unity Catalog enablement](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/get-started) and [Admin privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/admin-privileges).

### 8.3 Central governance and catalog administration

In an enterprise with multiple business units, designate a separately governed metastore-admin group when cross-owner privilege administration and ownership recovery are required. A metastore admin can transfer ownership and thereby gain indirect data access; treat this role as privileged, not a routine data-reader role. Account admins assign it. Keep workspace administration, domain ownership, steward tagging, engineering and analyst access separate.

| Portal action | Acceptance |
|---|---|
| Account console > Catalog > regional metastore: review owner/admin, attached workspaces and storage configuration. | Approved central governance ownership; no accidental cross-region assumptions. |
| Catalog Explorer > catalog > Workspaces: restrict to intended workspaces. | PROD catalog denied from DEV even with a principal grant. |
| Catalog Explorer > catalog/schema > Permissions: assign account groups and owners. | Approved analysts read only approved consumption objects, developers write only approved nonprod objects. |
| Review workspace catalog and existing default grants. | Broad sandbox rights do not imply access to governed production assets. |
| Record storage credential/external location isolation, grants and audit evidence. | No alternative unrestricted direct ADLS or credential path. |

### 8.4 Managed storage resolution

For customer-managed ADLS-backed catalogs, Unity Catalog selects a managed root from the most specific configured level: schema, then catalog, then metastore. Configure catalog-level storage by default for BU/environment lifecycle and isolation; use schema-level storage when a particular schema needs independent placement. If no applicable storage root exists, configure one before creating managed data. Serverless workspaces can instead use Databricks default storage for eligible catalogs; default-storage data requires serverless compute. Do not treat this as an automatic fallback for arbitrary customer-managed catalogs.

```mermaid
flowchart TD
 T[Create managed table or volume] --> S{Schema managed root?}
 S -->|Yes| SR[Schema root]
 S -->|No| C{Catalog managed root?}
 C -->|Yes| CR[Catalog root]
 C -->|No| M{Metastore managed root?}
 M -->|Yes| MR[Metastore root]
 M -->|No| X[Configure applicable managed storage]
```

| Illustrative object | Managed root |
|---|---|
| finance_prod catalog | Approved Finance PROD ADLS container/prefix |
| finance_prod.bronze | Inherits catalog root unless explicitly configured |
| finance_prod.silver | Inherits catalog root unless explicitly configured |
| finance_prod.gold | Inherits catalog root unless explicitly configured |

For new customer-managed catalog storage, provision ADLS Gen2 and Access Connector, grant its identity appropriate scoped Azure data permissions, register the credential and external location, then grant CREATE MANAGED STORAGE to the authorized catalog/schema creator. Create the catalog with its intended managed location. Unity Catalog chooses internal unique directories; do not manually manage those files or grant broad direct storage access. A schema-level override applies to newly created managed objects; changing the root does not by itself migrate existing table files.

Example only (replace placeholders after approved external location exists):

```sql
CREATE CATALOG finance_prod
MANAGED LOCATION 'abfss://<container>@<storage-account>.dfs.core.windows.net/<managed-prefix>';

CREATE SCHEMA finance_prod.bronze;
CREATE SCHEMA finance_prod.silver;
CREATE SCHEMA finance_prod.gold;
```

[Managed storage hierarchy and privileges](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/managed-storage) · [Unity Catalog best practices](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/best-practices) · [Databricks default storage](https://learn.microsoft.com/en-us/azure/databricks/storage/default-storage).

### 8.5 Managed versus external data

| Decision | Managed table | External table |
|---|---|---|
| Physical files | UC-controlled location and lifecycle | Explicit cloud path governed by an external location |
| DROP TABLE | Metadata removed and underlying files marked for deletion after configured recovery period (default 7 days) | Metadata removed, files retained; location privileges still apply |
| Recommended use | Default for governed new lakehouse datasets | Existing file estates or workloads that need direct external path ownership and lifecycle |
| External engines | Supported governed APIs where compatible | Governed APIs or authorized external access; direct file access can bypass UC controls |

Do not presume managed tables require Databricks-owned cloud storage. Customer-owned ADLS is a supported managed-storage model. External table does not mean ungoverned. See [managed and external assets](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/managed-versus-external) and [drop behavior](https://learn.microsoft.com/en-us/azure/databricks/tables/operations/drop-table).

### 8.6 Legacy Hive metastore containment

Existing older workspaces may expose hive_metastore. Azure Databricks documents that new workspaces from October 8, 2026 are provisioned without legacy-feature access, so do not assume every new workspace exposes legacy Hive.

Inventory remaining Hive tables, DBFS dependencies, grants, job identities and consumers. Assign an owner and migration deadline. For eligible legacy workspaces, Hive federation can expose the existing metadata through a governed foreign catalog during migration; internal Hive may support writes while external Hive federation is read-only. Restrict authorized paths and test access. Federation is not a physical data migration. Use an approved migration plan and reconciliation before decommissioning the old path.

[Legacy feature controls](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/legacy-features) · [Hive federation](https://learn.microsoft.com/en-us/azure/databricks/query-federation/hms-federation-concepts) · [Internal Hive federation setup](https://learn.microsoft.com/en-us/azure/databricks/query-federation/hms-federation-internal).

### 8.7 Platform engineer readiness evidence

- [ ] Metastore assignment and actual default privileges inspected.
- [ ] Catalog owner and central governance owner approved.
- [ ] Workspace binding and identity grants tested independently, including denied DEV-to-PROD access.
- [ ] Catalog/schema managed roots and storage credentials validated before creating approved test data.
- [ ] Managed/external retention procedures reviewed and tested only against disposable test objects.
- [ ] Existing Hive dependencies inventoried and migration ownership assigned where applicable.


No workspace creation, deletion, identity modification or live cloud acceptance testing was performed.
