# Legacy classic compute
Historical pattern for migration analysis, not recommended for new deployments.

```mermaid
flowchart TB
 U[User or job identity] --> W[Workspace control plane]
 W --> C[Classic Spark compute in customer VNet]
 C --> H[Hive Metastore metadata]
 C -.-> K[Secret scope / Key Vault]
 C -.-> E[Entra ID OAuth token]
 C ==> P[Storage private endpoint]
 P ==> S[ADLS Gen2]
```
Thin arrows: logical operations; dashed: authentication or secret retrieval; thick: data traffic. Metastore placement varies by configuration.

Spark may access ABFSS directly or through legacy DBFS mounts. Service principal OAuth uses tenant ID, client ID and a securely retrieved secret. SAS and shared keys are historical alternatives with different authorization models. Identity-based access requires appropriate Azure RBAC or ACL permissions. DNS, routing and storage firewall must permit the connection.

Deployment: provision workspace, delegated host/container subnets, secure cluster connectivity, storage and private DNS; configure secret scope and compute policy. Validate token acquisition and storage access separately. Avoid new mounts and migrate to Unity Catalog.

References: [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject), [DBFS mounts](https://learn.microsoft.com/en-us/azure/databricks/dbfs/mounts), [Storage access](https://learn.microsoft.com/en-us/azure/databricks/connect/storage/azure-storage).
