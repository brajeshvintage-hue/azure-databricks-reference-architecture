# Azure Databricks Enterprise Reference Architecture

An infrastructure-first reference for designing, securing, deploying and operating an enterprise Azure Databricks platform. Intended for Azure platform engineers, solution architects and data engineers moving into platform engineering.

![Enterprise Azure data platform topology](diagrams/00-overview.png)

Explore the [12-view architecture diagram catalog](diagrams/README.md) for detailed network, identity, platform, governance, deployment and operations diagrams.

## Roadmap

Follow the dependency order rather than starting with a workspace.

| Stage | Reference | Design outcome |
|---|---|---|
| 1. Azure foundation | [Landing zone and address planning](docs/01-foundation.md) | Subscription, resource group, hub/spoke, CIDR and hybrid connectivity |
| 2. Network and security | [Connectivity and DNS](docs/02-networking.md) | Explicit routes, firewall inspection, private connectivity, SCC |
| 3. Identity | [Identity and authorization](docs/03-identity.md) | Separate human, deployment and data identities |
| 4. Platform | [Legacy classic](architectures/01-legacy-classic.md) · [Unity Catalog classic](architectures/02-unity-classic.md) · [Unity Catalog serverless](architectures/03-unity-serverless.md) | Select the supported compute and credential model |
| 5. Governance | [Governance and isolation](docs/05-governance.md) | Policy, catalogs, lineage and environment boundaries |
| 6. Infrastructure as code | [Terraform and CI](terraform/README.md) | Repeatable provisioning and federated identity |
| 7. Operations | [Runbook](docs/07-operations.md) | Observe, troubleshoot, control costs |

## Architecture at a glance

| | Legacy classic | UC classic | UC serverless |
|---|---|---|---|
| Compute network | Customer VNet, dedicated host/container subnets | Same VNet model | Databricks-managed serverless network |
| Data identity | Spark OAuth SPN, legacy SAS/key or passthrough | UC storage credential (managed identity via Access Connector preferred; SPN alternative) | UC credential; no customer compute subnet |
| Data governance | Hive metadata + storage authorization | UC objects, privileges and locations | UC objects, privileges and locations |
| Storage path | Private DNS and customer private endpoints | Private DNS and customer private endpoints | NCC-managed private endpoint rules where supported |
| Strategic use | Existing workloads and migration | Private hybrid and configurable workloads | Managed compute, when features/connectivity meet requirements |

These are original conceptual designs, not deployment screenshots or official vendor diagrams. All names and inputs are illustrative placeholders. No Azure resources have been deployed by this repository. Read the [architecture standards](docs/architecture-standards.md), [diagram catalog and source attribution](diagrams/README.md), [validation status](docs/validation.md) and [official reference index](docs/references.md). Terraform is a starting point, not a production landing zone or a demonstrated deployed environment.

## Start here

1. Establish the landing zone and validate network/DNS paths.
2. Choose the identity model and separate management-plane permissions from data access.
3. Compare the three compute models, including authentication, credential vending and actual data movement.
4. Review governance, CI and operational readiness before deciding to deploy.

For interviews, use the diagrams to explain the decision, describe one packet path, identify the authorization boundary, and demonstrate how you would validate it without granting unnecessary privileges.

The original [minimal Terraform foundation](terraform/main.tf) is retained alongside the expanded independently configured examples.
