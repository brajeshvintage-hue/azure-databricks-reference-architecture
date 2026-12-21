# 03 · Identity, access and authorization — Entra ID, Azure RBAC and Unity Catalog

![03 · Identity, access and authorization — Entra ID, Azure RBAC and Unity Catalog](../diagrams/03-identity.png)

[Vector SVG](../diagrams/03-identity.svg) · [Editable Draw.io](../diagrams/03-identity.drawio) · [All 12 architecture views](../README.md#12-architecture-views)


**Workspace-support identity versus UC storage identity:** See [04B1](04b1-workspace-resources.md). A provisioned workspace UAMI and an automatically created UC Access Connector can coexist as distinct identities. Check the connector identity configuration, role scope and actual storage credential; neither resource alone implies enterprise data authorization.

## 1. Purpose and architecture decision

Separate who can administer the Azure resources, who can use a Databricks workspace, who can deploy code, and which credential accesses the actual data. Network reachability is necessary but insufficient. The diagram shows four identity paths and their independent authorization points; an identity line is not a packet route.

## 2. Identity and resource boundaries

| Principal / control in diagram | Scope and role |
|---|---|
| Human engineer and Entra group | Human SSO, MFA/Conditional Access and group assignment. Account/workspace access must be granted separately. |
| PIM | Time-bound activation of eligible privileged human roles, subject to approval/MFA settings. It is not the runtime credential or a substitute for RBAC. |
| App registration / federated service principal | CI deployment identity. An external pipeline assertion can be exchanged for a short-lived Entra access token under a matching federation credential. |
| Managed identity | Entra identity whose credential lifecycle is handled by Azure. System-assigned ties to resource lifetime; user-assigned is independently managed. |
| ARM and Azure RBAC | Management-plane authorization to create/read/update/delete resources as scoped. Storage data roles are separate. |
| Key Vault | Protect secrets when a legacy or other supported client requires them. Secret read permissions and network access are individually scoped. |
| Workspace/account roles and job ACLs | Permit workspace use, cluster/job operations and appropriate administrative responsibilities. |
| Unity Catalog and storage credential | Account-level principals receive data privileges; job run-as identity invokes UC, which coordinates scoped storage access. |
| Access Connector MI and ADLS | Connector references an Azure managed identity; its storage RBAC/ACL authorization is separate from UC privilege checks. |

## 3. Four explicit identity flows

1. **Interactive engineer:** user signs in to Entra. Conditional Access/MFA evaluates applicable conditions. Provision account-level groups and assign workspace access; then use UC grants for objects. Workspace access is not permission to every table.
2. **Privileged administrator:** eligible human requests PIM activation at a defined Azure scope, completes policy, and receives time-bound role access to Azure resource operations. Databricks account and metastore roles are separate; PIM activation in Azure does not automatically make somebody a Databricks admin.
3. **Deployment pipeline:** GitHub/Azure DevOps presents its authorized workload federation assertion, Entra issues a token for the appropriate resource, and the pipeline exercises scoped management rights and separate state permissions. Databricks account/workspace deployment actions need the applicable provider identity and roles as well. OIDC federation is not identical to an Azure managed identity.
4. **Job runtime and storage:** workspace job run-as principal can use a catalog/schema/table only through granted privileges and bindings. UC storage credential references an Access Connector MI in the illustrated design. Its storage authorization must be scoped to the actual data. The runtime accesses ADLS over the chosen private network; no per-packet hop through the connector.

Legacy Spark OAuth uses an independent service principal and token acquisition; see [legacy classic](01-legacy-classic.md). UC may support alternative service principal credentials subject to workload/feature requirements; do not assume every UC workspace requires an Access Connector.

## 4. Environment and least-privilege example

| Role | DEV/QA | PROD | Explicitly avoid |
|---|---|---|---|
| Data engineer | Authorized job/compute and nonproduction UC access | Deployment visibility / approved operational access only if required | Direct PROD lake access or catalog SELECT by default |
| Release identity | Environment-scoped deploy and state access | Approved protected release with separate production identity | Unrestricted Owner, blanket lake data access |
| Production job run-as | Dedicated nonproduction principal for tests | Approved scoped UC privileges | Shared human credentials or unconstrained direct ADLS role |
| Platform admin | Eligible scope via PIM as needed | Just-in-time eligible role, logged and reviewed | Standing broad privileges; confusing ARM and UC administration |
| Data owner/steward | Grants and reviews within domain | Reviews required production entitlements and bindings | Direct-storage bypass of governed policy |

Azure management roles cannot by themselves authorize Entra-based blob read/write. A management role that can retrieve account keys may still indirectly expose data where Shared Key is allowed; separate permissions, avoid unnecessary key access and disable Shared Key where supported. For hierarchical namespace storage, applicable RBAC data authorization is evaluated before ACLs; an ACL is not a deny override of an existing RBAC grant. UC grants are an additional enforcement layer.

## 5. Implementation and validation

- Establish Entra groups, scoped Azure role assignments, CA and PIM approval/activation policy; provision identities to Databricks account and assign only required workspaces.
- Create separate deployment federation and backend state roles; configure production protected environment, exact issuer/subject/audience and provider-specific auth. See [deployment](06-deployment.md).
- For UC MI setup create Azure Databricks Access Connector; attach system- or user-assigned identity, assign storage data role at minimum approved scope, create UC credential and location. For legacy only, secure required secret using approved vault/scope and lifecycle policy.
- Test allowed and denied management actions, workspace access, table access, path access and underlying storage access as distinct principals. Test that the deployer cannot read production data and the runtime does not have ARM write rights. Log evidence without tokens or secret values.

## 6. Architecture review and design decision questions

The following are realistic illustrative design-review scenarios, not observed client deployments. Select or revise the reference decision against the actual requirements and capture the evidence before approval.

| Scenario and architectural decision | Options and trade-offs | Reference decision / selection criteria | Review evidence required |
|---|---|---|---|
| Offshore engineers need DEV/QA data access and production deployment visibility but may not read production data. Which roles should they receive? | Broad Contributor and data roles are convenient but enlarge exposure; separate Azure resource visibility, workspace permissions, UC privileges and time-bound privileged access enforce different boundaries. | Assign group-based least privilege independently by environment and plane. Grant PROD operational visibility only as required; no standing production data rights or keys. | Role/privilege matrix, direct storage denial, UC denied SELECT, allowed deployment visibility and access-review records. |
| CI/CD currently uses a stored SPN secret. Should it keep the secret, use federation, or run under a managed identity? | Secret-based SPN works with compatible systems but requires secure rotation; workload identity federation avoids stored secret with precise trust; managed identity fits eligible Azure-hosted runners and service integrations. | Prefer supported federation for external CI and MI for suitable Azure-hosted runtime. Use approved vaulted secrets only for compatibility exceptions; separate deployer, backend and runtime privileges. | Federation issuer/subject/audience, protected environment, token audience/provider compatibility and scoped access tests. |
| Unity Catalog requires access to an ADLS container. Should permissions be assigned to users, an Access Connector MI or an SPN credential? | Direct user storage roles may bypass UC; managed identity reduces secret lifecycle and supports the reference model; SPN credential may fit supported exceptions but introduces credential lifecycle. | Use UC-governed access with an appropriately scoped Access Connector MI in the reference. Consider UAMI reuse or separate identities based on scope/lifecycle; avoid broad data roles. | Credential/connector identity mapping, Azure role and ACL scope, UC grants, permitted read and unauthorized direct-storage denial. |
| Platform engineers occasionally need subscription-level administration. Should they receive standing or time-bound privileges? | Standing roles simplify operations but increase compromise risk; PIM activation reduces persistent privileges but needs operational and emergency approval procedures. | Use eligible scoped roles with monitored activation, approval/MFA as applicable, and tested emergency access. Keep UC/metastore admin privileges separate. | Eligible role inventory, activation conditions, emergency access test and audited privilege grant/removal. |
| A legacy workload still requires a source or storage secret. Where should the secret and its access be managed? | Key Vault or approved secret manager provides controlled access and rotation; embedded notebook/CI credentials create avoidable exposure; identity-based integration may remove the secret dependency. | Use a supported secret reference with access limited to the workload and a rotation plan. Replace secrets with identity-based authentication when the source and runtime support it. | Secret ownership/access and rotation record, application compatibility, successful credential rotation and no plaintext exposure. |

Record the chosen option, its rationale, consequences, open risks and validation owner using the [architecture decision record template](../docs/architecture-standards.md#architecture-decision-record-template). All decisions above remain proposed until reviewed against the target environment.

See [identity implementation notes](../docs/03-identity.md).

## Official references

- [Workload identity federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation)
- [Azure RBAC](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview)
- [PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure)
- [ADLS authorization model](https://learn.microsoft.com/en-us/azure/storage/blobs/data-lake-storage-access-control-model)
- [UC Azure external locations and Access Connector](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/external-locations)
