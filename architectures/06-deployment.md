# 06 · Infrastructure delivery — Terraform, workload federation and controlled releases

![06 · Infrastructure delivery — Terraform, workload federation and controlled releases](../diagrams/06-deployment.png)

[Vector SVG](../diagrams/06-deployment.svg) · [Editable Draw.io](../diagrams/06-deployment.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Infrastructure code should be reviewed, reproducible and isolated by environment. The diagram distinguishes the Git/CI system, the Entra identity boundary and the Azure resource/state boundary. Static PR validation has no Azure deployment credentials. An approved deployment job uses a federated identity rather than a long-lived client secret. This repository contains examples, not a deployed or production-ready landing zone.

## 2. Read the diagram

| Component | Role |
|---|---|
| Git repository | Version-controlled infrastructure modules, diagrams and documentation. No secrets, state files, plan outputs or live resource identifiers. |
| Validation workflow | Formatting, backend-free initialization, provider schema validation and documentation/diagram structure checks. |
| Deployment pipeline | Separate approved delivery workflow; protection and approvals are required before release. The diagram represents the desired pattern, not a claim of a running release pipeline. |
| Federated app/SP | Entra app with external issuer/subject/audience trust. The CI token is exchanged for an Azure resource access token. |
| Approval and RBAC | Protected pipeline release plus scoped Azure/Databricks authorizations. Human PIM and workload federation are different mechanisms. |
| Remote state / state RG | Azure Storage backend with isolated state keys, locking, private access and scoped state-data permissions. |
| Network module | Required spoke, subnet delegation, NSG, UDR and peering dependencies. The shared hub is a prerequisite. |
| Workspace module | Classic workspace with VNet injection/SCC as configured; front-end/back-end access needs complete design review. |
| Storage module | ADLS plus supported endpoint/DNS configuration; storage containers and additional protections may require separate provisioning. |
| Access Connector / runtime MI | Storage credential identity distinct from the infrastructure deployment principal; data role on the target storage scope. |

## 3. Actual repository implementation scope

| Example root | What it illustrates | Prerequisites / gaps |
|---|---|---|
| [Minimal root](../terraform/main.tf) | Basic VNet and delegated-subnet exercise | Independent state; do not apply it alongside overlapping resources. |
| [Classic](../terraform/examples/classic/main.tf) | Workload RG, spoke, peering, delegated subnet pair, NSGs/UDRs, workspace, ADLS and selected PEs, optional connector | Existing hub/firewall, complete egress and hybrid design, central DNS integration, browser authentication/back-end Private Link and additional baseline controls as needed. |
| [UC](../terraform/examples/uc/main.tf) | UC storage credential and external location using managed identity | Metastore, account/workspace auth, connector, authorized Azure storage role and actual path. |
| [Serverless](../terraform/examples/serverless/main.tf) | Account-level NCC, workspace binding and private endpoint rules | Eligible region/plan, resources, account admin permissions and resource owner approval. |

These are separate roots, not four steps to apply blindly. The provisioning diagram's modules are logical responsibility groups, not a literal one-to-one list of Terraform folder modules. Use [Terraform implementation guide](../terraform/README.md) for exact example assumptions. Provider schema validation and integration testing remain unverified unless evidenced in [validation status](../docs/validation.md).

## 4. Pipeline stages and state

1. Submit a pull request with plan intent, module changes and security impact. Run format, init with backend disabled, validate and local documentation checks; never expose deployment credentials to untrusted PRs.
2. Bootstrap dedicated state infrastructure in an explicitly approved workflow. Protect state as sensitive; use Entra-based data access, scoped container permissions, blob lease locking, versioning/soft delete as appropriate, and private runner reachability. Split state by environment/lifecycle (hub, workspace network, governance) and don't place remote state in Git.
3. Configure federation with exact trusted repository/environment subject, issuer and audience. Restrict production to protected environment with reviewers. Grant only necessary ARM scopes and separate backend blob data role; account/workspace-level Databricks APIs require their own authorization.
4. In a separately approved lab, acquire provider/backend credentials, initialize real backend, produce plan and verify dependencies, resource replacement, endpoint/DNS/security changes, cost and state lock. A review of the plan is not approval to apply automatically.
5. Upon explicit change approval, authorized operators can run a controlled deployment using reviewed artifact/commit. Validate resulting resources, DNS, routing, identity and authorized/denied access. Do not perform deployment from this portfolio.
6. Keep rollback and drift-detection procedure. Some infrastructure changes are destructive or irreversible; assess restoration rather than promising Terraform rollback by reverting a commit.

## 5. Local validation commands

Run from repository root in a trusted environment with required tooling and provider package access. These commands do not require an Azure deployment login and do not apply resources:

```bash
terraform fmt -check -recursive terraform
terraform -chdir=terraform/examples/classic init -backend=false
terraform -chdir=terraform/examples/classic validate
terraform -chdir=terraform/examples/uc init -backend=false
terraform -chdir=terraform/examples/uc validate
terraform -chdir=terraform/examples/serverless init -backend=false
terraform -chdir=terraform/examples/serverless validate
python scripts/validate_repo.py
```

Confirm compatible provider versions and retain reviewed lock files in the production process. Backend access can need a private endpoint and private runner. Never commit state, subscription-specific variables or raw auth output.

## 6. Acceptance and interview explanation

Show a passing credential-free PR validation, exact protected identity trust, denied cross-environment deployment, scoped backend access with locking, reviewed plan, and separately approved integration test. No live apply is performed here. 

Interview: "I use Terraform with independently scoped state and identities. Pull requests validate without credentials; an approved release uses workload federation and least-privilege resource roles. The runtime Access Connector is distinct from the deployer. I gate apply on an inspected plan and prove both allow and deny outcomes after deployment."

## Official references

- [Microsoft Terraform and GitHub OIDC sample](https://learn.microsoft.com/en-us/samples/azure-samples/github-terraform-oidc-ci-cd/github-terraform-oidc-ci-cd/)
- [Entra workload federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation)
- [AzureRM Terraform backend](https://developer.hashicorp.com/terraform/language/backend/azurerm)
- [AzureRM workspace resource](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/databricks_workspace)
- [Databricks provider](https://registry.terraform.io/providers/databricks/databricks/latest/docs)
