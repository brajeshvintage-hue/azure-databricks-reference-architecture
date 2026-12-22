# Development team onboarding — Azure and Databricks

A hands-on platform engineering runbook for group-based development team access across Azure, Azure Data Factory (ADF), Databricks and ADLS Gen2. This is a proposed reference implementation: names are illustrative, environment privileges must be approved, and no live role assignments or tests have been performed.

[Enterprise platform implementation](enterprise-platform-implementation-walkthrough.md) · [Identity architecture](../architectures/03-identity.md) · [Environment isolation](../architectures/05-governance.md)

## 1. Access model

Development engineers can build and test in DEV and QA using approved test data. In PROD, interactive users can monitor approved resources and request deployments through a protected pipeline, but do not directly read or change production data, browse production storage, alter pipelines or run production workloads. Production deployments and runtime processing use distinct automation identities.

```mermaid
flowchart TD
 A[Approved development team member] --> B[Microsoft Entra security groups]
 B --> C[Azure RBAC at approved resource scopes]
 B --> D[Databricks account and workspace assignment]
 C --> E[ADF authoring and operational visibility]
 C --> F[ADLS approved nonproduction access]
 D --> G[Workspace ACLs and compute permissions]
 D --> H[Unity Catalog grants and ABAC]
 I[Protected CI/CD pipeline] --> J[Deployment service principal]
 J --> K[Deploy PROD artifacts]
 K --> L[Separate run-as identity]
 L --> M[Approved PROD data permissions]
```

## 2. Create or reuse Entra security groups

Use Microsoft Entra admin center > Identity > Groups > All groups > New group. Select Security, assign approved owners, choose the approved membership model, and add members only after access approval. Reuse existing enterprise groups when their scope and lifecycle match. Never infer actual group names from this example.

| Illustrative group | Membership rule / purpose |
|---|---|
| `grp-data-dev-engineer` | DEV engineering and testing |
| `grp-data-qa-engineer` | QA validation; authoring only where approved |
| `grp-data-prod-observer` | Approved production metadata and sanitized operational monitoring |
| `grp-data-release-requestor` | Can request a release; cannot approve their own or change protected deployment identities |
| `grp-platform-admin` | Separate privileged role, governed by PIM where applicable |

Record owners, group object IDs, requested resource scopes, approved expiry, environment, data classification and reviewer. Apply Conditional Access, MFA and approved device/network conditions as appropriate. Do not assign administrative access simply because a user is a developer.

## 3. Azure RBAC and ADF

In Azure portal, navigate to the target resource or resource group > Access control (IAM) > Add > Add role assignment. Select the role, then the group, verify scope and review + assign. These field-level examples are original configuration worksheets, not live portal screenshots.

| Field | DEV configuration example | PROD configuration example |
|---|---|---|
| Role | Data Factory Contributor, where needed for authoring | Reader or an approved narrower monitoring role |
| Assign access to | User, group, or service principal | User, group, or service principal |
| Members | grp-data-dev-engineer | grp-data-prod-observer |
| Scope | Dedicated DEV ADF resource group; avoid wider subscription access | Specific factory or monitoring resource only |

**ADF:** Microsoft documents the Data Factory Contributor role for authoring and managing factory child resources. Scope it to a dedicated nonproduction resource group if resource-group-level permissions are required; avoid co-locating unrelated resources there. For QA choose approved authoring or monitoring permissions depending on responsibilities. Configure Git integration and use feature branches with reviewed pull requests. Keep production publish/deploy permissions on the protected deployment identity, not human engineering groups. Do not treat Reader as permission to execute pipelines. Monitor pipeline status using an approved narrowly scoped view; check whether run inputs/outputs/logs expose sensitive data. Restrict or sanitize the monitoring surface if necessary.

**ADLS:** Do not give humans management Contributor on storage simply to browse files. For approved nonproduction direct file access, assign Storage Blob Data Reader or Storage Blob Data Contributor on the required container, only if direct access is a stated requirement. For path-level access use the approved ADLS ACL model; broader RBAC data grants can override ACL restrictions. For Unity Catalog-governed data prefer UC rather than direct storage permissions. No production storage data role, ACL, account key, SAS, secret access or alternative identity that can bypass the restriction. Azure Reader may show resource metadata; it is not blob data authorization.

