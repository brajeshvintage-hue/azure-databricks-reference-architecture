# 04A · Classic compute — Hive metastore and legacy access

Historical pattern for migration analysis, not recommended for new deployments.

![Legacy classic compute](../diagrams/04a-legacy-classic.svg)

[PNG](../diagrams/04a-legacy-classic.png) · [Editable Draw.io](../diagrams/04a-legacy-classic.drawio)

## Flow and design decisions

1. User or job identity authenticates to the workspace; Databricks control plane orchestrates classic compute in customer VNet. Hive metastore resolves table metadata, not OAuth tokens or storage authorization.
2. Driver and workers execute Spark. Legacy direct ABFSS or DBFS mount configuration can use SPN OAuth (client ID, tenant, secret retrieved securely), SAS or account key as supported. Credential passthrough uses the user's identity on supported legacy compute; treat it as deprecated. DBFS mounts and root are deprecated; availability depends on workspace and runtime.
3. For SPN OAuth the runtime obtains an Entra token and sends it to ADLS. Azure Storage evaluates data-plane roles/ACLs. SAS and keys use different authorization models; Hive table permissions do not substitute for storage authorization. Do not call a service principal a system-assigned managed identity.
4. Network/data path is separate: runtime → DNS/routing/NSG → private DFS/Blob endpoints → ADLS storage. It need not traverse Key Vault, Hive or Entra on each data packet.

Example legacy Spark properties (illustrative only; no values or secrets):
```text
spark.hadoop.fs.azure.account.auth.type.<storage>.dfs.core.windows.net OAuth
spark.hadoop.fs.azure.account.oauth.provider.type.<storage>.dfs.core.windows.net org.apache.hadoop.fs.azurebfs.oauth2.ClientCredsTokenProvider
spark.hadoop.fs.azure.account.oauth2.client.id.<storage>.dfs.core.windows.net <application-id>
spark.hadoop.fs.azure.account.oauth2.client.secret.<storage>.dfs.core.windows.net {{secrets/<scope>/<secret-name>}}
spark.hadoop.fs.azure.account.oauth2.client.endpoint.<storage>.dfs.core.windows.net https://login.microsoftonline.com/<tenant-id>/oauth2/token
```

## Portal/lab sequence

Provision classic workspace with two delegated subnets, SCC, storage private endpoints/DNS. Create dedicated SPN, assign data role at minimum scope, store secret in approved scope. Compute → applicable legacy policy/access mode → Advanced options → Spark config. Use a test path with non-sensitive sample data. Resolve table metadata separately; inspect mount dependencies without revealing credentials.

## Validation and limitations

Test DNS, TCP 443, token acquisition and authorization separately (read/write only against approved lab location), then negative access with unauthorized identity. Rotate or retire secret; do not publish it or grant unrestricted cluster access. Legacy direct access may bypass UC governance. Migrate mounts/table locations and cluster settings to UC external locations, privileges and supported compute; avoid new mounts.

## Official references

- [VNet injection](https://learn.microsoft.com/en-us/azure/databricks/security/network/classic/vnet-inject)
- [Legacy Azure storage connectivity](https://learn.microsoft.com/en-us/azure/databricks/connect/storage/azure-storage)
- [DBFS and mounts deprecation](https://learn.microsoft.com/en-us/azure/databricks/dbfs/)
