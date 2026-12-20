# Azure Databricks Enterprise Reference Architecture

An infrastructure-first reference architecture for designing, securing, deploying and operating an enterprise Azure data platform.

## Architecture roadmap

| Stage | Domain | Scope |
|---|---|---|
| 01 | Azure infrastructure foundation | Resource groups, hub-spoke VNets, subnets, peering, ExpressRoute |
| 02 | Networking and security | NSGs, UDRs, Azure Firewall, private endpoints, private DNS, SCC |
| 03 | Identity and access | Entra ID, RBAC, PIM, managed identities, service principals, Key Vault |
| 04 | Databricks platform | Legacy Hive Metastore classic compute, Unity Catalog classic compute, Unity Catalog serverless |
| 05 | Governance | Azure Policy, Unity Catalog privileges, Purview, environment segregation |
| 06 | Infrastructure automation | Terraform modules, remote state, CI/CD, workload identity federation |
| 07 | Platform operations | Azure Monitor, Log Analytics, diagnostics, troubleshooting, cost management |

## Design approach

Build the infrastructure foundation first, then establish network connectivity and identity controls before introducing the Databricks workloads. Apply governance, automate deployment and establish operational controls.

Each stage is intended to include architecture diagrams, design decisions, configuration examples, validation steps and official documentation references.

## Official documentation

- [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/)
- [Azure Cloud Adoption Framework](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/)
- [Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/)
- [Databricks documentation](https://docs.databricks.com/)
- [Terraform documentation](https://developer.hashicorp.com/terraform/docs)

## Implementation reading order

- [docs/01-foundation.md](docs/01-foundation.md)
- [docs/02-networking.md](docs/02-networking.md)
- [docs/03-identity.md](docs/03-identity.md)
- [architectures/02-unity-classic.md](architectures/02-unity-classic.md)
- [architectures/03-unity-serverless.md](architectures/03-unity-serverless.md)
- [docs/05-governance.md](docs/05-governance.md)
- [docs/07-operations.md](docs/07-operations.md)
- [terraform/README.md](terraform/README.md)
- [terraform/main.tf](terraform/main.tf)
- [docs/validation.md](docs/validation.md)
- [Legacy classic architecture](architectures/01-legacy-classic.md)
- [Diagram standards](docs/architecture-standards.md)

## Project status

Work in progress. The roadmap describes the intended scope, not a claim of completed or production-tested deployments. Validate configurations, provider versions and regional availability before implementation.