**Key Vault:** Grant only specifically required secret permissions in nonproduction. Production runtime secrets belong to runtime identities; avoid listing or revealing these secrets to development users.

## 4. Databricks account and workspace access

1. In the account console, verify identity federation, metastore attachment and the approved identity provisioning mechanism. Use automatic identity management or account-level SCIM according to enterprise configuration (do not duplicate provisioning paths for the same groups).
2. Assign the appropriate account groups to DEV/QA workspaces, and the PROD observer group to the production workspace only if operational workspace access is necessary. Select User access, not workspace Admin.
3. In workspace Settings > Identity and access, inspect group membership and assign required entitlements. For example, allow workspace access and, only if needed, Databricks SQL access. Remove unrestricted compute creation from broad groups where appropriate; check additive entitlements inherited from other groups.
4. Assign workspace object permissions separately: approved DEV folders and jobs, QA folders and jobs, production monitoring only. No CAN MANAGE RUN on production jobs for human groups under this baseline.
5. Inspect default workspace catalog and its grants, including broad account/workspace groups, ownership and inherited grants. Ensure production data is not reachable through these defaults.

| Object | DEV engineering | QA engineering | PROD observer |
|---|---|---|---|
| Workspace folder / Git folder | CAN EDIT on owned project | Approved CAN READ / CAN EDIT | No access unless specific non-sensitive assets approved |
| Databricks job | CAN MANAGE on owned DEV jobs | CAN VIEW or CAN MANAGE RUN if approved | CAN VIEW only on explicitly approved non-sensitive jobs |
| Compute policy | CAN USE on approved dev policy | CAN USE on approved QA policy | None |
| Existing classic compute | CAN ATTACH TO approved resources | CAN ATTACH TO if needed | None |
| SQL warehouse | CAN USE if needed | CAN USE if needed | None by default |
| Admin role | None | None | None |

**Important:** a job's run output, logs, notebooks, dashboards or exports can expose data independently of table grants. If production job CAN VIEW reveals restricted data, use a sanitized operational dashboard instead. Validate with a representative non-admin identity.

## 5. Unity Catalog RBAC and ABAC

Create environment-specific catalogs and assign workspace bindings if using the same metastore. Bind the production catalog to approved production workspaces only. Workspace binding is an additional boundary; it does not replace Unity Catalog grants. Avoid direct data grants to individuals; use account-level groups.

Example for a pre-existing DEV catalog and schema, executed by an authorized catalog/schema administrator:

```sql
GRANT USE CATALOG ON CATALOG dev_data TO \`grp-data-dev-engineer\`;
GRANT USE SCHEMA ON SCHEMA dev_data.sandbox TO \`grp-data-dev-engineer\`;
GRANT CREATE TABLE ON SCHEMA dev_data.sandbox TO \`grp-data-dev-engineer\`;
GRANT SELECT, MODIFY ON SCHEMA dev_data.sandbox TO \`grp-data-dev-engineer\`;
```

Schema-level SELECT/MODIFY apply to existing and future eligible objects. Reserve this example for approved development data; scope to individual tables for more restrictive areas. Create separate QA grants for approved test schemas. Do not grant SELECT, MODIFY, READ FILES, READ VOLUME, ownership or MANAGE on production data to the human groups. Check indirect permissions and inherited privileges. Production service principals get only the necessary usage and data privileges on their owned workload schemas.

ABAC is an extra fine-grained policy layer, not a replacement for environment isolation. Use governed tags for data classification, delegate tag assignment to approved stewards, use reviewed SQL UDFs for row filters/column masks and have an authorized policy owner apply policies to the relevant groups and objects. Audit ABAC GRANT policies alongside direct grants; they may dynamically add access. Review supported features and compute requirements before enabling policy types. Never use sensitive values in tags.

## 6. Classic compute and serverless cost controls

