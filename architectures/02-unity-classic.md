# 04B · Classic compute — Unity Catalog

![UC classic identity, governance and data path](../diagrams/04b-uc-classic.svg)

[PNG](../diagrams/04b-uc-classic.png) · [Editable Draw.io](../diagrams/04b-uc-classic.drawio)

## Design and flow

Classic compute still resides in the customer VNet (host/container subnets, SCC, NSG/UDR). The same ADLS private endpoint/DNS connectivity applies. Unity Catalog is a control-plane governance service, not a replacement for network connectivity and not a storage proxy.

| Access pattern | Governance | Credential path |
|---|---|---|
| Managed or external table by catalog.schema.table | USE CATALOG, USE SCHEMA, SELECT/MODIFY etc. | UC resolves metadata and issues scoped temporary credentials for supported compute to access storage. Managed storage is configured at the appropriate metastore/catalog/schema scope; external tables use an external location. |
| Governed direct ABFSS path | External location with READ FILES/WRITE FILES as appropriate, supported access mode; use table/volume grants when possible | Same UC storage credential mechanism, not an extra Spark OAuth secret |
| Legacy direct ABFSS Spark OAuth | Separate legacy access path, not equivalent to UC-governed access; access mode/runtime restrictions apply | Runtime obtains token with configured SPN; requires storage-level permissions independently; potential governance bypass |

1. Workspace validates human/job identity and launches supported classic compute.
2. Runtime requests governed access; UC checks privileges and location/credential configuration. An external location binds a cloud URL to a storage credential. A storage credential represents cloud authentication, not a storage path.
3. For managed identity authentication create an Azure Databricks Access Connector with system-assigned or attached user-assigned managed identity. Register connector ID (and UAMI ID when applicable) in the UC storage credential; grant underlying identity storage data role. Azure's token and UC's scoped temporary storage credential are distinct conceptual layers. On supported setup UC vends scoped credentials to runtime; data flows directly between compute and storage.
4. A UC Azure service principal storage credential is an alternative where supported, with securely managed secret and limitations. It is not the same as configuring Spark OAuth directly. No Access Connector is necessary for the SPN alternative. Merely enabling UC does not make an Access Connector mandatory for every workspace, nor guarantee all workloads use UC. Do not assume Spark configuration OAuth is required for UC-governed tables.
5. Runtime uses private DNS and approved endpoint connection for data reads/writes; storage evaluates credential authorization.

## Portal/lab

Workspace/account console: verify metastore assignment and UC-compatible compute access mode. Azure: create connector and identity if choosing MI; grant targeted storage access; establish DFS/Blob private endpoints and DNS. Catalog Explorer → External Data → Credentials → create credential; External Locations → create location for approved path. Create catalog/schema and external table or configure approved managed storage root; set grants for a group/job. Validate table access and governed path separately. Use separate credentials/locations per environment and scope, not broad shared secrets.

## Validation and limitations

Verify metastore binding, credential validation, supported compute, storage permissions, catalog privileges and location assignment. Test with a group that can read a table but cannot access unrelated files, then test a user without UC privileges. Verify DNS/TLS from classic runtime. Legacy OAuth can coexist on supported compute but should be isolated and migrated; do not grant direct storage access to principals intended to be constrained through UC. The example does not enumerate every access mode/runtime limitation.

## Official references

- [Storage credentials](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)
- [Connect UC to cloud storage](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/)
- [Create a metastore](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/create-metastore)
- [Unity Catalog privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)

The job run-as identity differs from the underlying storage credential. For legacy migration, verify ownership, grants, lineage and rollback incrementally; verify storage firewall compatibility when choosing the credential model.
