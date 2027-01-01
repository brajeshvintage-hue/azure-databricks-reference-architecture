# Azure Databricks Enterprise Reference Architecture

An infrastructure-first reference for designing, securing, deploying and operating an enterprise Azure Databricks platform. Intended for Azure platform engineers, solution architects and data engineers moving into platform engineering.

![Enterprise Azure data platform topology](diagrams/00-overview.png)

Explore the 12 chapters below, one for each V3 diagram. Each explains the topology, components, connectivity or authorization flows, implementation decisions, validation and architecture decision reviews. The [diagram catalog](diagrams/README.md) also links to the editable sources.

## 12 architecture views

Read in the order shown. The original three compute chapter filenames are retained for existing links.

| View | Architecture chapter | Diagram | Design outcome |
|---|---|---|---|
| 00 | [Enterprise topology](architectures/00-enterprise-overview.md) | [PNG](diagrams/00-overview.png) | End-to-end planes and data/control paths |
| 01 | [Landing zone and hub-spoke](architectures/01-foundation.md) | [PNG](diagrams/01-foundation.png) | Subscriptions, address planning, subnet and peering topology |
| 01A | [Hybrid routing / ExpressRoute](architectures/01a-hybrid-routing.md) | [PNG](diagrams/01a-hybrid-routing.png) | JDBC forward/return routing and firewall inspection |
| 02 | [NSG, UDR and network paths](architectures/02-network-paths.md) | [PNG](diagrams/02-network-paths.png) | Private endpoint, forced egress and service-endpoint paths |
| 02A | [Private endpoints and DNS](architectures/02a-private-dns.md) | [PNG](diagrams/02a-private-dns.png) | Hybrid DNS, workspace, DFS/Blob private access |
| 03 | [Identity and access](architectures/03-identity.md) | [PNG](diagrams/03-identity.png) | Entra, PIM, CI federation, RBAC, UC and storage identity |
| 04A | [Classic / Hive metastore](architectures/01-legacy-classic.md) | [PNG](diagrams/04a-legacy-classic.png) | Legacy Spark OAuth and migration |
| 04B | [Classic / Unity Catalog](architectures/02-unity-classic.md) | [PNG](diagrams/04b-uc-classic.png) | Customer VNet, Access Connector and governed storage |
| 04C | [Serverless / Unity Catalog / NCC](architectures/03-unity-serverless.md) | [PNG](diagrams/04c-uc-serverless.png) | Managed network and endpoint approval |
| 05 | [Governance and isolation](architectures/05-governance.md) | [PNG](diagrams/05-07-govern-operate.png) | Azure Policy, UC bindings and DEV/QA/PROD controls |
| 06 | [Federated infrastructure delivery](architectures/06-deployment.md) | [PNG](diagrams/06-deployment.png) | Reviewed Terraform, state, OIDC and release gates |
| 07 | [Observability and operations](architectures/07-operations.md) | [PNG](diagrams/07-operations.png) | Telemetry, diagnosis, reliability and cost controls |

## Supplementary architecture view

| View | Architecture chapter | Diagram | Design outcome |
|---|---|---|---|
| 04B1 | [Workspace provisioning and managed resources](architectures/04b1-workspace-resources.md) | [PNG](diagrams/04b1-workspace-resources.png) | Workspace storage, automatic UC setup, separate enterprise storage identities and file-event dependencies |

The 12 core views remain unchanged; this supplemental view explains the managed-resource boundary without implying that all workspaces have the same resource inventory.

## Roadmap

Follow the dependency order rather than starting with a workspace.

