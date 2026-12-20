# 05 · Governance, data ownership and DEV/QA/PROD isolation

![05 · Governance, data ownership and DEV/QA/PROD isolation](../diagrams/05-07-govern-operate.png)

[Vector SVG](../diagrams/05-07-govern-operate.svg) · [Editable Draw.io](../diagrams/05-07-govern-operate.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Apply governance at both the Azure resource boundary and Databricks data boundary, using explicit environment segregation. Azure Policy, Entra/RBAC and Unity Catalog do different things. The diagram uses dedicated environment subscriptions, workspaces, managed identities, catalogs and lakes. This is the stronger illustrative isolation model; a smaller deployment may use separate resource groups, but must justify compensating measures.

## 2. Reading the governance diagram

| Boundary or component | Design responsibility |
|---|---|
| Tenant / management groups | Group Azure subscriptions for inherited baseline resource policies and RBAC. |
| Azure Policy | Audit/deny/modify supported ARM resource configurations; use policy initiatives and monitored compliance. |
| PIM / RBAC | Scope and activate approved Azure administrative privileges; not catalog grants. |
| Regional Unity Catalog metastore | Central data-governance metadata and privileges for attached workspaces. Catalog and credential/location binding decisions enforce environment visibility. |
| Discovery / lineage integration | Approved catalog/lineage and scan process across the estate; discovery is not access authorization. |
| DEV, QA, PROD subscriptions/workspaces | Independent workload lifecycle, compute, deployment/release and environment boundaries. |
| Per-environment catalog and lake | Control which data objects and storage paths an environment is authorized to access. |
| Per-environment storage MI | Least-privilege storage credential identities; avoid production data rights in nonproduction identities. |

Dashed associations show governance and credential relationships, not data traffic flowing through a catalog. The thick storage paths are explained in the compute chapters. A regional metastore may govern more than one workspace; workspace-catalog bindings and grants must be deliberate. A separate subscription alone does not solve Unity Catalog cross-workspace exposure.

## 3. Policy and access design

| Control | Example design decision | Validation |
|---|---|---|
| Azure Policy at management group | Audit public access, allowed locations, tagging, diagnostics; deny/modify only after compatibility and exemption review. | Compliance report and safe nonproduction negative test. |
| Workspace-catalog binding | Bind production catalog to production workspace(s); use separate credentials and external location restrictions where appropriate. | Test an otherwise authorized principal in an unbound workspace; access must be denied. |
| Data grants | Allocate USE CATALOG/USE SCHEMA and necessary table or volume privileges to account-level groups and run-as identities. | Positive/negative tests per role. |
| Direct storage rights | Assign underlying Azure data roles only to approved credential/processing identities and required data owners. | Test direct access as unauthorized engineer, including indirect key access exposure. |
| Release isolation | Separate environment CI approvals, Terraform state, identities, workspaces and storage. | Nonproduction release cannot change PROD; approved release uses scoped identity. |
| Discovery/lineage | Scope scanning to supported metadata/data sources with authorized connector and network access. | Confirm sample assets and lineage, scanning permissions and data classification. |

Catalogs in a common metastore may otherwise be available from attached workspaces (subject to grants and default workspace-catalog exceptions); explicitly restrict sensitive production objects. For an environment that only requires monitoring access, granting a reader role in Azure or workspace UI is different from granting SELECT or storage access. Production rollout is not data entitlement. Document ownership, data classification, retention, audit and periodic access reviews.

## 4. Implementation sequence

1. Design management-group hierarchy and environmental boundaries; start with policy audit and review exceptions for managed platform resources, endpoint provisioning and regional requirements.
2. Provision separate workspace and storage for each environment; attach appropriate metastore(s) according to geography, residency and isolation requirements.
3. Configure account groups, workspace assignment and UC catalogs. Establish external locations and storage credentials per data domain/environment; bind catalogs, locations and credentials to intended workspaces where supported.
4. Assign operational access and jobs' run-as identities separately. Grant approved data privileges only; configure protected release approvals and monitor changes.
5. If using existing Purview integration, confirm currently supported scan and governance capabilities, its identity permissions and private network path. Do not assume that a scan grants or denies table access. For greenfield governance, re-evaluate the product lifecycle and Fabric alternatives rather than adopting an existing-estate integration by default.
6. Maintain an exception register with owner, rationale, expiry, compensating control and review evidence.

## 5. Acceptance and interview explanation

Demonstrate a DEV user can operate a nonproduction job, cannot access production lake or catalog, and cannot change production through ARM. Test a production deployment identity can perform its approved release without general data read privileges. Audit role changes, catalog grants, policy compliance and scan/lineage visibility. Review shared metastore blast radius and regional recovery requirements.

Interview: "Azure Policy governs infrastructure configuration, PIM/RBAC govern privileged resource access, and Unity Catalog governs data-plane privileges. I isolate both the release and the data boundary across environments, including workspace-catalog bindings and separate storage credentials. Discovery tools complement governance but do not replace UC enforcement."

Existing [governance notes and product lifecycle context](../docs/05-governance.md) provide additional background.

## Official references

- [Azure Policy overview](https://learn.microsoft.com/en-us/azure/governance/policy/overview)
- [Unity Catalog best practices](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/best-practices)
- [Workspace-catalog binding](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/access-control/workspace-catalog-binding)
- [Unity Catalog privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)
- [Purview existing-estate scanning and lifecycle notice](https://learn.microsoft.com/en-us/purview/register-scan-azure-databricks)
