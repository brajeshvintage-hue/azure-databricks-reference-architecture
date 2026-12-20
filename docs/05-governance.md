# 05 · Governance and environment isolation

For the full V3 diagram walkthrough, see the [dedicated architecture chapter](../architectures/05-governance.md).

![Governance, deployment and operations](../diagrams/05-07-govern-operate.svg)

[PNG](../diagrams/05-07-govern-operate.png) · [Editable Draw.io](../diagrams/05-07-govern-operate.drawio)

## Decisions

| Layer | Mechanism | Boundary |
|---|---|---|
| Azure resource management | Management groups, Azure Policy initiatives, role assignments, locks | ARM policy evaluates resource settings; not data-table entitlements |
| Identity | Entra groups, PIM, access review, workload identity | Human and nonhuman identities separately |
| Data governance | UC metastore, workspace bindings, catalogs, schemas, grants, external locations, lineage | Data access on governed compute; prevent direct-storage bypass |
| Discovery and estate governance | Microsoft Purview catalog and supported scans/integration | Discovery/lineage and governance insights do not replace UC enforcement |
| Environments | Separate dev/test/prod subscriptions or resource groups per risk, workspaces, storage and credential scopes | No production data by default in non-production; audited release workflow |

Policy examples: audit/deny public exposure where compatible, enforce tags/regions and diagnostic settings. Start in audit; test platform-managed resources and private-link dependencies before deny. Exceptions must have owner, expiry and rationale. Use policy to protect Azure configurations, not assume it enforces UC grants. Define data ownership, classification/retention, least-privilege group grants and catalog lifecycle. Use workspace/catalog binding to limit exposure, and review direct ADLS roles.

## Portal/lab

Azure Policy → Definitions/Initiatives → Assignments at appropriate scope; inspect compliance and exemptions. Databricks Catalog Explorer → catalog/workspace bindings and permissions → grant to group. Microsoft Purview → Data Map/data sources → select supported Databricks UC integration; configure approved scanning identity, endpoints/network path and permissions; verify supported connector/version. Build separate CI environment approvals for production.

## Validate and limitations

Test policy audit reports, denial only on illustrative nonproduction resource if authorized, ownership, positive/negative UC grants, direct-storage access, lineage and Purview scan completeness. Purview support/licensing and network placement vary; a scan does not grant data access. UC regional metastore design, workspace binding and data residency must be decided by deployment-specific requirements.

## Official references

- [UC best practices](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/best-practices)
- [UC privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)
- [Purview and UC data quality integration](https://learn.microsoft.com/en-us/purview/unified-catalog-data-quality-azure-databricks-unity-catalog)
- [Azure Policy overview](https://learn.microsoft.com/en-us/azure/governance/policy/overview)
- [Purview UC registration and scanning](https://learn.microsoft.com/en-us/purview/register-scan-azure-databricks-unity-catalog?tabs=MI)

**Lifecycle note (December 2026):** Microsoft documentation now announces retirement of Purview's data governance products (not Purview data security/compliance), with existing governance capabilities in maintenance mode through November 12, 2027 and no new data governance accounts. Governance capabilities are moving to Microsoft Fabric. Treat the depicted Purview scan as an existing-estate integration and evaluate Fabric governance for greenfield architecture; see the retirement notice in [Microsoft's Databricks scanning documentation](https://learn.microsoft.com/en-us/purview/register-scan-azure-databricks).
