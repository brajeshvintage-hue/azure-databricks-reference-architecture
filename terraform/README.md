# 06 · Terraform, remote state and CI

For the V3 diagram walkthrough and release design, see the [infrastructure delivery architecture chapter](../architectures/06-deployment.md).

Three separate roots demonstrate dependencies without pretending to deploy an enterprise landing zone end-to-end.

| Root | Purpose | Prerequisites |
|---|---|---|
| [classic](examples/classic/main.tf) | Workload RG, spoke, peering, delegated subnets, NSGs, route tables, workspace with SCC, ADLS, UI/DFS/Blob PEs, optional Access Connector | Existing hub, firewall, outbound dependencies and optional gateway transit in same subscription, address plan, private DNS strategy |
| [uc](examples/uc/main.tf) | Managed-identity UC storage credential and external location | Metastore, workspace access, existing connector with appropriate storage RBAC, existing path |
| [serverless](examples/serverless/main.tf) | Account-level NCC, workspace binding and DFS/Blob private endpoint rules | Supported region/account, existing workspace and storage, approval workflow |

The classic example uses Azure-managed DNS for its spoke; enterprise DNS/resolver and regional shared DNS zones must be integrated separately. Do not create duplicate zones in a central DNS design. UI/API endpoint is illustrated, but browser-authentication PE, backend Private Link, hub firewall rules, ExpressRoute gateway, explicit NAT alternative, storage containers, Key Vault, policy, diagnostics and production permissions are separate reviewed modules/steps. Public workspace/storage access is disabled in this reference: provision shared browser authentication and private runner/client reachability before expecting interactive login or data-plane operations. Do not enable public access to bypass a failed validation. Terraform state and Azure resource provider operations may need network access.

## Workspace-managed resources versus enterprise resources

The workspace resource may provision its own managed resource group, workspace storage, supporting identity and automatic Unity Catalog workspace catalog connector. See [04B1](../architectures/04b1-workspace-resources.md). The optional explicitly provisioned connector in the classic example is for the independent enterprise storage authorization path; it is not intended to replace the default workspace connector. Verify identities, scopes and credential associations before reuse. Do not declare/import built-in managed resources as independent resources or recreate their storage containers/event infrastructure. This documentation update does not change provider constraints or Terraform configuration.

## Remote state

Bootstrap a dedicated Azure Storage state account/container outside these roots; use Entra-based backend authentication, private reachability from trusted runners, encryption, versioning/soft delete, least-privilege state role and separate key per environment/component. Blob lease supports locking. No state values, secrets, plans or resolved variable files should enter Git. Copy [backend config template](backend.hcl.example) locally, fill placeholders securely. For local static checks:

```bash
terraform fmt -check -recursive terraform
terraform -chdir=terraform/examples/classic init -backend=false
terraform -chdir=terraform/examples/classic validate
# Repeat init -backend=false and validate for uc and serverless.
```

No cloud login or apply is needed for these checks. For a separately approved lab deployment, initialize using the appropriate backend config, review a plan under a dedicated identity, and obtain approval before any changes. No plan/apply is performed by this repository.

## Federated CI identity

1. Microsoft Entra ID → App registrations (or supported user-assigned MI federation) → Federated credentials. Add GitHub workload federation for exact repository/environment subject, issuer and audience; restrict production to protected environments.
2. Assign minimum ARM scope rights, separate narrowly scoped Storage Blob Data Contributor for the state container, and separate Databricks account/workspace roles for UC/NCC changes. Role assignment management needs additional reviewed privileges; avoid blanket Owner.
3. GitHub Actions deploy workflow, if separately authored and approved, uses `permissions: id-token: write` and `contents: read`; set `ARM_USE_OIDC=true`, ARM_CLIENT_ID, ARM_TENANT_ID and ARM_SUBSCRIPTION_ID using protected variables (not secrets in source). Confirm Databricks provider OIDC/Entra auth supported for the selected account/workspace context; use appropriate Databricks identity and trust. Authentication for backend, Azure provider and Databricks provider must be validated separately.
4. Keep pull-request CI credential-free: format, initialize without backend, validate and check docs. Do not run untrusted PR code with deployment credentials. Use approval, signed/reviewed changes, drift monitoring and plan review for production.

## Validation and limitations

Examples are conceptual Terraform roots, not an end-to-end tested deployment. Provider versions are bounded by major version; create and review lock files in a trusted environment and pin exact tested versions/hashes before production. Confirm AzureRM rules/delegation, workspace input compatibility, egress dependencies, DNS, and Databricks API support. SPN-based UC storage credentials are documented in the UC chapter but intentionally not coded with client secrets. For account-level NCC endpoint creation, storage owner must approve connections separately. Check [validation status](../docs/validation.md).

## Official references

- [AzureRM Databricks workspace](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/databricks_workspace)
- [Databricks storage credential provider](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/storage_credential)
- [Databricks NCC](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/mws_network_connectivity_config) · [binding](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/mws_ncc_binding) · [endpoint rule](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/mws_ncc_private_endpoint_rule)
- [Microsoft GitHub Terraform OIDC CI/CD sample](https://learn.microsoft.com/en-us/samples/azure-samples/github-terraform-oidc-ci-cd/github-terraform-oidc-ci-cd/)
- [Entra workload identity federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation)

The original [minimal VNet and delegated-subnets root](main.tf) remains available as a first-step exercise. It is independent from the three examples, uses separate state, and should not be applied alongside them to the same resources. [AzureRM backend guidance](https://developer.hashicorp.com/terraform/language/backend/azurerm).
