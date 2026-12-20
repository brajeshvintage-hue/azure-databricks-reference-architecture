# Diagram catalog — V3

Original topology-first reference designs, inspired by the Azure Architecture Center's visual conventions. These are not official Microsoft or Databricks diagrams.

| Architecture view | SVG | PNG | Editable source |
|---|---|---|---|
| Enterprise topology | [SVG](00-overview.svg) | [PNG](00-overview.png) | [Draw.io](00-overview.drawio) |
| Landing zone and hub-spoke | [SVG](01-foundation.svg) | [PNG](01-foundation.png) | [Draw.io](01-foundation.drawio) |
| Hybrid routing / ExpressRoute | [SVG](01a-hybrid-routing.svg) | [PNG](01a-hybrid-routing.png) | [Draw.io](01a-hybrid-routing.drawio) |
| NSG, UDR and network paths | [SVG](02-network-paths.svg) | [PNG](02-network-paths.png) | [Draw.io](02-network-paths.drawio) |
| Private Link and DNS | [SVG](02a-private-dns.svg) | [PNG](02a-private-dns.png) | [Draw.io](02a-private-dns.drawio) |
| Identity and access | [SVG](03-identity.svg) | [PNG](03-identity.png) | [Draw.io](03-identity.drawio) |
| Classic / Hive metastore | [SVG](04a-legacy-classic.svg) | [PNG](04a-legacy-classic.png) | [Draw.io](04a-legacy-classic.drawio) |
| Classic / Unity Catalog | [SVG](04b-uc-classic.svg) | [PNG](04b-uc-classic.png) | [Draw.io](04b-uc-classic.drawio) |
| Serverless / Unity Catalog / NCC | [SVG](04c-uc-serverless.svg) | [PNG](04c-uc-serverless.png) | [Draw.io](04c-uc-serverless.drawio) |
| Governance and isolation | [SVG](05-07-govern-operate.svg) | [PNG](05-07-govern-operate.png) | [Draw.io](05-07-govern-operate.drawio) |
| Federated infrastructure delivery | [SVG](06-deployment.svg) | [PNG](06-deployment.png) | [Draw.io](06-deployment.drawio) |
| Observability and operations | [SVG](07-operations.svg) | [PNG](07-operations.png) | [Draw.io](07-operations.drawio) |

White backgrounds, nested network and ownership boundaries, official Azure icons, and orthogonal arrows distinguish resources and paths. Thick solid lines indicate data/network traffic, dashed lines indicate authorization or credential association, and thin lines indicate configuration/association. Diagrams are conceptual views, not packet captures; consult the architecture chapters for assumptions and required validations. Subnet sizes and identifiers are illustrative.

## Assets and source

Service icons are sourced directly from the official [Microsoft Azure Architecture Center icon download](https://learn.microsoft.com/en-us/azure/architecture/icons/), Azure_Public_Service_Icons_V25.zip. The original assets and exact package paths and SHA-256 hashes are in [icons/README.md](icons/README.md). Original icon shapes and colors are preserved. Microsoft product marks remain subject to Microsoft's terms. Logical components without an exact service icon use text labels. Design inspiration: [Azure hub-spoke architecture](https://learn.microsoft.com/en-us/azure/architecture/networking/architecture/hub-spoke).

Rebuild with `python scripts/build_diagrams.py --png` (Python 3 and Inkscape; Pillow is optional). Run `python scripts/validate_repo.py` to check generated assets and Markdown references. SVG and Draw.io embed the original service icons; the PNG export increases the intrinsic rasterization resolution for readability. Draw.io uses editable text, shapes and free-floating orthogonal connectors; native editor rendering has not been independently tested.
