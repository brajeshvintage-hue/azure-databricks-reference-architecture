# Architecture diagram standards

Use original diagrams based on documented Azure and Databricks capabilities. Use official SVG service icons without altering their appearance. Use SVG for publication and retain editable source where practical. PNG exports are optional.

- Show subscription, resource group, VNet and subnet boundaries where relevant.
- Distinguish management, control, compute and data planes.
- Label traffic direction, protocols and trust boundaries. Distinguish logical dependencies, authentication and actual data paths in the legend.
- Use symbolic address ranges and resource names only.
- Cite the source for each material architectural decision; link official reference diagrams rather than copying them without checking reuse terms.
- Identify assumptions, regional constraints and untested configurations.

## Official references

- [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/)
- [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/)
- [Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/)

## Review gate

Verify icon provenance, diagram readability, DNS resolution, routing and return paths, identity boundaries, storage authorization, and deployment validation status before publication as a completed reference design.