**Classic:** Create or edit approved all-purpose/standard and job policies in Compute > Policies as a workspace admin. Define allowed runtime versions, access mode, node types, max workers, idle auto-termination for all-purpose compute, and tagging. Grant CAN USE to DEV/QA groups as required. Use dedicated access mode only for justified workloads. Job compute and standard/dedicated access modes are separate dimensions. Production job compute is controlled by deployment and run-as identities.

**Serverless:** In workspace settings > Compute > Serverless usage policies, define approved cost attribution tags and grant appropriate User permissions to approved development groups and runtime identities. These policies attribute usage; they are not hard spending caps. Track usage in system.billing.usage and configure alerts/budgets. Use separate permissions and other supported controls to restrict production serverless resource usage. Verify availability and preview status.

## 7. Production deployment and runtime identities

| Identity | Access pattern |
|---|---|
| DEV/QA human groups | Author/test only within approved scopes |
| Release requestor group | Submit approved release request; no arbitrary pipeline code/credential modification |
| PROD deployment service principal | Deploy reviewed ADF/Databricks definitions; minimal resource rights; no unnecessary data grants |
| PROD runtime identity | ADF managed identity or Databricks job run-as service principal with required production data access |
| Access Connector managed identity | Azure storage data-role authorization for designated UC storage credentials; never a human login |

Azure DevOps: protect production environment, service connections, templates and branches. Require independent approvals and restrict approval bypass, change of job run-as and use of service principals. Prefer workload identity federation where supported. Validate that the deployment identity cannot be used from arbitrary developer-controlled tasks to access production data. Deployment permissions are powerful: malicious deployed code can execute with a production runtime identity unless artifact review and release gates are enforced.

## 8. Acceptance and access review

| Validation | Expected result |
|---|---|
| DEV user signs in using approved device/network | Granted approved workspace access |
| DEV user creates an approved notebook/ADF pipeline and test table | Allowed under approved scope |
| QA user attempts unapproved authoring | Denied if QA is validation-only |
| PROD observer views approved operational status | Allowed without sensitive output |
| PROD observer attempts to edit or run a production job/ADF pipeline | Denied |
| PROD observer queries a production table or reads a volume | Denied |
| PROD observer attempts direct ADLS path access, account key retrieval or secret read | Denied |
| DEV user attempts unrestricted compute creation or PROD warehouse access | Denied under baseline |
| Approved release via protected pipeline | Allowed; deployed artifact runs as approved runtime identity |
| User removed from group | Effective access removed after provisioning/token propagation; verify active sessions and alternative memberships |

Record the test identity, environment, time, allowed/denied results and evidence without sensitive data. Check Azure role assignments (including inherited roles), Entra membership, Databricks entitlements and ACLs, UC grants/bindings/ABAC policies, service-principal permissions, audit events and storage authorization. Re-certify group membership periodically; remove access on role change or departure.

## 9. Interview talk track

“I start by creating role-based security groups in Entra ID, separating development, QA, production monitoring and release responsibilities. I map those groups to Azure RBAC for ADF and Azure resources, and to Databricks account and workspace access. Then I apply compute policies, workspace permissions and Unity Catalog grants independently. I make sure that production data access is not inherited or bypassed through storage, secrets or job outputs. Production deployments are performed through a protected pipeline, and the actual workloads run under separate service identities. Finally I validate both positive and negative access paths using a representative user.”

## References and status

- [Microsoft Entra groups](https://learn.microsoft.com/en-us/entra/fundamentals/how-to-manage-groups)
- [Azure portal role assignment](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal)
- [ADF roles and permissions](https://learn.microsoft.com/en-us/azure/data-factory/concepts-roles-permissions)
- [Databricks identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/)
- [Automatic identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management)
- [Workspace ACLs](https://learn.microsoft.com/en-us/azure/databricks/security/auth/access-control/)
- [Unity Catalog privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)
- [ABAC](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac)
- [Compute policy families](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-families)
- [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies)
- [Azure DevOps authentication](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/auth-with-azure-devops)

The guide is a reference configuration, not a verified record of an actual employer environment. Portal UI and feature availability can change; use the official linked documentation for current navigation and screenshots.
