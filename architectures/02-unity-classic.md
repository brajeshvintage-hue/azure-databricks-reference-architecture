# 04B · Classic compute — Unity Catalog

![UC classic identity, governance and data path](../diagrams/04b-uc-classic.png)

[Vector SVG](../diagrams/04b-uc-classic.svg) · [Editable Draw.io](../diagrams/04b-uc-classic.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## Purpose and reading the diagram

This is the recommended reference for classic Azure Databricks workloads requiring customer-controlled hybrid networking and Unity Catalog-governed ADLS access. It illustrates managed identity via Access Connector, with distinct human/compute authorization and network paths. Network architecture is largely the same as legacy classic; governance and credential handling differ.

| Diagram element | Role |
|---|---|
| Workspace UI/API and front-end PE | User/API access to the managed workspace; client DNS and Entra/workspace permissions required. |
| SCC relay and back-end PE | Cluster-initiated control channel; classic back-end Private Link is an independent workspace connectivity decision. |
| Unity Catalog | Regional metastore and data governance service with catalog/schema/table privileges, external locations and credential configuration. |
| Host and container subnets | Customer-controlled classic subnet pair, separate NSG/UDR requirements; driver, workers and Spark runtime represent execution. |
| DFS and Blob PEs | Private connection to storage subresources. Data uses actual supported endpoint needed by operation; neither PE grants permissions. |
| Access Connector MI | Azure resource referencing the system- or user-assigned managed identity used by the UC storage credential. Logical authorization link, not proxy. |
| ADLS Gen2 | Data service; scoped Azure storage authorization and optional ACLs applied to identity/credential in use. |

### Trace one governed table read

1. The engineer or job submits a request under an authorized Databricks principal (job run-as for jobs).
2. Classic compute is provisioned in the dedicated subnet pair, connects to the SCC relay, and evaluates the governed request in an eligible UC-enabled access mode.
3. For a table read, UC evaluates catalog visibility/binding, USE CATALOG, USE SCHEMA and SELECT as applicable, resolves the table's data location, and coordinates scoped credentials for eligible storage access.
4. The Azure Access Connector MI is referenced by the storage credential; grant only required Azure data access to that identity. UC privilege and the identity's Azure authorization both matter.
5. Spark sends storage requests directly over HTTPS using the chosen private endpoint path; DNS, routing and RBAC/ACL remain independent checks. A credential reference arrow does not describe the packet route.

For external tables the external location binds an approved URL with a storage credential. Managed table storage is configured at the supported UC metastore/catalog/schema level, and permissions should be through tables/volumes rather than unnecessary direct file grants. The backend PE does not carry ADLS traffic.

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

## Acceptance and troubleshooting walkthrough

| Test / failure | Layer to inspect |
|---|---|
| Human can open workspace but cannot SELECT | Account group provisioning, workspace binding, catalog/schema/table privileges. |
| Job succeeds as engineer but fails scheduled | Job run-as principal, compute access mode, credential and grants; not engineer's personal access. |
| Storage credential/location validation fails | Access Connector identity ID, assigned Azure data role/scope, path, RBAC/ACL, network and feature support. |
| UC privilege passes, storage request times out | DNS, endpoint approval, effective classic route, outbound NSG and planned firewall path. |
| Direct ABFSS outside UC succeeds for unauthorized engineer | Review direct Azure roles, key/SAS permissions, legacy cluster config and storage firewall. Remove unintended bypass. |
| User has grants but query from DEV to PROD fails | Expected if catalog binding excludes DEV; validate intentionally. |

Run a minimal read/write test against a non-sensitive authorized lab table or volume; execute a negative test with a principal without privileges, and a test from a blocked workspace. Review access logs without revealing credentials. Do not imply that a workspace admin can always read all data. Determine metastore ownership and exception policy.

## Architect interview explanation

"With UC classic, I retain VNet injection, SCC, NSGs, UDRs and storage Private Link from the classic network baseline. What changes is the governed authorization: UC evaluates the job's privileges and location, then coordinates scoped storage credentials backed by the Access Connector identity. Runtime-to-ADLS traffic still takes the actual private network path. This lets me isolate data rights from workspace and deployment rights."

Related: [identity](03-identity.md), [private DNS](02a-private-dns.md), [environment governance](05-governance.md).

## Official references

- [Storage credentials](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)
- [Connect UC to cloud storage](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/)
- [Create a metastore](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/create-metastore)
- [Unity Catalog privileges](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/manage-privileges/privileges)

The job run-as identity differs from the underlying storage credential. For legacy migration, verify ownership, grants, lineage and rollback incrementally; verify storage firewall compatibility when choosing the credential model.
