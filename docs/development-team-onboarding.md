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

### Portal walkthrough — Entra group creation

![Create Entra security group](https://learn.microsoft.com/en-us/entra/fundamentals/media/how-to-manage-groups/new-group.png)

![Add approved group members](https://learn.microsoft.com/en-us/entra/fundamentals/media/how-to-manage-groups/add-members.png)

![Review group membership and owners](https://learn.microsoft.com/en-us/entra/fundamentals/media/how-to-manage-groups/groups-members-owners.png)

[Official Entra group administration](https://learn.microsoft.com/en-us/entra/fundamentals/how-to-manage-groups).

## 2.1 Enterprise team and persona access model

Development teams are only one persona. Maintain a separate approved Entra security group (or enterprise role eligibility group) per team, business unit and environment. The group names below are original examples, not actual organization identifiers. An eligibility group can drive the approved assignment workflow where a product-specific admin role cannot be assigned directly to a group. Privileged identities must be reviewed independently of ordinary user groups.

| Illustrative group / persona | Azure / ADF boundary | Databricks account and workspace | Unity Catalog / data boundary |
|---|---|---|---|
| `grp-cloud-platform-admin` | Scoped resource provisioning; Contributor or narrower custom role; role assignment authority delegated separately | No automatic operational admin assignment intended; review Azure-role-based admin bootstrap | No routine business data access |
| `grp-network-admin` | Network Contributor at approved network scope; DNS, PE, firewall, route and NSG changes | No workspace admin required for Azure network work | None |
| `grp-security-iam-admin` | Entra access review, approved PIM and access assignment; separate IAM authority | Approved account identity changes; no daily workspace administration | Audit approved grants; no routine SELECT |
| `grp-dbx-account-admin` | No broad Azure role required for account administration | Account admin eligibility; account identities, workspaces, regional metastore assignment and NCC | Highly privileged; not a routine analyst role |
| `grp-dbx-ws-dev-admin`, `grp-dbx-ws-prod-admin` | Azure resource role only if separately required | Workspace Admin for the assigned environment; settings, ACLs, compute policies and entitlements | Inspect default UC privileges and ownership; no routine business querying |
| `grp-uc-metastore-admin` | No broad Azure resource administration required | Approved metastore admin; catalog creation and privilege administration | Broad authority across UC; privileged, separate from routine consumption |
| `grp-data-governance-admin` | No Azure resource write by default | Workspace access only if needed to use Catalog Explorer | Governed-tag CREATE/MANAGE when delegated; policy ownership or MANAGE on designated securable; review grants, no routine SELECT |
| `grp-data-steward-<bu>` | None by default | Workspace User if needed | Governed tag ASSIGN plus APPLY TAG on approved objects, BROWSE for metadata discovery; data access only if separately justified |
| `grp-data-owner-<bu>` | None by default | Workspace User | Domain catalog/schema ownership or narrowly delegated MANAGE; approve data access, classification and retention; no cross-BU access |
| `grp-data-dev-engineer`, `grp-data-qa-engineer` | ADF Contributor in approved nonprod scope, approved storage access | Approved project folders, jobs, compute policies and warehouses | DEV/QA schema-level grants only as approved |
| `grp-bu-analyst-<bu>` | No Azure Contributor or direct storage permission | Approved production analytics workspace and warehouse CAN USE | USE CATALOG, USE SCHEMA, SELECT on approved consumption objects; ABAC where applicable |
| `grp-bu-report-consumer-<bu>` | None | Approved dashboard or BI access, no compute creation | Access via published dashboard/BI design; verify embedded/shared data permissions and viewer isolation |
| `grp-platform-support-l1` | Approved monitoring resource only; Reader/Monitoring Reader where appropriate | Read-only approved operational status | Sanitized operational views; no direct production data |
| `grp-platform-support-l2` | Approved diagnostics and incident response scope; temporary escalation | CAN VIEW on allowed jobs; CAN MANAGE RUN only for explicitly authorized recovery jobs and identities | No raw data by default; use approved masked troubleshooting views |
| `grp-platform-support-l3` | Temporary scoped access through incident approval | Time-limited privileged recovery via controlled admin process | Emergency access only where approved, audited and revoked |
| `grp-finops` | Cost Management Reader on approved Azure scope | Billing admin only where policy/budget management requires it | Approved billing/usage reporting; no business data |
| `grp-security-audit` | Read approved security and compliance evidence | Approved audit and security reporting | Scoped audit views; no routine SELECT on business data |
| `grp-release-approver` | No broad runtime or data permissions | Independent reviewer of protected production deployments | No direct production write access |
| Deployment / runtime service principals | Dedicated resource and identity scopes | Separate deploy and run-as permissions | Runtime service principals get required data privileges; deployment identities get no unnecessary data access |

**Administrative boundary:** Azure resource roles, Databricks account admin, workspace admin, metastore admin and billing admin are distinct. Workspace or metastore administrators are powerful and may be able to grant themselves access; a lack of direct SELECT is not proof that data is unreachable. Azure subscription-level Owner/Contributor or qualifying custom permissions can also bootstrap Databricks workspace admin access. Review and remove the resulting workspace admin role independently when elevated Azure access expires. Use separately governed privileged identities, PIM/approval where supported, audit, and break-glass procedures. Never assume Azure PIM directly controls every Databricks role.

### Team-based implementation and ownership

| Team | Configures / owns | Does not automatically receive |
|---|---|---|
| Cloud platform | Landing zone, resource group, workspace infrastructure and Terraform | Business data |
| Network | VNet, firewall, route, DNS and approved endpoint connectivity | Workspace or UC administration |
| Identity/security | Entra groups, lifecycle, Conditional Access, privileged access review | All UC permissions |
| Databricks platform | Account/workspace settings, NCC, policies, warehouses, platform deployment | Unrestricted production data for interactive accounts |
| Governance | UC ownership model, tag taxonomy, policy scope and grant review | Unnecessary Azure infrastructure authority |
| Data steward | Approved classification and tag assignment | Policy administration or full catalog ownership |
| Data engineer | Develop and test workloads; implement reviewed policy UDFs where assigned | Authority to unilaterally approve production data access |
| BU data owner | Approve business data access and classification within domain | Wide platform admin rights |
| BU analyst / consumer | Query or consume authorized curated business data | Raw lake, development write or compute management |
| Support | Monitor, triage and execute pre-approved recovery runbooks | Arbitrary code editing, credentials or production raw data |
| FinOps / audit | Review usage, cost and control evidence | Platform-wide administrator by default |

### Worked business-unit and governance example

For an illustrative Finance business unit, create separate groups such as `grp-bu-finance-analyst`, `grp-data-steward-finance` and `grp-data-owner-finance`. Assign the analyst group to the approved analytics workspace and grant CAN USE on the Finance SQL warehouse. In Catalog Explorer select the Finance consumption schema > Permissions, grant the parent usage privileges and SELECT on approved views. Keep access limited to business-approved data. Cross-BU access, raw storage, and table writes are not inherited by membership in this group.

```sql
-- Run as an authorized catalog/schema owner on pre-existing objects.
GRANT USE CATALOG ON CATALOG finance_prod TO `grp-bu-finance-analyst`;
GRANT USE SCHEMA ON SCHEMA finance_prod.consumption TO `grp-bu-finance-analyst`;
GRANT SELECT ON VIEW finance_prod.consumption.approved_report TO `grp-bu-finance-analyst`;
```

For governance, delegate tag administration in Catalog > Govern > Governed Tags > Account Permissions or individual tag Permissions as required. A steward needs the governed tag ASSIGN permission and APPLY TAG on the target UC object (plus applicable usage permissions). Authorized policy owners control ABAC policy deployment; reviewed UDFs implement filtering/masking logic. Classify data with non-sensitive tag values. Test a business user, a user outside the BU, and an approved exception identity. Review both direct grants and ABAC GRANT policies.

### Production support and incident handling

1. L1 receives an alert from Azure Monitor or an approved Databricks monitoring dashboard and records the incident. Use a filtered view of operational data rather than a broad system-table grant.
2. L2 investigates approved job, cluster and pipeline diagnostics and performs only pre-authorized recovery actions. CAN MANAGE RUN may permit reruns under the production run-as identity; grant it only for reviewed jobs with controlled parameters and outputs. For ADF use a narrowly scoped custom operator role if rerun is required, not Data Factory Contributor.
3. L3 requests temporary escalation for infrastructure, workspace, networking or governance changes. Approve independently, log changes, revoke both Azure and product roles and verify return to baseline.
4. Review logs for input/output data, credentials, SQL text and cross-workspace metadata before exposing them. Do not give support unrestricted audit/system-table SELECT just to see job status. Create scoped and appropriately redacted operational reporting with required UC privileges and authorized service identity.

### Persona validation before go-live

| Test | Expected |
|---|---|
| Network engineer changes approved UDR but attempts UC query | Network action permitted; business query denied |
| Workspace admin attempts production data access | Review effective admin rights; demonstrate privileged workflow, not ordinary user access |
| Steward attempts to classify permitted object and modify ABAC policy without policy role | Approved tag assignment succeeds; policy change denied |
| Finance analyst queries approved view and attempts another BU's restricted table | Approved view succeeds; cross-BU query denied |
| Support operator monitors approved production status and attempts arbitrary job edit | Monitoring succeeds; edit denied |
| L2 initiates explicitly authorized recovery job | Only approved action permitted; verify run-as, parameters and output |
| FinOps reviews costs and attempts raw data query | Cost reporting permitted; business query denied |
| Release requester tries to self-approve or change protected deployment identity | Denied |
| Temporary privileged access expires | Verify Azure and Databricks roles removed independently; retain audit evidence |

## 3. Azure RBAC and ADF

In Azure portal, navigate to the target resource or resource group > Access control (IAM) > Add > Add role assignment. Select the role, then the group, verify scope and review + assign. These field-level examples are original configuration worksheets, not live portal screenshots.

| Field | DEV configuration example | PROD configuration example |
|---|---|---|
| Role | Data Factory Contributor, where needed for authoring | Reader or an approved narrower monitoring role |
| Assign access to | User, group, or service principal | User, group, or service principal |
| Members | grp-data-dev-engineer | grp-data-prod-observer |
| Scope | Dedicated DEV ADF resource group; avoid wider subscription access | Specific factory or monitoring resource only |

### Portal walkthrough — role assignment

![Add an Azure IAM role assignment](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/add-role-assignment-menu.png)

![Select the Azure role](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/roles.png)

![Choose the Entra group or managed identity](https://learn.microsoft.com/en-us/azure/role-based-access-control/media/shared/members.png)

[Official Azure role assignment walkthrough](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal).

**ADF:** Microsoft documents the Data Factory Contributor role for authoring and managing factory child resources. Scope it to a dedicated nonproduction resource group if resource-group-level permissions are required; avoid co-locating unrelated resources there. For QA choose approved authoring or monitoring permissions depending on responsibilities. Configure Git integration and use feature branches with reviewed pull requests. Keep production publish/deploy permissions on the protected deployment identity, not human engineering groups. Do not treat Reader as permission to execute pipelines. Monitor pipeline status using an approved narrowly scoped view; check whether run inputs/outputs/logs expose sensitive data. Restrict or sanitize the monitoring surface if necessary.

**ADF runtime security:** Authoring and pipeline execution can allow a user to indirectly act with an attached factory managed identity. Use independently scoped DEV/QA identities; never attach an unrestricted production identity to a development factory. Restrict production pipeline edits, invocation, linked-service changes and identity assignment. [Factory managed identity security](https://learn.microsoft.com/en-us/azure/data-factory/data-factory-service-identity).

If an approved workload requires a user-assigned managed identity rather than the baseline system-assigned identity, the following official portal screens show the optional credential configuration:

![ADF user-assigned managed identity](https://learn.microsoft.com/en-us/azure/data-factory/media/credentials/uami-azure-portal.png)

![Create an ADF credential](https://learn.microsoft.com/en-us/azure/data-factory/media/credentials/user-assigned-credential-configuration.png)

![Select the credential in a linked service](https://learn.microsoft.com/en-us/azure/data-factory/media/credentials/linked-service-credential-configuration.png)

[Official ADF credentials procedure](https://learn.microsoft.com/en-us/azure/data-factory/credentials?tabs=data-factory).

**ADLS:** Do not give humans management Contributor on storage simply to browse files. For approved nonproduction direct file access, assign Storage Blob Data Reader or Storage Blob Data Contributor on the required container, only if direct access is a stated requirement. For path-level access use the approved ADLS ACL model; broader RBAC data grants can override ACL restrictions. For Unity Catalog-governed data prefer UC rather than direct storage permissions. No production storage data role, ACL, account key, SAS, secret access or alternative identity that can bypass the restriction. Azure Reader may show resource metadata; it is not blob data authorization.

**Key Vault:** Grant only specifically required secret permissions in nonproduction. Production runtime secrets belong to runtime identities; avoid listing or revealing these secrets to development users.

## 4. Databricks account and workspace access

1. Verify identity federation, regional metastore assignment and the existing Microsoft Entra ID account-level SCIM connector. Inspect AIM and account-level SCIM separately. Reuse approved existing provisioning, and use supported parallel operation only as part of an approved AIM migration.
2. Assign the appropriate account groups to DEV/QA workspaces, and the PROD observer group to the production workspace only if operational workspace access is necessary. Select User access, not workspace Admin.
3. In workspace Settings > Identity and access, assign explicit entitlements for each group. Workspace access and Databricks SQL access are distinct; choose only what the persona needs. Do not grant unrestricted classic compute creation. Review effective entitlements across all group memberships, including migrated workspace-local clone groups.
4. Assign workspace object permissions separately: approved DEV folders and jobs, QA folders and jobs, production monitoring only. No CAN MANAGE RUN on production jobs for human groups under this baseline.
5. Inspect default workspace catalog and its grants, including broad account/workspace groups, ownership and inherited grants. Ensure production data is not reachable through these defaults.

### Account console — Automatic Identity Management (AIM)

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

### 4.1 Account SCIM onboarding — Entra ID to Databricks

| Owner | Portal action | Expected result |
|---|---|---|
| Databricks account admin | Account console > Security > Identity provider setup > Identity provider sync (SCIM). If setting up a connector for the first time, generate the SCIM token and securely transfer the account SCIM URL and token to IAM. | Account-level endpoint and dedicated provisioning credential |
| Entra application admin | Enterprise applications > New application > Azure Databricks SCIM Provisioning Connector (or reuse existing) > Provisioning. Configure automatic provisioning with the account SCIM URL and secret token; test the connection and save. | Authorization test succeeds |
| Entra application admin | Assign approved security groups via Users and groups; verify mappings and provisioning scope; enable provisioning. Review application assignment settings with IAM. | Users and groups enter the account during synchronization |
| Identity/platform engineer | Review Entra provisioning logs and Databricks account User management. Confirm direct group membership and successful sync. | Account groups available for workspace assignment |
| Workspace administrator | Assign approved groups to the target workspace; select required entitlements and then object-level permissions. | Access limited to intended workspace and workload |

Do not put the SCIM token into a repository or a screenshot. The connector does not automatically synchronize nested groups or service principals; explicitly scope the required direct-member groups and provision workload service principals through the approved separate process. Verify SCIM credential rotation, failed operations, and offboarding propagation. Existing legacy workspace-level connectors require a controlled migration, not abrupt removal of application assignments.

![Enterprise applications — Microsoft Entra](https://learn.microsoft.com/en-us/entra/identity/users/media/domains-manage/enterprise-apps.png)

![Generic Entra provisioning configuration](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/media/plan-auto-user-provisioning/userprovisioning-admincredentials.png)

![Inspect Entra provisioning logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/media/howto-download-logs/provisioning-logs-download-options.png)

Sources: [account SCIM setup](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad), [enterprise app assignment](https://learn.microsoft.com/en-us/entra/identity/users/groups-saasapps), [generic provisioning UI](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/plan-auto-user-provisioning), [provisioning logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/howto-download-logs). The generic provisioning screenshot illustrates the Entra workflow, not the exact Databricks connector form; the latter is described in the official SCIM procedure.

### 4.2 Explicit workspace entitlements

![Choose the principal's entitlements](https://learn.microsoft.com/en-us/azure/databricks/_static/images/security/system-groups/migration-flow-1-add-user-dialog.png)

![Review migrated workspace entitlements](https://learn.microsoft.com/en-us/azure/databricks/_static/images/security/system-groups/migration-flow-5-setting-new.png)

The new entitlement model was enforced in commercial workspaces on September 14, 2026: the built-in users group has no entitlements, admins have all, and the two system groups are locked. Existing permissions may have been preserved via a users-clone group. Explicitly define entitlements in automation too; test existing and newly provisioned principals. [Current entitlement migration documentation](https://learn.microsoft.com/en-us/azure/databricks/security/auth/system-group-entitlements-migration).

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

### Catalog Explorer — actual grant workflow

![Catalog permissions tab](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/11.png)

![Select privileges for a principal](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/12.png)

![Review catalog permissions](https://databricks-solutions.github.io/starter-journey/img/uc-assets-ownership/13.png)

[Databricks starter journey: UC ownership and permissions](https://databricks-solutions.github.io/starter-journey/docs/04-governance/uc-assets-ownership/) (older UI examples; verify labels against [current UC privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)).

ABAC is an extra fine-grained policy layer, not a replacement for environment isolation. Use governed tags for data classification, delegate tag assignment to approved stewards, use reviewed SQL UDFs for row filters/column masks and have an authorized policy owner apply policies to the relevant groups and objects. Audit ABAC GRANT policies alongside direct grants; they may dynamically add access. Review supported features and compute requirements before enabling policy types. Never use sensitive values in tags.

## 6. Classic compute and serverless cost controls

**Classic:** Create or edit approved all-purpose/standard and job policies in Compute > Policies as a workspace admin. Define allowed runtime versions, access mode, node types, max workers, idle auto-termination for all-purpose compute, and tagging. Grant CAN USE to DEV/QA groups as required. Use dedicated access mode only for justified workloads. Job compute and standard/dedicated access modes are separate dimensions. Production job compute is controlled by deployment and run-as identities.

![Classic compute policy creation form](https://learn.microsoft.com/en-us/azure/databricks/_static/images/admin-cluster-management/new-policy-form.png)

[Policy definition reference](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition). After creating the policy, open its overview > See all permissions and grant CAN USE; existing classic compute permissions are separate.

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
- [Databricks administrative roles](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts)
- [Governed tag permissions](https://learn.microsoft.com/en-us/azure/databricks/admin/governed-tags/manage-permissions)
- [System tables and operational access](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/)
- [Databricks identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/)
- [Account-level Entra SCIM configuration](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/scim/aad)
- [Workspace entitlement migration](https://learn.microsoft.com/en-us/azure/databricks/security/auth/system-group-entitlements-migration)
- [Automatic identity management](https://learn.microsoft.com/en-us/azure/databricks/admin/users-groups/automatic-identity-management)
- [Workspace ACLs](https://learn.microsoft.com/en-us/azure/databricks/security/auth/access-control/)
- [Unity Catalog privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)
- [ABAC](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac)
- [Compute policy families](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-families)
- [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies)
- [Azure DevOps authentication](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/auth-with-azure-devops)

The guide is a reference configuration, not a verified record of an actual employer environment. Portal UI and feature availability can change. Actual vendor documentation screenshots are embedded where located; external GitHub image rendering has not been tested. No live deployment or user access was tested.
