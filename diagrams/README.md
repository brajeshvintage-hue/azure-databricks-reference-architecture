# Diagram catalog

Original reference designs; none is a Microsoft or Databricks official architecture diagram.

| Design | SVG | PNG | Editable source |
|---|---|---|---|
| Foundation | [SVG](01-foundation.svg) | [PNG](01-foundation.png) | [Draw.io](01-foundation.drawio) |
| Network paths | [SVG](02-network-paths.svg) | [PNG](02-network-paths.png) | [Draw.io](02-network-paths.drawio) |
| Identity | [SVG](03-identity.svg) | [PNG](03-identity.png) | [Draw.io](03-identity.drawio) |
| Legacy classic | [SVG](04a-legacy-classic.svg) | [PNG](04a-legacy-classic.png) | [Draw.io](04a-legacy-classic.drawio) |
| UC classic | [SVG](04b-uc-classic.svg) | [PNG](04b-uc-classic.png) | [Draw.io](04b-uc-classic.drawio) |
| UC serverless | [SVG](04c-uc-serverless.svg) | [PNG](04c-uc-serverless.png) | [Draw.io](04c-uc-serverless.drawio) |
| Governance/operations | [SVG](05-07-govern-operate.svg) | [PNG](05-07-govern-operate.png) | [Draw.io](05-07-govern-operate.drawio) |

Dark backgrounds, contrasting labels, distinct plane boundaries, gray links and line-pattern legends distinguish configuration/authentication from data-plane paths. Links are conceptual dependencies, not a packet-level trace or a promise that every depicted connection traverses the same appliance. Follow the related chapter for conditions and path-specific checks.

## Assets and source

The Microsoft Azure architecture service SVGs were obtained unmodified from the public [Azure icon pack mirror](https://github.com/jajera/azure-icons) (tree snapshot 0c186c306078f83c2a44f42533a0f80e5de9024f), embedded in light tiles without recoloring/distortion, and are used for architecture documentation according to [Microsoft Azure architecture icon guidance](https://learn.microsoft.com/en-us/azure/architecture/icons/). The mirror identifies the collection as Azure architecture icons; files were not independently compared byte-for-byte to the current official Microsoft download. Microsoft product marks and icons remain subject to Microsoft's terms, not a new license from this repository. Labels are used for components where the exact icon is not included. Design inspiration: [Azure hub-spoke architecture](https://learn.microsoft.com/en-us/azure/architecture/networking/architecture/hub-spoke).

Rebuild SVG and Draw.io from the original generator: `python scripts/build_diagrams.py`. Export SVG to PNG with Inkscape (e.g. `inkscape diagrams/01-foundation.svg --export-filename=diagrams/01-foundation.png`). Draw.io sources contain editable shapes, connectors, and embedded SVG images.