| Stage | Reference | Design outcome |
|---|---|---|
| 1. Azure foundation | [Landing zone and address planning](architectures/01-foundation.md) · [Hybrid routing](architectures/01a-hybrid-routing.md) | Subscription, resource group, hub/spoke, CIDR and hybrid connectivity |
| 2. Network and security | [Network paths](architectures/02-network-paths.md) · [Private DNS](architectures/02a-private-dns.md) | Explicit routes, firewall inspection, private connectivity, SCC |
| 3. Identity | [Identity and authorization](architectures/03-identity.md) | Separate human, deployment and data identities |
| 4. Platform | [Legacy classic](architectures/01-legacy-classic.md) · [Unity Catalog classic](architectures/02-unity-classic.md) · [Unity Catalog serverless](architectures/03-unity-serverless.md) | Select the supported compute and credential model |
| 5. Governance | [Governance and isolation](architectures/05-governance.md) | Policy, catalogs, lineage and environment boundaries |
| 6. Infrastructure as code | [Delivery architecture](architectures/06-deployment.md) · [Terraform examples](terraform/README.md) | Repeatable provisioning and federated identity |
| 7. Operations | [Observability and operations](architectures/07-operations.md) | Observe, troubleshoot, control costs |

## Architecture at a glance

| | Legacy classic | UC classic | UC serverless |
|---|---|---|---|
| Compute network | Customer VNet, dedicated host/container subnets | Same VNet model | Databricks-managed serverless network |
| Data identity | Spark OAuth SPN, legacy SAS/key or passthrough | UC storage credential (managed identity via Access Connector preferred; SPN alternative) | UC credential; no customer compute subnet |
| Data governance | Hive metadata + storage authorization | UC objects, privileges and locations | UC objects, privileges and locations |
| Storage path | Private DNS and customer private endpoints | Private DNS and customer private endpoints | NCC-managed private endpoint rules where supported |
| Strategic use | Existing workloads and migration | Private hybrid and configurable workloads | Managed compute, when features/connectivity meet requirements |

These are original conceptual designs, not deployment screenshots or official vendor diagrams. All names and inputs are illustrative placeholders. No Azure resources have been deployed by this repository. Read the [architecture standards](docs/architecture-standards.md), [diagram catalog and source attribution](diagrams/README.md), [validation status](docs/validation.md) and [official reference index](docs/references.md). Terraform is a starting point, not a production landing zone or a demonstrated deployed environment.

## Platform engineering implementation guides

- [Lab 5A — Unity Catalog RBAC administration (AWS hands-on)](docs/databricks-unity-catalog-rbac-lab.md) — synthetic finance access request, non-admin grant/revoke tests, audit evidence and AWS/Azure/classic/serverless comparison.

- [Lab 6 — Classic compute policies and serverless administration (AWS hands-on)](docs/databricks-compute-administration-lab.md) — non-admin policy enforcement, access modes, job run-as, serverless usage, SQL warehouses, cost evidence and cleanup.

- [Account console and workspace lifecycle](docs/account-console-workspace-lifecycle.md) — first account admin, account configuration, workspace creation, operation and retirement.

- [Enterprise platform implementation walkthrough](docs/enterprise-platform-implementation-walkthrough.md)
- [Databricks client connectivity and integration support](docs/databricks-client-connectivity-runbook.md) — request intake, architecture, BI and application onboarding, private connectivity, access control and troubleshooting.
- [Development team onboarding and access management](docs/development-team-onboarding.md) — Entra groups, Azure RBAC, ADF, Databricks permissions, Unity Catalog and compute access.

- [Monitoring and operational runbook](docs/07-operations.md#monitoring-implementation-official-portal-walkthroughs) — Azure Monitor, Log Analytics, network and ADF diagnostics, Databricks workload monitoring and alerts.

## Start here

1. Establish the landing zone and validate network/DNS paths.
2. Choose the identity model and separate management-plane permissions from data access.
3. Compare the three compute models, including authentication, credential vending and actual data movement.
4. Review governance, CI and operational readiness before deciding to deploy.

Use the architecture review tables to assess realistic enterprise scenarios, compare design options and trade-offs, select a conditional reference decision, and define evidence required before approval. Record client-specific choices and exceptions using the [architecture decision record template](docs/architecture-standards.md#architecture-decision-record-template).

The original [minimal Terraform foundation](terraform/main.tf) is retained alongside the expanded independently configured examples.
