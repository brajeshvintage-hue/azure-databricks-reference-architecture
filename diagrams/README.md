# Diagram catalog — V3

Original topology-first reference designs, inspired by the Azure Architecture Center's visual conventions. These are not official Microsoft or Databricks diagrams.

| Architecture view | Detailed architecture chapter | SVG | PNG | Editable source |
|---|---|---|---|---|
| Enterprise topology | [Chapter 00](../architectures/00-enterprise-overview.md) | [SVG](00-overview.svg) | [PNG](00-overview.png) | [Draw.io](00-overview.drawio) |
| Landing zone and hub-spoke | [Chapter 01](../architectures/01-foundation.md) | [SVG](01-foundation.svg) | [PNG](01-foundation.png) | [Draw.io](01-foundation.drawio) |
| Hybrid routing / ExpressRoute | [Chapter 01A](../architectures/01a-hybrid-routing.md) | [SVG](01a-hybrid-routing.svg) | [PNG](01a-hybrid-routing.png) | [Draw.io](01a-hybrid-routing.drawio) |
| NSG, UDR and network paths | [Chapter 02](../architectures/02-network-paths.md) | [SVG](02-network-paths.svg) | [PNG](02-network-paths.png) | [Draw.io](02-network-paths.drawio) |
| Private Link and DNS | [Chapter 02A](../architectures/02a-private-dns.md) | [SVG](02a-private-dns.svg) | [PNG](02a-private-dns.png) | [Draw.io](02a-private-dns.drawio) |
| Identity and access | [Chapter 03](../architectures/03-identity.md) | [SVG](03-identity.svg) | [PNG](03-identity.png) | [Draw.io](03-identity.drawio) |
| Classic / Hive metastore | [Chapter 04A](../architectures/01-legacy-classic.md) | [SVG](04a-legacy-classic.svg) | [PNG](04a-legacy-classic.png) | [Draw.io](04a-legacy-classic.drawio) |
| Classic / Unity Catalog | [Chapter 04B](../architectures/02-unity-classic.md) | [SVG](04b-uc-classic.svg) | [PNG](04b-uc-classic.png) | [Draw.io](04b-uc-classic.drawio) |
| Serverless / Unity Catalog / NCC | [Chapter 04C](../architectures/03-unity-serverless.md) | [SVG](04c-uc-serverless.svg) | [PNG](04c-uc-serverless.png) | [Draw.io](04c-uc-serverless.drawio) |
| Governance and isolation | [Chapter 05](../architectures/05-governance.md) | [SVG](05-07-govern-operate.svg) | [PNG](05-07-govern-operate.png) | [Draw.io](05-07-govern-operate.drawio) |
| Federated infrastructure delivery | [Chapter 06](../architectures/06-deployment.md) | [SVG](06-deployment.svg) | [PNG](06-deployment.png) | [Draw.io](06-deployment.drawio) |
| Observability and operations | [Chapter 07](../architectures/07-operations.md) | [SVG](07-operations.svg) | [PNG](07-operations.png) | [Draw.io](07-operations.drawio) |

## Supplementary architecture view

| Architecture view | Detailed architecture chapter | SVG | PNG | Editable source |
|---|---|---|---|---|
| Workspace provisioning and managed resources (04B1) | [Chapter 04B1](../architectures/04b1-workspace-resources.md) | [SVG](04b1-workspace-resources.svg) | [PNG](04b1-workspace-resources.png) | [Draw.io](04b1-workspace-resources.drawio) |

White backgrounds, nested network and ownership boundaries, official Azure icons, and orthogonal arrows distinguish resources and paths. Thick solid lines indicate data/network traffic, dashed lines indicate authorization or credential association, and thin lines indicate configuration/association. Diagrams are conceptual views, not packet captures; consult the architecture chapters for assumptions and required validations. Subnet sizes and identifiers are illustrative.

## Assets and source

Service icons are sourced directly from the official [Microsoft Azure Architecture Center icon download](https://learn.microsoft.com/en-us/azure/architecture/icons/), Azure_Public_Service_Icons_V25.zip. The original assets and exact package paths and SHA-256 hashes are in [icons/README.md](icons/README.md). Original icon shapes and colors are preserved. Microsoft product marks remain subject to Microsoft's terms. Logical components without an exact service icon use text labels. Design inspiration: [Azure hub-spoke architecture](https://learn.microsoft.com/en-us/azure/architecture/networking/architecture/hub-spoke).

Rebuild with `python scripts/build_diagrams.py --png` (Python 3 and Inkscape; Pillow is optional). Run `python scripts/validate_repo.py` to check generated assets and Markdown references. SVG and Draw.io embed the original service icons; the PNG export increases the intrinsic rasterization resolution for readability. Draw.io uses editable text, shapes and free-floating orthogonal connectors; native editor rendering has not been independently tested.
