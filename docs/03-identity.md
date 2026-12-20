# 03 · Identity and authorization

For the full V3 diagram walkthrough, see the [dedicated architecture chapter](../architectures/03-identity.md).

![Identity and authorization planes](../diagrams/03-identity.svg)

[PNG](../diagrams/03-identity.png) · [Editable Draw.io](../diagrams/03-identity.drawio)

| Identity | Purpose |
|---|---|
| Human Entra ID | SSO, MFA/Conditional Access, eligible privileged roles via PIM; workspace membership and UC grants separately |
| Deployment workload identity | OIDC federation from CI, short-lived token; least-privileged ARM and state access; separate Azure and Databricks grants |
| Service principal (SPN) | Application identity, e.g. legacy Spark OAuth or UC storage credential alternative where supported |
| Managed identity | Azure-managed Entra service principal without user-managed secret; system-assigned tied to resource lifecycle, user-assigned separately managed and reusable |
| Databricks Access Connector | Azure resource exposing managed identity to eligible Databricks integration; not itself a network connector or a storage permission |

ARM roles authorize infrastructure actions; Storage Blob Data roles authorize Entra-based data access at scope. ADLS ACLs can grant fine-grained access when RBAC has not already granted the action; an ACL cannot deny an action already allowed by an applicable RBAC grant. UC grants form an independent governance layer. A workspace Contributor role does not by itself provide storage data access. Avoid account keys/SAS for new architecture; their authorization is not the same as Entra OAuth. Protect Key Vault with secret-specific RBAC/access policies, private connectivity as needed, rotation and logging; do not store raw values in notebooks or Terraform inputs/state.

## Portal/lab

1. Entra ID → Groups → create role-aligned groups; PIM → eligible roles, approval and activation policy. Check account/workspace identity provisioning and grants.
2. For managed storage access, Azure → Access Connector for Azure Databricks → create with system- or user-assigned identity. For UAMI first create Managed Identity resource; attach it to connector.
3. Storage account/container → Access control (IAM) → grant minimum Storage Blob Data role to credential's identity at appropriate scope. Check hierarchical namespace/ACL design and allowed network path.
4. Databricks Catalog Explorer → External Data → Credentials → create storage credential using connector resource ID (and UAMI ID if applicable). For eligible SPN alternative configure separately; use a securely managed credential. Create external location and grant only required UC privileges. See stage 4.
5. For legacy Spark, if migration requires it, store SPN secret in approved Key Vault and access via supported secret scope; configure Spark OAuth using secret reference. Key Vault-backed secret scope permission model must be verified for the chosen setup.

## Validation and limitations

Use distinct identities for deployment and data; test positive and denied UC permissions, token acquisition, storage RBAC/ACL and private connectivity independently. Review role assignment scope, group membership, token expiry and conditional access. Never log tokens. PIM and Conditional Access features depend on tenant licenses. An Access Connector is required for a UC Azure managed-identity credential, not all UC workspaces or all OAuth workflows.

## Official references

- [Azure managed identity overview](https://learn.microsoft.com/en-us/azure/active-directory/msi-overview)
- [Workload identity federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation)
- [UC storage credential](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)
- [Legacy Azure storage access](https://learn.microsoft.com/en-us/azure/databricks/connect/storage/azure-storage)
- [Azure RBAC overview](https://learn.microsoft.com/en-gb/azure/role-based-access-control/overview)
- [Microsoft Entra PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure)
- [ADLS authorization model: RBAC, ABAC and ACLs](https://learn.microsoft.com/en-us/azure/storage/blobs/data-lake-storage-access-control-model)

Include emergency access, group access reviews and job run-as identity distinct from the storage credential. Test deployment without blob data access and runtime identity without ARM write access. See [Key Vault documentation](https://learn.microsoft.com/en-us/azure/key-vault/) for secret lifecycle and permissions.
