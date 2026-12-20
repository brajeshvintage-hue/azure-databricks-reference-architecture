# Classic compute with Unity Catalog
Recommended for workloads requiring customer-controlled networking and governed data. Deploy Premium workspace with VNet injection and SCC; separate host/container delegated subnets, NSGs, UDRs, private DNS and ADLS endpoints. Attach regional metastore; use supported compute access mode and policies.

Create Access Connector with managed identity when supported; grant appropriate storage data role, configure UC storage credential referencing connector and identity, create external location with abfss path, then grant catalog/schema/table privileges to groups. Alternative: supported service-principal storage credential with secret rotation; confirm storage firewall compatibility before choosing. Job run-as identity is distinct from storage credential. UC checks permissions and brokers access; compute reads/writes storage directly, not through connector.

Validate authorized SELECT and denied unauthorized SELECT, external location validation, private DNS, audit events, no direct storage bypass for ordinary users. Migrate legacy tables and mounts incrementally; verify ownership, grants, lineage and rollback. No live validation.

[Unity Catalog documentation](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/) · [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
