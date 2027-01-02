# Lab 6 — Classic compute policies and serverless administration

**Track:** Databricks platform administration | **Hands-on:** existing Azure hybrid-capable DEV workspace (classic policy) and existing AWS serverless-only DEV workspace (serverless exercises) | **Estimated time:** 2–3 hours active study plus asynchronous billing evidence. **Execution scope:** existing non-production workspaces only; no new infrastructure without separate authorization.

[Platform implementation roadmap](enterprise-platform-implementation-walkthrough.md#lab-6--classic-compute-policies-and-serverless-usage) · [Lab 5A — Unity Catalog RBAC](databricks-unity-catalog-rbac-lab.md) · [Client connectivity — Lab 6A](databricks-client-connectivity-runbook.md)

**Status (2027-01-01):** Azure classic policy configuration and non-admin UI enforcement PASS; cluster runtime, library installation, and final termination verification PENDING (Azure vCPU quota warning). Classic ACL and job exercises remain deferred; AWS serverless procedures prepared, live execution and acceptance checks pending. Lab 5A concepts were reviewed; its remaining live authorization evidence is not a prerequisite for policy design. Run any data-access tests only after the relevant grants have been verified.


## 0. Study first — compute administration concepts and policy reference

**Learning goals:** distinguish compute types, understand classic access modes, identify policy components and exact attribute paths, select a rule type, and explain which controls are available for serverless. Study this section before opening the policy editor; the hands-on steps and observed evidence remain in sections 2–9. These descriptions are a conceptual reference, not new changes to a workspace.

### 0.1 Compute types and components

| Resource | Where it runs / who manages capacity | Components and administration | Good fit |
|---|---|---|---|
| Classic all-purpose | Azure customer subscription / VNet when injected, or corresponding customer-cloud environment; Databricks orchestrates | Driver, workers, DBR, access mode, VM types, scaling, idle termination, classic policy and ACL | Interactive custom workloads |
| Classic jobs compute | Customer-cloud classic plane | New job cluster or shared job cluster within a job, policy, task dependencies, run-as, timeout and retries | Scheduled workloads with classic dependencies |
| Instance pool | Customer-cloud classic plane | Warm instances for driver/workers, min idle, max capacity, idle termination; pool ACL | Reduce startup latency if justified |
| Serverless notebooks / jobs / pipelines | Databricks-managed compute plane | Managed runtime and scaling, supported environment/dependencies, usage policy, workload permission, run-as, UC and supported network controls | Supported notebooks, ETL and pipelines without VM administration |
| SQL warehouse | Serverless warehouse in managed plane; Pro / Classic in classic plane | Warehouse type, size, cluster scaling, auto-stop, ACL, tags | SQL, BI, dashboards |
| Model serving | Managed serving surface | Endpoint, served entities, workload sizing/configuration, endpoint ACL, gateway limits and billing | Inference; design only in this lab |

Driver coordinates Spark; worker nodes execute distributed tasks. DBR defines the classic Spark/runtime distribution. Standard and Dedicated are **access modes**, not separate compute products or policy families. Standard supports isolated multi-user execution with individual UC permissions; Dedicated assigns compute to a user or supported group and can support specialized workloads. Auto chooses an appropriate mode based on the configuration. Restrict legacy modes for enterprise use; check supported functionality and runtime. A single-node cluster has no separate workers.

### 0.2 Classic policy anatomy — understand what you are configuring

| Component | Meaning | Example / exact field |
|---|---|---|
| Policy name and description | Identify the policy and owner/purpose | Name: `lab-finance-dev-standard`; description |
| Family | Optional inherited template; inspect effective settings | Personal Compute, Shared Compute, Power User Compute, Job Compute; Custom without inherited family |
| Definition | JSON map of attribute paths to restrictions | `spark_version` → fixed approved LTS |
| Attribute name | Exact case-sensitive Clusters API path or virtual attribute | `autoscale.max_workers` |
| Attribute value type | Data type of value, independent from rule type | Integer for workers, string for runtime, boolean for single node |
| Rule type | How the attribute is constrained | `fixed`, `range`, etc. (below) |
| Value / range / list / pattern | Actual permitted configuration | 1–2 workers |
| Resource count | Policy-level limit per user, not worker count | `max_clusters_per_user` |
| Libraries | Policy-managed compute-scoped packages, separate resource field | `libraries[].pypi.package` |
| Tags | Billing classification, not permissions | `custom_tags.cost_center` |
| Permissions | Who may select or administer the policy; not definition JSON | CAN USE, appropriate admin/owner |
| Compliance | Whether existing compute meets current rules | Review all-purpose/jobs compliance before controlled enforcement |

Policy families and rule types are different concepts. The policy editor's readable selector label is not necessarily the JSON path. Use the exact mapping in section 3 and inspect the generated definition. A custom classic policy is workspace-scoped; a serverless usage policy is a different account-level object.

### 0.3 Rule types — seven choices

| UI rule / JSON type | Meaning | Required rule fields / example |
|---|---|---|
| Fixed / `fixed` | Admin selects one value; user cannot change it | `value`: 15 for auto-termination; optional `hidden` |
| Forbidden / `forbidden` | Optional attribute cannot be set | No value required; prohibit unapproved pool use |
| Allowlist / `allowlist` | Only enumerated values permitted | `values`: approved node types |
| Blocklist / `blocklist` | Specific exact values excluded; others not necessarily safe | `values`: disallowed runtime IDs |
| Regex / `regex` | String must match pattern | `pattern`: anchored naming rule |
| Range / `range` | Numeric bounds, one or both permitted where supported | `minValue`: 1, `maxValue`: 2 |
| Unlimited / `unlimited` | Does not constrain value | Optional default only; not a guardrail |

For limiting rule types, supported `defaultValue` and `isOptional` specify a suggested initial value and optionality; default does not lock a value. Fixed rules can hide settings; hiding is not an independent security measure. Some paths support only a subset of rule types; `dbus_per_hour` uses a range with only a maximum. Only one rule per attribute. Unspecified attributes remain ungoverned; family defaults may still apply. For API cluster creation, explicitly supply required values or use supported policy-default application; do not assume all UI defaults are applied automatically.

Example: `{"autoscale.max_workers":{"type":"range","minValue":1,"maxValue":2,"defaultValue":2}}`. The property is max workers; its value type is number; its rule type is range; its bound is 2. It does not prevent choosing a higher fixed count through `num_workers` unless you regulate that path too.

### 0.4 Classic attribute categories — know what each controls

This is a curated administrator reference for all categories used in the lab and common hardening decisions, not an exhaustive Clusters API listing. See section 3 for the actual lab values, exact field mapping and finance designs. Labels describe the configuration/search terms, not guaranteed verbatim policy picker strings.

| Category / setting | Exact policy attribute path | Value type | What it governs |
|---|---|---|---|
| Workload / cluster type | `cluster_type` | string (virtual) | `all-purpose`, `job`, `dlt` |
| Workload clients | `workload_type.clients.notebooks`, `workload_type.clients.jobs` | boolean | Permitted notebook/job use; configure both per UI requirements |
| Runtime | `spark_version` | string | Approved classic runtime; dynamic aliases or pinned ID |
| ML runtime | `use_ml_runtime` | boolean | ML selection where simple form supports it |
| Photon | `runtime_engine` | string | PHOTON / STANDARD |
| Access mode | `data_security_mode` | string | Standard, Dedicated, Auto; supported API values |
| Dedicated assignment | `single_user_name` | string | Approved principal or supported group; combine with access mode |
| Worker VM type | `node_type_id` | string | Worker infrastructure size |
| Driver VM type | `driver_node_type_id` | string | Driver infrastructure size |
| Autoscale min/max | `autoscale.min_workers`, `autoscale.max_workers` | number | Lower/upper worker count |
| Fixed workers | `num_workers` | number | Alternative to autoscaling |
| Single node | `is_single_node` | boolean | Single-node setting in simple form |
| Pools | `instance_pool_id`, `driver_instance_pool_id` | string | Approved pool IDs; forbid if not used |
| Alternate nodes | `worker_node_type_flexibility.alternate_node_type_ids`, `driver_node_type_flexibility.alternate_node_type_ids` | string | Fixed comma-separated allowed alternates or empty string; if supported |
| Idle termination | `autotermination_minutes` | number | Minutes of inactivity; zero disables automatic termination |
| Hourly usage | `dbus_per_hour` | number (virtual) | Maximum hourly DBUs incl. driver; not total cost |
| Azure availability | `azure_attributes.availability` | string | On-demand or spot/fallback |
| Azure on-demand count | `azure_attributes.first_on_demand` | number | Initial on-demand nodes, beginning with driver |
| Azure spot price | `azure_attributes.spot_bid_max_price` | number | Spot VM bid configuration |
| Local disk encryption | `enable_local_disk_encryption` | boolean | Encryption of locally attached disks |
| Log delivery | `cluster_log_conf.type`, `cluster_log_conf.path` | string | Approved compute-log destination |
| Spark config | `spark_conf.<configuration-key>` | string | Specific Spark configuration, not arbitrary secret values |
| Environment variable | `spark_env_vars.<name>` | string | Approved non-secret variables |
| Initialization | `init_scripts.*.volumes.destination` (and other supported destination paths) | string | Restrict approved initialization sources; indexed vs wildcard rules differ |
| Custom tags | `custom_tags.<tag-key>` | string | Cost attribution |
| Name | `cluster_name` | string | Optional naming convention |

Use the [official policy reference](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition) to verify types, path support and compatible rules, particularly cloud-specific and array attributes. A production policy should be based on approved workload requirements rather than copying every restriction from a tutorial.

### 0.5 Serverless policies and controls — not classic policy attributes

Serverless does not expose a classic VM/DBR/pool configuration. The **serverless usage policy** is an attribution object, not a classic policy definition. It does not take a fixed/forbidden/range JSON cluster-rule map. Current feature availability and UI may differ by workspace/cloud.

| Component / setting | Surface | Meaning / example |
|---|---|---|
| Policy name | Workspace Settings > Compute > Serverless usage policies > Manage | `lab-finance-dev-serverless` |
| Workspaces | Usage policy creation/edit | Explicitly scope to lab workspace; blank may mean account-wide |
| Custom tags | Usage policy creation/edit | `team=finance-engineering`, `cost_center=FIN-DEV`; appear on supported new usage |
| User permission | Usage policy Permissions | Select policy for supported workload |
| Manager permission | Usage policy Permissions | Use and administer policy and grants |
| Environment version/base environment and dependencies | Notebook Environment / job task configuration | Supported client Python/package environment, not a classic DBR or VM pin |
| Run as | Job details | Execution identity; separate from trigger identity |
| Performance optimized | Job details where available | Standard vs optimized execution, compare actual DBUs and duration |
| Timeout, retries, max concurrent runs | Job/task configuration | Operational guardrails, not usage-policy attributes |
| Data access | Catalog Explorer / UC SQL | USE CATALOG, USE SCHEMA, SELECT and other scoped privileges |
| Network reachability | Account console NCC (Azure) / supported private connectivity | Private path from managed compute plane to destinations |
| Serverless network policy | Account security | Restrict supported outbound traffic; separate from cost tags and ingress |
| Budget | Account Usage > Budgets | Spend scope, tags, USD thresholds and recipients; general alerts not a hard stop |
| SQL warehouse | SQL Warehouses | Type, size, min/max clusters, auto-stop, ACL, tags configured separately |

**Example:** Finance uses its own serverless usage policy with FIN-DEV tags and an analyst group, a job runs as an approved principal, UC grants permit only authorized finance objects, and a budget alerts FinOps. A usage-policy grant does not grant data access, guarantee serverless entitlement, or limit runtime/DBUs. AWS usage policies are currently documented as preview; verify eligibility and permission requirements. SQL warehouse tagging is handled separately. Serverless compute limitations include classical policy definitions, pools and cluster-scoped init scripts/libraries; choose supported environment dependencies instead.

References: [AWS serverless usage policies](https://docs.databricks.com/aws/en/admin/usage/budget-policies), [Azure serverless limitations](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/limitations), [serverless environments](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/dependencies), [SQL warehouses](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create), [budgets](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/budgets).

### 0.6 Study checkpoint — select the right control

| Request | Correct control | Practical exercise |
|---|---|---|
| Enforce two workers and approved LTS | Classic policy attributes; also forbid fixed-worker bypass | 6.A, section 3 |
| Isolate users on shared classic compute | Standard mode + appropriate ACL + UC | 6.B, section 4 (deferred) |
| Restrict production job editing and execution identity | Job ACL and Run as | 6.C, section 5 (deferred) / 6.D, section 6 |
| Tag serverless spending to finance | Usage policy workspace scope, tags and User grant | 6.D, section 6 |
| Permit analyst SQL but not payroll | Warehouse CAN USE + appropriate UC grants; verify denial | 6.E, section 7 |
| Alert on $100 spend | Account budget, not a usage-policy limit | 6.F, section 8 |
| Block unapproved egress from managed compute | Applicable serverless network policy; NCC provides Azure connectivity, not a blanket firewall | 6.F, section 8 (design only) |

Before the lab, explain each control's scope, admin owner, affected identity, UI location, exact key if applicable, expected denial, cost impact and rollback. Keep live execution and evidence status separate from conceptual knowledge.


## 1. Enterprise support request

Finance development engineers need interactive Spark compute; finance analysts need SQL; a finance processing job needs a stable non-human execution identity. As platform administrator, design a controlled compute service with an approved runtime, bounded capacity, individual data authorization, cost attribution and an operational support model.

Do not create cloud accounts, workspaces, VPCs/VNets, pools, endpoints, warehouses, storage or external locations for this exercise. The existing Azure DEV workspace is used for policy metadata and UI validation; launch a lab cluster only with explicit cost and quota approval. No further provisioning was authorized by this documentation update. Reuse the existing serverless warehouse and notebook compute; policy, unscheduled job, and alert/budget configuration are optional lab-only metadata changes, subject to cost and access approval. No automatic schedules by default. Use the existing non-production lab workspaces only. The `lab_finance_dev` catalog is synthetic; `lab_finance_prod` and the older `lab_finance_prd` are simulated production catalogs, not actual production workspaces. Do not change either production catalog. Names below are lab placeholders. Creating policies does not require starting a cluster, but cluster, warehouse and serverless execution may incur charges. Review estimated cost and stop resources when finished.

### Architecture and responsibility

```mermaid
flowchart LR
    E["Entra ID / account identities"] --> W["Workspace assignment and entitlements"]
    W --> P["Classic policy CAN USE"]
    P --> C["Standard development compute"]
    W --> J["Job ACL + run-as service principal"]
    J --> JC["Classic jobs compute or serverless"]
    W --> S["Serverless notebook / usage policy"]
    W --> Q["SQL warehouse CAN USE"]
    C --> U["Unity Catalog grants and policies"]
    JC --> U
    S --> U
    Q --> U
    C --> B["Billing / monitoring"]
    JC --> B
    S --> B
    Q --> B
```

| Role | Responsibility | Compute permission |
|---|---|---|
| Platform admin | Own policy definitions, warehouse configuration and incident response | Manage relevant resources and ACLs |
| `grp-development-engineers` | Develop and test approved workloads | CAN USE approved classic policy; attach only to approved shared compute |
| `grp-finance-analysts` | Query authorized finance gold data | CAN USE approved SQL warehouse |
| Lab runtime service principal (create/reuse an isolated DEV identity) | Scheduled workload execution | Appropriate workspace, job policy/compute, and narrow UC privileges |
| FinOps/support | Review attributable spend and approved operational metadata | Scoped reporting or monitoring rights; no blanket data access |

**Remember:** policy permission controls creation, compute ACL controls use/management, and Unity Catalog controls data access. Job permissions and the identity running the job are separate again. Removing a cluster creation entitlement alone does not disable serverless or existing compute access.

## 2. Preflight — inspect before changing

1. As workspace admin, open Compute and inspect the available compute, Policies, SQL Warehouses and, if present, Pools screens.
2. In Settings > Identity and access, verify that the lab engineer and analyst groups are workspace members; confirm the ordinary test user is not an admin. Review effective entitlements including inherited members and groups.
3. Inspect any existing policies, especially Personal Compute and Unrestricted; record their grants. Do not modify a global default, broad users group or shared resource without isolating the effect.
4. For AWS serverless-only, do not attempt classic compute there; use sections 6–8. For Azure classic, use the existing Azure DEV workspace and sections 2A and 3; sections 4–5 remain design-only. Do not provision a new workspace or increase quota without separate approval.
5. Confirm a serverless notebook and SQL warehouse are available before using them. Check current feature/region eligibility and pricing. Never assume that Azure VM SKUs are valid AWS instance types.

### 2A. Azure account-admin baseline — complete before granting compute access

**Scope:** Account Console > Settings, then workspace Settings. These controls were reviewed in the existing Azure DEV lab on 2027-01-01. They may affect every workspace in the tenant. In a shared account, assess dependencies, record previous values, obtain change approval, test with a non-admin identity, and roll back if necessary. Do not copy account identifiers, user names, screenshots containing IDs, or IPs into Git.

#### Identity and initial account access

- Azure subscription Owner is not automatically Databricks account admin. The initial account admin bootstrap uses a Microsoft Entra Global Administrator at the [Azure Databricks account console](https://accounts.azuredatabricks.net). Delegate Databricks account administration to a tightly controlled platform-admin group/principal afterward; do not routinely use the Entra Global Administrator.
- Entra-backed SSO authenticates human users. Automatic Identity Management (AIM) syncs Entra identities on demand, is enabled by default for new accounts created after August 1, 2025, and does not require a separate customer-configured SCIM connector. Seeing only provisioned users is expected; search for an existing Entra user/group when adding a workspace principal. Workspace identity federation and account identity provisioning are distinct.
- Azure managed identity is a separate workload-authentication concept. A UC storage credential can reference an Azure Databricks access connector whose managed identity has scoped ADLS access; this is not required for SSO. Do not provision one for this identity exercise.
- Account Console > User management: review account admins and groups; use Entra security groups for engineering, analytics and platform admins, assign groups to the intended workspaces, and grant only necessary workspace entitlements. Review effective inherited entitlements, especially unrestricted cluster and pool creation. Do not grant account admin or workspace admin to ordinary engineers.

#### Account Console > Settings > Feature enablement

| Setting | Lab / recommended enterprise baseline | Purpose, impact and validation |
|---|---|---|
| Personal Compute | Delegate (observed); workspace permissions control access | Default access otherwise gives users an alternate compute policy. Workspace Compute > Policies > Personal Compute > Permissions: review and remove unnecessary CAN USE grants, including inherited grants, only within approved scope. Refresh non-admin session; Personal Compute disappeared in this lab. Do not delete built-in policy. |
| Web Terminal | Default to Off (observed); enforce Off if required and available | Interactive shell access to classic compute. Default Off permits workspace exceptions; do not confuse it with enforcement. Review workspace Settings > Compute > Web terminal; approved troubleshooting only. Cluster-level DISABLE_WEB_TERMINAL=true is an additional option. |
| Port forwarding to serverless compute | Disabled (observed) | Blocks new forwarded-port/SSH tunnel connections to serverless compute account-wide; existing sessions may remain open. Does not affect classic compute and is not a network security boundary. Notebook/serverless job usage does not ordinarily require it. |
| Enable Admin Protection for No Isolation Shared Clusters | Enabled (observed) | Prevents automatic provisioning of privileged admin internal credentials on insecure legacy shared clusters; may affect legacy admin workloads. Also enforce user isolation at workspace level where available; new workspaces do not support No Isolation Shared. |
| Partner-powered AI features | Enforce On (observed lab setting; synthetic data only); enterprise approval required | Enables partner-backed AI capabilities such as Genie Code/Agents. Review model provider terms, data residency, privacy and approved workspaces; enforce Off when prohibited. Some AI features become unavailable. Do not assume all AI is disabled when setting is Off. |
| Predictive Optimization | Enabled (observed) | Automatically maintains supported UC managed tables using OPTIMIZE, VACUUM and ANALYZE; serverless compute is billable. Review Delta deleted-file retention (default 7 days), recovery, legal hold and chargeback before production adoption. Not an external-table maintenance or security control. |
| Download files from Unity Catalog Volumes using the UI | Off recommended and discussed; confirm saved state | Reduces direct UI downloads only, not API/SDK/CLI access. Enforce least-privilege READ VOLUME, network/export controls and audit monitoring. |
| Genie One | Enabled on screen; review account-level need independently of workspace AI | Account-level Genie One enables account-wide discovery/access to eligible shared assets; retain only for approved consumers. Turning it off does not necessarily disable workspace Genie One. |

#### Account Console > Settings > Account settings

| Setting | Lab / recommended baseline | Reason and validation |
|---|---|---|
| Account URL | Off observed; optional | Custom account URL is a prerequisite for account-only Genie One access; not itself an authentication boundary. |
| Account-only users in Genie One | Off observed | Require workspace assignment in this lab. If enabled, AIM/SCIM-provisioned account-only users can access limited Genie One capabilities; check all-account-users shares and UC permissions. |
| Account-scoped Discover | Off recommended; confirm saved value | Discover is limited to assets in the current workspace in new sessions. Not a replacement for workspace bindings, metadata discovery privileges (BROWSE), object ACLs or UC data privileges (SELECT). |
| System Tables data retention | 395 days observed/default | Supported tables have configurable 30–3,650 days; beyond 395 incurs DSU storage charges. Some tables have separate retention. Longer retention does not backfill history. Archive required audit evidence to approved durable storage separately; do not assume backup or statutory compliance. |
| Account name / managed metastore and subscription fields | Leave unchanged | Review ownership and regional requirements independently; no actual IDs in documentation. |
| Subscription & billing / App connections | Reviewed navigation only, no change | Inventory connected apps, consent, owners, cost allocation and billing access before approving changes; review unused integrations. |

#### Remaining enterprise preflight (not yet validated)

Account Security: review IP/ingress access controls, serverless network policy and compliance profile; never enable deny rules without a tested administrative recovery path. Usage: budgets, owners, thresholds, chargeback. Catalog: metastore/workspace assignments, catalog bindings and UC grants. Workspace Settings: compute settings, enforced isolation, tokens/OAuth, export permissions, audit, and restricted workspace-admin privileges. Record current/desired state, owner, change ticket, effect, rollback and proof. No unobserved settings are marked implemented.

Official references: [Account admin bootstrap](https://learn.microsoft.com/en-us/azure/databricks/admin/admin-concepts) · [Identity best practices](https://learn.microsoft.com/en-us/azure/databricks/administration-guide/users-groups/best-practices) · [Personal Compute](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/personal-compute) · [Web terminal](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/web-terminal) · [Serverless port forwarding](https://learn.microsoft.com/en-us/azure/databricks/admin/workspace-settings/port-forwarding-serverless) · [Admin protection](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/no-isolation-shared) · [Enforce isolation](https://learn.microsoft.com/en-us/azure/databricks/security/enforce-user-isolation) · [Partner-powered AI](https://learn.microsoft.com/en-us/azure/databricks/databricks-ai/partner-powered) · [Predictive optimization](https://learn.microsoft.com/en-us/azure/databricks/optimizations/predictive-optimization) · [Genie One](https://learn.microsoft.com/en-us/azure/databricks/genie-one/enable-genie-one) · [Account-only users](https://learn.microsoft.com/en-us/azure/databricks/genie-one/account-only-user-access) · [Discover](https://learn.microsoft.com/en-us/azure/databricks/discover/discover-page) · [System tables retention](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/).

### Select the right compute

| Workload | Preferred starting option | Admin checks |
|---|---|---|
| Interactive development | Serverless notebook if compatible; otherwise Standard all-purpose classic | Workload dependencies, network, ACLs, cost |
| Scheduled ETL | Serverless jobs where supported; otherwise classic jobs compute | Run-as, retry, timeout, isolation, runtime |
| BI and SQL | Serverless SQL warehouse where approved; Pro/Classic if required | Size, concurrency, auto-stop, CAN USE |
| ML, GPU or unsupported Standard APIs | Dedicated classic when justified and supported | Assigned principal, runtime, permitted accelerator, exception |
| Frequent classic jobs with strict startup SLA | Instance pool (warm VM nodes) if measured startup savings justify idle cloud costs | Minimum idle instances, maximum capacity, idle termination, pool ACLs, network and cloud VM costs |

**Instance pools (warm nodes):** Classic clusters can acquire pre-provisioned VMs from a pool and return them when released. Idle pool instances incur Azure VM or AWS EC2 infrastructure charges, but no Databricks DBUs; normal applicable cloud and DBU charges apply while attached to active compute. For example, a classic ETL job running every 15 minutes may benefit from warm nodes if provisioning delay threatens its startup SLA. Measure startup latency with and without a pool, compare idle infrastructure cost against the SLA benefit, and configure minimum idle instances, maximum capacity and idle instance auto-termination accordingly. A pool with zero minimum idle instances does not guarantee warm capacity. Pools are optional for classic compute, not a serverless configuration. For this cost-sensitive lab, do not provision a pool by default.

Official guidance: [Azure Databricks pools](https://learn.microsoft.com/en-us/azure/databricks/compute/pools) · [AWS Databricks pools](https://docs.databricks.com/aws/en/compute/pools).

Classic AWS compute runs in the customer AWS compute environment; Azure classic compute runs in the customer's Azure networking/subscription architecture as configured. Serverless runs in a Databricks-managed compute plane. Private network reachability and authentication must be validated independently in each case.

## 3. Exercise 6.A — build a DEV classic compute policy

> **Azure policy configuration / UI enforcement PASS (2027-01-01).** AWS classic remains unavailable. Runtime validation is pending; do not launch more compute until quota and cost are approved. Sections 4–5 are still design-only.

**Request:** allow development engineers to create one bounded interactive classic cluster each, without unrestricted cluster creation.

### Step 1 — policy design

| Control | Lab target | Reason |
|---|---|---|
| Workload type | All-purpose only | Dedicated policy for jobs later |
| Access mode | Standard | User-isolated shared execution with UC |
| Runtime | Azure lab: auto:latest-lts (resolved to 18 LTS); enterprise PROD: pinned tested LTS | Repeatable dependencies and support lifecycle |
| Driver and worker types | Azure lab: Standard_D4ds_v5 for both; AWS design: approved AWS node type only | Prevent expensive machine selection |
| Workers | Autoscale 1–2 | Bound lab capacity |
| Auto-termination | 15 minutes | Avoid idle charges |
| Resources per user | 1 (policy advanced setting) | Reduce concurrent cluster proliferation |
| Cost tags | `bu=finance`, `env=dev`, `application=compute-lab` | Cost ownership and allocation |
| DBU/hour limit | Optional after estimating selected configuration | Per-resource consumption guardrail, not an account spending cap |

Standard access mode is appropriate for supported collaborative Spark workloads. Dedicated access mode assigns compute to an approved user or group; group execution has different data-authorization semantics. Check the runtime-specific access-mode limitations before allowing ML, GPUs, R, RDDs or specialized APIs. Do not create legacy no-isolation shared compute.

### Step 2 — create and configure

#### Azure lab: exact UI configuration completed

Compute > Policies > Create policy; Name `lab-finance-dev-standard`; Family Custom. In General > Advanced options select All-purpose only (uncheck Jobs and Spark Declarative Pipelines), Max compute resources per user = 1, leave Max DBUs per hour Unlimited pending measured sizing.

**How to find a property:** in Definition > Add definition, look for the human-readable setting in the Name/attribute selector (not the rule type). The table below pairs the setting's documented compute-form terminology with its exact, case-sensitive JSON attribute path. The policy editor picker can use different wording from the compute creation form or between UI versions; these display names have not been re-verified against the live picker. If a field cannot be found, use Definition > Advanced options > Custom JSON or Edit definition as JSON, rather than choosing a similar-looking attribute. Use the JSON tab to confirm the saved key and rule. The UI, JSON and Terraform tabs are different representations of the policy.

| Setting name / UI search term | Exact property name (JSON) | Rule type | Value / bounds |
|---|---|---|---|
| Cluster type (General > Advanced options) | `cluster_type` | Fixed | `all-purpose` |
| Databricks Runtime / runtime version | `spark_version` | Fixed | `auto:latest-lts` (resolved to Databricks Runtime 18 LTS during lab; does not automatically upgrade running clusters) |
| Access mode | `data_security_mode` | Fixed | `DATA_SECURITY_MODE_STANDARD` |
| Worker type / worker node type | `node_type_id` | Fixed | `Standard_D4ds_v5` |
| Driver type / driver node type | `driver_node_type_id` | Fixed | `Standard_D4ds_v5` |
| Enable autoscaling — Min / minimum workers | `autoscale.min_workers` | Fixed | 1 |
| Enable autoscaling — Max / maximum workers | `autoscale.max_workers` | Range | min 1, max 2, default 2 |
| Workers / fixed number of workers | `num_workers` | Forbidden | Disallow fixed worker-count path |
| Automatic termination / inactivity (minutes) | `autotermination_minutes` | Fixed | 15 |
| Tags — key `bu` | `custom_tags.bu` | Fixed | `finance` |
| Tags — key `env` | `custom_tags.env` | Fixed | `dev` |
| Tags — key `application` | `custom_tags.application` | Fixed | `compute-lab` |
| Max compute resources per user (General > Advanced options) | `max_clusters_per_user` (policy resource field, not definition) | Numeric policy setting | 1 |
| Max DBUs per hour (General > Advanced options) | `dbus_per_hour` (virtual definition attribute) | Unlimited in lab; Range with only maxValue if imposing a ceiling | Not capped in lab |
| Libraries > Add library > PyPI > Package | `libraries[].pypi.package` (policy resource field, not definition) | Library entry | `Faker==40.76.0` |

For example, select the maximum workers attribute, then Range, then minimum 1, maximum 2 and default 2. Do not confuse the display name, the property path, its rule type and its value. See [compute form settings](https://learn.microsoft.com/en-us/azure/databricks/compute/configure), [policy UI and JSON editor](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies) and [supported policy paths](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition).

In Tags > Add tag, set the fixed key/value pairs above (canonical lab naming; verify exact casing/keys against exported live JSON). Additional user-supplied tags are permitted unless separately constrained. Tags classify spend, not authorization. Add library > PyPI > Package `Faker==40.76.0`, Index URL empty (default PyPI), then Add. This is a verified published example version requiring Python 3.10+; verify exact saved library version from policy export and runtime compatibility. Policy libraries install automatically on startup and prevent compute-scoped library changes; this is not a blanket restriction on notebook-scoped dependencies. In regulated environments use trusted package sources, vulnerability checks, pinned dependencies and approved artifacts.

The documented Azure policy definition to reproduce (export not captured byte-for-byte):

```json
{
  "cluster_type": {"type":"fixed","value":"all-purpose"},
  "spark_version": {"type":"fixed","value":"auto:latest-lts"},
  "data_security_mode": {"type":"fixed","value":"DATA_SECURITY_MODE_STANDARD"},
  "node_type_id": {"type":"fixed","value":"Standard_D4ds_v5"},
  "driver_node_type_id": {"type":"fixed","value":"Standard_D4ds_v5"},
  "autoscale.min_workers": {"type":"fixed","value":1},
  "autoscale.max_workers": {"type":"range","minValue":1,"maxValue":2,"defaultValue":2},
  "num_workers": {"type":"forbidden"},
  "autotermination_minutes": {"type":"fixed","value":15},
  "custom_tags.bu": {"type":"fixed","value":"finance"},
  "custom_tags.env": {"type":"fixed","value":"dev"},
  "custom_tags.application": {"type":"fixed","value":"compute-lab"}
}
```

Max resources per user and libraries are separate policy resource fields, not cluster definition JSON. Optional `dbus_per_hour` is a virtual range attribute with a maxValue: limits hourly DBUs including driver; not a currency or total budget cap and excludes Azure VM charges. The observed cluster form estimated 4–6 DBU/hour; recheck pricing and Photon before choosing a ceiling. Do not start compute solely to estimate cost. For production, restrict ungoverned attributes such as pools, flexible alternate node types, runtime engine, init scripts, Spark settings and environment variables based on approved workload needs.

#### Access mode reference (current API names and aliases)

| Value | Meaning |
|---|---|
| DATA_SECURITY_MODE_AUTO | Selects Standard by default; selects Dedicated for ML runtime, GPU, or runtime below 14.3. |
| DATA_SECURITY_MODE_STANDARD / USER_ISOLATION | Shared infrastructure with isolated execution and individual UC authorization; USER_ISOLATION is the older alias, not Hive-only. |
| DATA_SECURITY_MODE_DEDICATED / SINGLE_USER | Assigned to a user or supported group; specialized functions/ML/GPU where needed. Group assignment has group identity/authorization semantics; review separately. |
| LEGACY_PASSTHROUGH | Legacy shared credential passthrough; user Azure identity and storage permissions. |
| LEGACY_SINGLE_USER | Legacy single-user credential passthrough. |
| LEGACY_SINGLE_USER_STANDARD | Legacy mode without Unity Catalog or passthrough. |
| LEGACY_TABLE_ACL | Legacy table ACL governance, commonly associated with Hive metastore. |
| NONE | No isolation shared; insecure for multi-user enterprise environments. |

Use current explicit Standard or Dedicated in new policies. Legacy modes deprecated starting DBR 15.0; credential passthrough unsupported on DBR 20+. [Cluster API access modes](https://learn.microsoft.com/azure/databricks/dev-tools/api/latest/clusters) · [Compute configuration](https://learn.microsoft.com/en-us/azure/databricks/compute/configure) · [Policy definition](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition) · [Policy libraries and permissions](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies) · [Faker package](https://pypi.org/project/Faker/40.76.0/).

#### Policy-as-code promotion

Use Terraform tab to inspect/copy generated HCL, not as an apply operation. Save sanitized policy definition and Terraform configuration in Git; parameterize workspace provider, runtime, VM IDs, tags and target account group. Manage using workspace-scoped databricks_cluster_policy and databricks_permissions; grant CAN_USE to approved Entra groups. Import existing manually created policy into the target workspace's Terraform state before managing it; use separate states and identity authorization per environment. Run plan, review drift and approval, then deploy through CI/CD. Do not apply Terraform or commit IDs, credentials or state files during this lab. Terraform export and deployment were discussed, not executed.

#### Portable design reference (AWS or other workspace)

1. Compute > Policies > Create policy.
2. Name it `lab-finance-dev-standard`. Choose a custom definition (no family) for this exercise or deliberately review a chosen family's existing rules.
3. Under Advanced options, set the maximum resources per user to 1. Set the cluster type and optional DBU/h ceiling consistently with the JSON.
4. In Definitions, use Edit definition as JSON. Replace BOTH placeholder IDs with exact selectable IDs for a supported non-ML LTS runtime and an approved small node type in your cloud. Do not paste unresolved placeholders or guess instance availability.
5. Save the policy and review its effective definition and tags. If your UI uses different labels, use the equivalent fields in the official policy reference.

```json
{
  "cluster_type": {"type":"fixed","value":"all-purpose"},
  "data_security_mode": {"type":"fixed","value":"DATA_SECURITY_MODE_STANDARD"},
  "spark_version": {"type":"fixed","value":"<approved-runtime-id>"},
  "node_type_id": {"type":"fixed","value":"<approved-node-type-id>"},
  "driver_node_type_id": {"type":"fixed","value":"<approved-node-type-id>"},
  "autoscale.min_workers": {"type":"fixed","value":1},
  "autoscale.max_workers": {"type":"range","minValue":1,"maxValue":2,"defaultValue":2},
  "num_workers": {"type":"forbidden"},
  "autotermination_minutes": {"type":"fixed","value":15},
  "custom_tags.bu": {"type":"fixed","value":"finance"},
  "custom_tags.env": {"type":"fixed","value":"dev"},
  "custom_tags.application": {"type":"fixed","value":"compute-lab"}
}
```

This is a lab policy baseline, not a hardened production policy. For the final enterprise baseline review allowed instance pools, Spark configuration, init scripts, libraries, AWS instance profiles/spot, Azure spot/availability, log delivery and credentials. Restrict bypass paths explicitly using supported policy attributes; do not assume this fragment controls every attribute. Add approved libraries only if needed and review changes to library behavior.

### Step 3 — authorize the engineer

- Open the policy overview > See all permissions. Grant CAN USE to the dedicated lab engineering group.
- Verify the ordinary engineer does not receive Unrestricted cluster creation through a direct or inherited entitlement. Remove it only from the isolated lab identity/group if necessary and authorized.
- Review access to other policies, including Personal Compute, that could allow creating compute outside the intended guardrails. Do not change policies for unrelated users.
- Log in as the non-admin engineer. Open Compute > Create compute and select the lab policy. Inspect the resolved settings before any launch.

### Step 4 — prove policy enforcement

| Test | Expected result |
|---|---|
| Non-admin selects lab policy | Available |
| Fixed runtime/access mode/node types | Cannot select disallowed values |
| Choose more than two workers | Rejected or unavailable |
| Choose unrestricted policy | Not available if all relevant entitlement paths removed |
| Create second resource governed by same policy | Cannot exceed configured per-user limit (if tested with an approved first resource) |
| Analyst without policy grant attempts classic creation | Lab policy unavailable, unless another independently granted policy allows compute |
| Attach to another user's compute | Requires appropriate cluster ACL |

Use UI inspection first; do not launch a second cluster just to demonstrate denial. In the Azure DEV lab a cluster create request was submitted, then termination was requested; current workers = 0 and the form warned estimated available vCPUs = 0 versus 12 requested at maximum (driver plus two 4-vCPU workers). Do not infer a successful start, zero charges, or completed termination from that screen. Confirm terminal state, event log and billing later. Only after separately approved quota/cost, attach an isolated lab notebook and run a small test:

```python
spark.sql("SELECT current_user() AS executed_by, 1 AS health_check").show()
```

Capture policy name, selected runtime, access mode, autoscale bounds, effective principal and redacted result. Stop the cluster from Compute after testing; auto-termination is a backup safeguard, not a substitute for cleanup.

Optional library check (not run; only after approved startup):

```python
from importlib.metadata import version
from faker import Faker
print(version("Faker"))
fake = Faker()
display(spark.createDataFrame([(fake.name(), fake.city()) for _ in range(3)], ["synthetic_name", "synthetic_city"]))
```

**Lifecycle:** changing policy rules does not necessarily update existing compute automatically. Review compliance and plan enforcement/restart; reducing the resource-count limit does not automatically terminate existing resources. Deleting a policy does not automatically terminate its governed clusters.


### Additional bank/finance classic policy designs (offline)

Use the four shipped policy families in a classic-capable workspace as a design reference; these additional family exercises have not been executed. In Compute > Policies > Create policy, select the family, inspect inherited settings, edit the overrides JSON, set resource count in Advanced options, save, grant CAN USE only to the indicated account group, and validate with a non-admin. The examples below are **family overrides**, not complete cluster configurations. Replace runtime and node placeholders with the supported cloud-specific IDs; preserve and review the family's required settings. Never remove or replace a shared existing policy by name.

| Policy / family | Enterprise request | Control and rationale | Intended users / acceptance |
|---|---|---|---|
| FIN-PERSONAL / Personal Compute | Individual reconciliation notebook | Dedicated single-node baseline, short idle termination, tags, one resource per user | Approved individual developers; no multi-node selection |
| FIN-SHARED / Shared Compute | Data engineering team collaborates on data quality | Standard mode, bounded autoscaling, approved non-ML LTS, short idle timeout | Development engineers; reject above 2 workers; per-user UC |
| FIN-QUANT / Power User Compute | Actuarial modeling or risk team requires ML libraries or GPU | Dedicated, approved ML LTS / node types, bounded size, hourly DBU ceiling calibrated to SKU | Exception group, expiry and cost approval; not BI report consumers |
| FIN-BATCH / Job Compute | End-of-day ledger processing | New job cluster, job-only, bounded workers and run-as identity, SLA/timeouts at job layer | Deployment and runtime roles separately; no all-purpose launch |
| FIN-PIPELINE / custom (Lakeflow classic pipeline) | CDC / streaming ingestion | Pipeline-only policy, approved size and runtime controls supported for pipeline compute | Pipeline owner; test supported attributes in pipeline UI, not ordinary cluster form |

#### Additional policy properties — setting name, exact key, rule and value

Use the section 3 mapping for runtime, node types, access mode and autoscaling in each scenario. The table below names additional properties mentioned in the finance policy designs and hardening review; these are design recommendations, not additional changes made to the lab. Confirm compatibility with the selected family, runtime and cloud before use. For settings absent from the picker, use Custom JSON. Do not apply every example to every family.

| Scenario / UI setting name or search term | Exact JSON property | Rule type | Example value or action |
|---|---|---|---|
| Personal Compute — automatic termination | `autotermination_minutes` | Fixed | 15, hidden |
| Personal/Shared/Power User/Job — Tags: cost_center | `custom_tags.cost_center` | Fixed | FIN-DEV / FIN-RISK / FIN-BATCH as applicable |
| Personal Compute — Tags: team | `custom_tags.team` | Fixed | finance-engineering |
| Personal Compute — Single node (simple form) | `is_single_node` | Fixed | true if compatible; preserve inherited family constraints |
| Personal / Power User — access mode | `data_security_mode` | Fixed | DATA_SECURITY_MODE_DEDICATED |
| Power User — worker type | `node_type_id` | Allowlist | Approved cloud-specific node IDs |
| Power User — Max DBUs per hour | `dbus_per_hour` | Range | maxValue only; calculate an achievable ceiling |
| Job Compute — cluster type | `cluster_type` | Fixed | job |
| Job Compute — maximum workers | `autoscale.max_workers` | Range | Min 1, Max 4, Default 2 |
| Pipeline compute — cluster type | `cluster_type` | Fixed | dlt (pipeline-only) |
| Worker pool / driver pool | `instance_pool_id` / `driver_instance_pool_id` | Forbidden if no pools approved | No pool selection |
| Photon | `runtime_engine` | Fixed if required | PHOTON or STANDARD |
| Flexible worker / driver alternate node types | `worker_node_type_flexibility.alternate_node_type_ids` / `driver_node_type_flexibility.alternate_node_type_ids` | Fixed | Empty string disables alternate types if supported |
| Init scripts — Volume destinations | `init_scripts.*.volumes.destination` | Forbidden if disallowed | Review other supported destination types separately |
| Spark configuration (example key) | `spark_conf.spark.sql.shuffle.partitions` | Fixed if a workload requires it | Approved value as a string; not a universal default |
| Environment variables (example key) | `spark_env_vars.ENV` | Fixed if required | dev; never put secrets in policy JSON |
| Azure spot instances / availability | `azure_attributes.availability` | Fixed if required | ON_DEMAND_AZURE |
| Azure on-demand node count | `azure_attributes.first_on_demand` | Fixed if required | Review driver/worker availability and spot configuration together |

Example overrides, **not executed in this lab**:

```json
{
  "autotermination_minutes": {"type":"fixed","value":15,"hidden":true},
  "custom_tags.cost_center": {"type":"fixed","value":"FIN-DEV"},
  "custom_tags.team": {"type":"fixed","value":"finance-engineering"}
}
```
Apply to Personal Compute while preserving single-node/dedicated constraints. Set max resources per user = 1. For Shared Compute use the complete section 3 baseline plus the cost_center tag above.

```json
{
  "cluster_type": {"type":"fixed","value":"all-purpose"},
  "data_security_mode": {"type":"fixed","value":"DATA_SECURITY_MODE_DEDICATED"},
  "spark_version": {"type":"fixed","value":"<approved-ml-lts-id>"},
  "node_type_id": {"type":"allowlist","values":["<approved-node-id>"],"defaultValue":"<approved-node-id>"},
  "autotermination_minutes": {"type":"fixed","value":20},
  "custom_tags.cost_center": {"type":"fixed","value":"FIN-RISK"}
}
```
Power User: review inherited fixed/autoscale rules and cap both paths; add a `dbus_per_hour` range ceiling only after checking feasible configurations. It limits hourly DBUs, not total spend or wall-clock duration.

```json
{
  "cluster_type": {"type":"fixed","value":"job"},
  "spark_version": {"type":"fixed","value":"<approved-runtime-id>"},
  "autoscale.min_workers": {"type":"fixed","value":1},
  "autoscale.max_workers": {"type":"range","minValue":1,"maxValue":4,"defaultValue":2},
  "num_workers": {"type":"forbidden"},
  "custom_tags.cost_center": {"type":"fixed","value":"FIN-BATCH"}
}
```
Job Compute: also constrain node type, driver and access mode after reviewing family defaults. Pipeline-only design uses the virtual `cluster_type` value `dlt` where supported; pipeline-managed settings are not necessarily editable by policies. Do not blindly copy job or interactive rules.

Rule review: fixed/forbidden remove choices; allowlist/blocklist/regex/range constrain; unlimited with default is only a suggestion. A rule for `num_workers` alone does not bound `autoscale.max_workers`. Check both paths, library/init script permissions and inherited settings. Policy-level resource count is independent of node count. Admins/unrestricted creators can bypass normal policy selection: validate as a normal user. See [policy families](https://docs.databricks.com/aws/en/admin/clusters/policy-families), [definition](https://docs.databricks.com/aws/en/admin/clusters/policy-definition), [Personal Compute](https://docs.databricks.com/aws/en/admin/clusters/personal-compute).

## 4. Exercise 6.B — access modes and resource ACLs

> **Classic ACL work deferred.** Only the independent SQL/UC checks can be performed now via section 7.

On the created Standard compute, open its Permissions panel. Inspect CAN ATTACH TO, CAN RESTART and CAN MANAGE; grant only what an approved persona requires. The cluster owner/admin manages configuration; an engineer who collaborates on the cluster normally needs CAN ATTACH TO, not management.

| Mode | Design use | Evidence |
|---|---|---|
| Standard | Shared interactive or supported jobs workloads with isolated execution | Separate test identities receive their own UC privileges |
| Dedicated | Workload needing supported dedicated capabilities | Assigned user/group verified; do not confuse individual and group identity behavior |

If Lab 5A gold-only grants have been applied, use the finance analyst on an *already permitted* compute resource (warehouse or approved Standard cluster), not by granting extra permissions simply to make a test work.

```sql
SELECT current_user();
SELECT * FROM lab_finance_dev.gold.daily_balances;
-- Separate negative test, only after confirming the expected grants:
SELECT * FROM lab_finance_dev.restricted.payroll;
```

Expected: identity query succeeds, gold read succeeds only with adequate USE CATALOG, USE SCHEMA and SELECT; payroll remains denied if no effective grant exists. BROWSE alone does not grant SELECT. If the gold grant was skipped during Lab 5A, mark that test NOT RUN or verify the expected denial; do not assume a pass. Check account groups and inherited UC grants if actual results differ.

## 5. Exercise 6.C — job compute and service principal

> **Classic job compute deferred.** The job identity pattern is practiced with serverless in section 6.

Create a separate design named `lab-finance-dev-job` using Job Compute family or custom rules: `cluster_type=job`, approved LTS and nodes, bounded workers, compatible UC access mode, required cost tags. Do not reuse the all-purpose policy or copy its idle-time rule blindly: job-created compute normally terminates after the job.

- In the lab use an isolated DEV runtime service principal, not the simulated PROD identity. Ensure it has the workspace assignment, needed policy access and narrowly scoped UC grants. If selecting it as Run as, the configuring user needs appropriate Service Principal User delegation.
- In Jobs & Pipelines, create a job with one notebook task and approved new job compute (or serverless in section 6). Choose the DEV principal in Run as; set a small timeout (e.g. 10 minutes) and no automatic retry for the simple exercise.
- In a future classic workspace, run once only if cost is approved. Use the health-check notebook, check the actual execution identity and run result, record the run ID, confirm job compute shuts down after completion. Do not create or update business data.
- In an enterprise, a deployment principal creates/updates the job, a runtime principal executes it, and platform admins manage policies and ACLs. Grant each separately; do not give the runtime identity broad admin rights.

## 6. Exercise 6.D — serverless notebooks, jobs and spend attribution

**Start here for hands-on.** Databricks manages the serverless compute plane. Classic policies do not apply to these resources. Existing AWS workspace only; use synthetic data, isolated metadata, explicit cost approval before starting any compute, no new infrastructure. Current workspace may not expose every feature; record NOT AVAILABLE rather than enabling unsupported tiers or previews.

### 6.D.1 — policy and control map

| Request | Control | Where | Accountable owner |
|---|---|---|---|
| Finance developers need notebooks | Workspace entitlement, notebook ACL, environment and UC grants | Workspace settings, notebook, Catalog | Platform / steward |
| Finance overnight ledger refresh | Job ACL, service principal Run as, timeout, retries, concurrency, performance mode | Jobs & Pipelines | Workload owner |
| Finance vs risk cost allocation | Serverless usage policy; job/pipeline tags; warehouse tags separately | Settings > Compute / workload details | Platform and FinOps |
| Power BI month-end reporting | SQL access + warehouse CAN USE + UC grants + approved client identity/path | Warehouse, UC, Power BI | BI owner |
| Spending exceeds approval | Scoped budget and scheduled SQL alerts; incident owner acts | Account Usage / SQL Alerts | FinOps |
| Data cannot leave approved destinations | Context-based network policy, UC, secret and export settings | Account Security / workspace Settings | Security |
| AI inference endpoint governance | Endpoint ACL, usage tracking, rate limits and data handling | Serving / AI Gateway if available | AI platform; design only |

### 6.D.2 — create serverless usage policies (attribution)

Case: Retail Finance closes the ledger nightly; Risk Analytics uses ad hoc notebooks. Separate cost centers even when they share a workspace.

| Name | Tags | User role | Manager role |
|---|---|---|---|
| lab-finance-dev-serverless | team=finance-engineering, cost_center=FIN-DEV, bu=finance, env=dev, application=compute-lab | designated engineering group, isolated DEV runtime SP | platform admin |
| lab-risk-dev-serverless | team=risk-analytics, cost_center=RISK-DEV, bu=risk, env=dev, application=compute-lab | designated risk test group only (design if absent) | platform admin |

1. Workspace username menu > Settings > Compute > Serverless usage policies > Manage > Create. Verify you have permission and the feature is available. This is a centrally managed tagging object; it is not Compute > Policies.
2. Enter name and tags exactly as above; explicitly select the existing lab workspace (leaving workspace selection blank can apply across the account). Use generic tags only. Save.
3. Open policy > Permissions > Grant access. Give User to the intended account group and, for jobs, the approved runtime identity as appropriate. Give Manager only to the policy operator. Review actual assignment and workspace availability.
4. Sign in as the allowed non-admin, open a disposable notebook, choose Serverless and the intended policy. Inspect Environment version (client APIs and libraries, not a DBR picker). Do not install arbitrary packages. If there is a single assigned policy it can default for new resources; if multiple are available explicitly select the intended one (otherwise alphabetical default may apply).
5. Existing notebooks/jobs/pipelines need explicit updates; historic billing is not retagged. Select the policy on the existing or lab-created unscheduled job in Job details, confirm the identity running it, and save. Do not edit a shared job.
6. Run the health check below only if approved. For a job, record the run ID; after billing lands inspect tag coverage in section 8. A policy selected on the form is configuration evidence, not billing evidence. If the second group is absent, record design only; never broaden assignments to test.

```python
display(spark.sql("SELECT current_user() AS executed_by, 1 AS health_check"))
```

Expected negative case: risk-only user cannot select a Finance policy unless an inherited assignment exists. This is NOT a guarantee that the user cannot use serverless at all. A usage policy assigns attribution tags, not a monetary quota, data permission, network policy or compute creation gate. SQL warehouses have separate tags. Where supported, serverless workload scaling/rate-limit features are separate from budgets; review entitlement and documentation before proposing any change.

### 6.D.3 — serverless job governance and controlled performance experiment

Case: nightly reconciliation tolerates several minutes startup, whereas a close-critical report has a 2-minute target. Measure instead of assuming a cheaper SKU. Both performance modes bill under the same applicable SKU/rate; observed DBUs and duration can differ.

1. Create a disposable Python notebook `finance_cost_probe` in an isolated personal/lab path on existing serverless compute. Paste only the cell below; no external calls or writes. No schedule. Skip if cost not approved.
2. Jobs & Pipelines > Create job > one Notebook task, select Serverless, existing notebook and supported environment. Name `lab-finance-cost-probe`. Use approved isolated DEV service principal as Run as if available (workspace assignment and Service Principal User delegation necessary); if not, use your approved test user and mark production SP validation NOT RUN. Never use `sp-finance-prod-job` for the lab. Grant CAN VIEW to support where appropriate, CAN MANAGE RUN only to authorized operators, and CAN MANAGE to job maintainers; keep notebook edit rights narrow. A user triggering a job is not necessarily the execution identity.
3. Select Finance usage policy and verify tags before both runs; keep tags and run-as fixed. Max concurrent runs 1, timeout 10 minutes, zero retries if supported, no schedule. Keep the same task, environment and input.
4. Job details > Performance optimized off (Standard); save; Run now once. Record full job ID, Standard run ID, terminal result and timing. Wait for completion. Switch only performance mode to optimized and repeat once. Record second full run ID. No concurrent runs. If mode toggle absent, mark unavailable and use the hypothetical example below.
5. Compare timeline and cost with section 8. Do not make a third run unless necessary and approved. If tags were not configured initially, a separate tagged verification run is acceptable; exclude it from mode comparison.

```python
from pyspark.sql import functions as F
df = spark.range(1_000_000).select((F.col("id") % 100).alias("bucket"))
result = df.groupBy("bucket").count().orderBy("bucket")
display(result)
assert result.agg(F.sum("count")).first()[0] == 1_000_000
```

The earlier study example observed Standard 238 s and optimized 98 s, saving 140 s (58.8% of Standard duration); costs were not captured. This is an observation from a demo, not your measured result or guaranteed SLA. Cold start, input/cache and contention can bias one pair; repeat alternating trials only with budget approval. Do not promise 70% savings. Standard launch may be slower; mode is per job or pipeline schedule, not a universal workspace default.

Decision = cheapest successful mode within business SLA. Incremental cost per minute saved = (optimized list estimate − standard list estimate) / ((standard seconds − optimized seconds)/60), only if positive time savings and matched pricing. Keep unit and currency consistent. For scheduled jobs in production use service principal, environment/version management, bounded retries, timeout, notifications and job/UC ACL reviews; access to edit a privileged job or its notebook is a security-sensitive permission.

## 7. Exercise 6.E — SQL warehouse administration

### 7.1 — warehouse and access request: bank reporting / Power BI

Reuse the existing `dev_engineering_wh` if it is still the isolated lab warehouse and you are authorized; otherwise select an already available approved warehouse. Do not create or resize a warehouse or stop a shared one. Observe the actual size, min/max clusters, auto-stop, tags, owner and state; design any change offline. If allowed to edit the isolated lab warehouse's tags/ACLs only, capture original settings and restore them after the exercise.

| Role | Warehouse ACL | UC permissions / other layer |
|---|---|---|
| Analyst / BI author | CAN USE | SQL access entitlement and narrow UC USE CATALOG, USE SCHEMA, SELECT on approved gold objects |
| Dashboard-only consumer | Access to published artifact as applicable | Verify sharing and credential execution model; do not assume direct warehouse authorization |
| Operations read-only | CAN VIEW | Monitoring without query execution; query history can contain sensitive metadata |
| L2 SQL performance support | CAN MONITOR | Can execute queries and access monitoring; grant only if needed |
| Platform owner | CAN MANAGE / owner | Configuration, lifecycle, ACL; does not automatically equal all data rights |
| Other team | None | No warehouse access unless inherited elsewhere |

1. Workspace > SQL Warehouses > select existing lab warehouse > overview; read type and state. Click kebab menu > Edit to inspect sizing and auto-stop (cancel without saving), and Permissions to inspect ACL. Document owner, direct/inherited grants. On a dedicated disposable lab warehouse, an authorized admin may grant CAN USE to the lab finance group and CAN VIEW to an isolated support group; grant CAN MONITOR only to an approved power support persona. No changes to broad default groups.
2. Verify SQL access entitlement in workspace Settings > Identity and access > Groups/users. As ordinary analyst, use SQL Editor, select the warehouse and run the first query; this may start the existing warehouse and incur charges. As the steward-approved analyst verify gold access separately using existing synthetic data. Run the negative test separately to preserve errors as evidence. If Lab 5A grants not completed, expect denial / NOT RUN rather than opening production or broad access.

```sql
SELECT current_user() AS principal, 1 AS warehouse_health;
-- Only if the existing synthetic table and intended grant are verified:
SELECT COUNT(*) AS balance_rows FROM lab_finance_dev.gold.daily_balances;
-- Expected denial if this persona lacks SELECT; run separately:
SELECT COUNT(*) FROM lab_finance_dev.restricted.payroll;
```

3. As support-only persona check monitoring can be viewed but query execution fails with CAN VIEW absent other grants. As an unauthorized persona verify the warehouse is not selectable/usable. An admin session is not a valid negative test.
4. For Power BI Desktop, warehouse > Connection details > copy server hostname and HTTP path to Azure Databricks/Databricks connector as appropriate for cloud, use approved OAuth authentication and Import/DirectQuery. Same connection-path concept for Serverless and Pro. End-to-end identity differs between Desktop, service refresh and DirectQuery SSO; test the actual service identity, warehouse and UC grants. No actual Power BI connection or network configuration in this lab. See [client connectivity](databricks-client-connectivity-runbook.md).
5. Record redacted ACL, permission outcome and query timing. Check warehouse monitoring, queue, query profile and Query History. Stop only the isolated warehouse you started if approved, never shared compute.

### 7.2 — capacity and cost decision (recovered synthetic exercise)

Finance must finish a burst of 12 equal requests within 360 seconds and spend at most 30 fictional credits. Each slot executes one request at a time; all become ready after startup; rounds do not overlap; round partial minutes up. These are **simulated** assumptions, not Databricks rates or actual warehouse slots. Run locally or reason on paper.

```python
from math import ceil
for option, slots, wave, startup, rate in [
    ("A",4,110,60,3), ("B",8,110,60,6), ("C",4,80,60,7)
]:
    waves = ceil(12/slots)
    elapsed = startup + waves*wave
    credits = ceil(elapsed/60)*rate
    print(option, waves, elapsed, credits, elapsed <= 360, credits <= 30)
```

| Option | Waves | Elapsed | Credits | Decision |
|---|---:|---:|---:|---|
| A baseline | 3 | 390 s | 21 | Miss SLA |
| B more concurrency | 2 | 280 s | 30 | Pass both; no budget headroom |
| C faster individual execution | 3 | 300 s | 35 | Over budget |

Quarter end extension: 17 requests, startup 90 s: A needs 5 waves, 640 s, 33 credits; B 3 waves, 420 s, 42 credits; C 5 waves, 490 s, 63 credits. All fail; do not automatically resize. High queue with stable execution suggests examining horizontal scaling; slow queries with low queue suggest query plan/data layout, then size. Check actual startup, capacity and execution metrics separately. A warehouse with rapid startup may benefit from short auto-stop, but frequent BI polling/alerts may keep restarting or preventing idle stop. Example recommendation for an isolated future warehouse: 2X-Small or Small, min 1/max 1 initially, 5–10 minute serverless auto-stop where supported; increase only after measurements. Pro/Classic compute and cloud network requirements are design-only in this AWS serverless lab.

### 7.3 — read-only SDK inventory (optional)

Adapted from the recovered compute inventory cell; no shared config, hardcoded workspace address, stored secret or API mutation. Run only with existing authenticated workspace context and approval. Do not expose identifiers or names publicly. Use the UI if SDK auth is not configured.

```python
from databricks.sdk import WorkspaceClient
w = WorkspaceClient()
for x in w.warehouses.list():
    # Local inspection only; retain only relevant isolated lab settings.
    print(x.name, x.cluster_size, x.enable_serverless_compute,
          x.auto_stop_mins, x.min_num_clusters, x.max_num_clusters, x.state)
```

Do not call cluster/pool creation APIs or replace default policies. The archived SDK cells are not part of the live exercise.

## 8. Exercise 6.F — cost monitoring, security and operational governance

### 8.1 — budget alert process (no infrastructure)

Finance wants early notification at 50%, 75%, 90% and 100% of an illustrative USD 100 monthly lab budget. A budget is portfolio monitoring, not a workload admission control.

1. Account console > Usage > Budgets > Create budget (account admin; workspace admins may have scoped Governance Hub options).
2. Name `lab-finance-dev-monthly`; Resource types = All; explicitly select only the existing lab workspace. Keep tags unfiltered for total workspace spend; otherwise unallocated usage disappears. For a separate Finance-only budget, use cost_center=FIN-DEV and the same workspace; label overlapping budgets, do not sum them.
3. Add four unique USD amounts: 50, 75, 90, 100. Select approved test recipients or webhook only with consent; no external destination creation. Review email/webhook scope and save only if authorized. For delegated FinOps give Budget Viewer, or Budget Manager if responsible for edits, using supported roles.
4. Verify dashboard scope, currency, thresholds and recipients; do not run compute merely to exceed a threshold. Notification delivery may lag up to 24 hours. Record delivery NOT TESTED if no legitimate crossing.
5. 50: owner checks trends; 75: investigate untagged/retries/idle time; 90: escalate to platform lead and business owner, defer noncritical runs with approval; 100: incident decision on authorized job cancellation/schedule pause, not automatic stop. Do not change unrelated workloads. Budgets use list-price estimates (including applicable add-ons); discounts, credits and actual cloud/invoice charges differ. Product-specific Unity Gateway blocking is a different scope, not a general workspace-budget cap.

### 8.2 — data access and price-cardinality gate

Use an already approved analyst SQL warehouse or serverless notebook. System tables can be account-wide and sensitive: authorized billing/reporting identity only. Query only the existing workspace, AWS, and narrow dates. Do not grant account-wide raw system tables to ordinary finance users simply for this exercise. If missing tables/columns, check Catalog > system and documented setup with admin; do not enable features or create persistent tables here. Set SQL named parameters `workspace_id` (full ID as string), `job_id`, `standard_run_id`, `optimized_run_id` (full IDs). Run `DESCRIBE TABLE` for schema checks if needed. For notebook use SQL parameter widgets or replace placeholders locally; never publish credentials or identifiers. Each query can consume compute.

Before pricing, check whether each signed usage record matches one rate at its usage end time. If any anomaly appears, hold the estimate, not just drop bad rows. Pricing may change across time; do not join on SKU alone.

```sql
WITH matches AS (
  SELECT u.record_id, COUNT(p.price_start_time) AS price_matches,
         COUNT(p.pricing.effective_list.default) AS nonnull_prices
  FROM system.billing.usage u
  LEFT JOIN system.billing.list_prices p
    ON u.account_id = p.account_id AND u.cloud = p.cloud
   AND u.sku_name = p.sku_name AND u.usage_unit = p.usage_unit
   AND u.usage_end_time >= p.price_start_time
   AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  WHERE u.workspace_id = :workspace_id AND u.cloud = 'AWS'
    AND u.usage_date >= date_sub(current_date(), 30)
    AND u.usage_unit = 'DBU'
  GROUP BY u.record_id
)
SELECT price_matches, nonnull_prices, COUNT(*) AS records
FROM matches
GROUP BY price_matches, nonnull_prices;
```

Only (1,1) should appear; no rows means no billing evidence yet. Verify record uniqueness and check exact dates if records are incomplete; re-run before publication. Price by applicable account, cloud, SKU/unit and effective time interval; use signed corrections (original, retraction, restatement). DBUs are not dollars, and never aggregate DBUs with GB or token units. Never round intermediate usage amounts prematurely.

### Signed billing exercise (recovered synthetic code)

Reconcile B7 only; X9 is another run. Units are fictional and cents are not actual Databricks pricing.

```python
events = [('B7',10,20),('B7',10,-20),('B7',10,12),
          ('B7',30,18),('X9',40,90)]
for mode in ('positive only','signed'):
    cents = sum(q*(30 if minute < 30 else 50)
                for run,minute,q in events
                if run == 'B7' and (mode == 'signed' or q > 0))
    print(mode, cents, 'cents; over by', max(0,cents-1200))
```

Expected positive-only 1,860 cents (660 above threshold), signed 1,260 cents (60 above). The omitted −20 credit is 600 cents. At minute 30 the rate changes. If a second rate overlaps minute 30, withhold publication; pricing owner resolves ambiguity. Audit evidence of a tag edit or warehouse start alone does not prove causation or attribution.

### 8.3 — compare run durations

```sql
SELECT
  workspace_id, job_id, run_id,
  CASE WHEN run_id = :standard_run_id THEN 'STANDARD'
       WHEN run_id = :optimized_run_id THEN 'PERFORMANCE_OPTIMIZED' END AS expected_mode,
  MIN(period_start_time) AS started_at,
  MAX(period_end_time) AS ended_at,
  TIMESTAMPDIFF(SECOND, MIN(period_start_time), MAX(period_end_time)) AS elapsed_seconds
FROM system.lakeflow.job_run_timeline
WHERE workspace_id = :workspace_id
  AND job_id = :job_id
  AND run_id IN (:standard_run_id, :optimized_run_id)
GROUP BY workspace_id, job_id, run_id
ORDER BY started_at;
```

Timeline rows can be sliced into hourly periods; aggregate by run rather than treating each slice as a distinct run. Verify terminal success from the job UI or final non-null timeline result_state before comparing. The timeline may not yet contain a recent run.


### 8.4 — billing evidence: actual mode, DBUs and list-price estimate

First run the price-cardinality gate in section 8.2. Create a session-local view for reuse only when every included record has exactly one effective non-null list price. Keep signed corrections (retractions and restatements) in usage totals. Join time-effective matching prices instead of hardcoding a DBU rate. Filter to DBU usage for this comparison; other usage units require separate reporting. Missing price joins remain visible.

```sql
CREATE OR REPLACE TEMP VIEW lab_priced_dbu_usage AS
SELECT
  u.workspace_id,
  u.usage_date,
  u.usage_metadata.job_id AS job_id,
  u.usage_metadata.job_run_id AS run_id,
  u.identity_metadata.run_as AS run_as,
  u.billing_origin_product AS product,
  u.product_features.performance_target AS performance_target,
  u.product_features.is_serverless AS is_serverless,
  u.custom_tags,
  u.sku_name,
  u.usage_quantity AS dbus,
  p.currency_code,
  p.pricing.effective_list.default AS unit_list_price,
  u.usage_quantity * p.pricing.effective_list.default AS estimated_cost
FROM system.billing.usage u
LEFT JOIN system.billing.list_prices p
  ON u.account_id = p.account_id
 AND u.cloud = p.cloud
 AND u.sku_name = p.sku_name
 AND u.usage_unit = p.usage_unit
 AND u.usage_end_time >= p.price_start_time
 AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE u.workspace_id = :workspace_id
  AND u.cloud = 'AWS'
  AND u.usage_date >= date_sub(current_date(), 30)
  AND u.usage_unit = 'DBU';
```

Run the view and subsequent queries in the same supported session, not separate SQL editor sessions. If temporary views or parameters in view definitions are unsupported, replace `:workspace_id` with your approved full quoted workspace ID locally or use this SELECT as a CTE for each query. Restrict report range to the intended billing window.

```sql
SELECT job_id, run_id, performance_target, currency_code,
       SUM(dbus) AS total_dbus,
       ROUND(SUM(estimated_cost), 4) AS estimated_list_cost,
       COUNT_IF(unit_list_price IS NULL) AS unpriced_records
FROM lab_priced_dbu_usage
WHERE job_id = :job_id
  AND run_id IN (:standard_run_id, :optimized_run_id)
  AND product = 'JOBS'
  AND is_serverless = true
GROUP BY job_id, run_id, performance_target, currency_code
ORDER BY run_id, currency_code;
```

Expect billing for exactly both intended runs and the mode corresponding to each. If there are missing price rows or multiple currencies, do not report an incomplete cost as final or add unlike currencies. List prices do not include all costs and can differ from negotiated invoice rates.

### 8.5 — chargeback hygiene by team and product

```sql
SELECT COALESCE(NULLIF(TRIM(custom_tags['team']), ''), 'UNTAGGED') AS team,
       product, currency_code,
       SUM(dbus) AS total_dbus,
       ROUND(SUM(estimated_cost), 4) AS estimated_list_cost,
       COUNT_IF(unit_list_price IS NULL) AS unpriced_records
FROM lab_priced_dbu_usage
GROUP BY 1, 2, 3
ORDER BY estimated_list_cost DESC NULLS LAST;
```

```sql
SELECT currency_code,
       ROUND(SUM(estimated_cost), 4) AS priced_cost,
       ROUND(SUM(CASE WHEN NULLIF(TRIM(custom_tags['team']), '') IS NULL
                      THEN estimated_cost ELSE 0 END), 4) AS untagged_priced_cost,
       ROUND(100 * TRY_DIVIDE(
         SUM(CASE WHEN NULLIF(TRIM(custom_tags['team']), '') IS NULL
                  THEN estimated_cost ELSE 0 END),
         SUM(estimated_cost)), 2) AS untagged_cost_pct,
       COUNT_IF(unit_list_price IS NULL) AS unpriced_records
FROM lab_priced_dbu_usage
GROUP BY currency_code;
```

Untagged usage must remain visible; the earlier demo did not record exact amounts. Untagged is an ownership-remediation queue, not proof that a specific team owns the usage. This is a 30-day DBU-only workspace view, not complete account chargeback. Add cost_center, env and product in separate reconciliation queries; preserve missing categories. Inspect non-DBU usage separately; investigate shared-service costs with a defined allocation method.


### 8.6 — combine run, cost and tagging evidence

```sql
WITH runs AS (
  SELECT workspace_id, job_id, run_id,
         MIN(period_start_time) AS started_at,
         TIMESTAMPDIFF(SECOND, MIN(period_start_time), MAX(period_end_time)) AS elapsed_seconds
  FROM system.lakeflow.job_run_timeline
  WHERE workspace_id = :workspace_id AND job_id = :job_id
    AND run_id IN (:standard_run_id, :optimized_run_id)
  GROUP BY workspace_id, job_id, run_id
), costs AS (
  SELECT workspace_id, job_id, run_id, performance_target, currency_code,
         SUM(dbus) AS total_dbus,
         SUM(estimated_cost) AS estimated_list_cost,
         SUM(CASE WHEN NULLIF(TRIM(custom_tags['team']), '') IS NULL
                  THEN estimated_cost ELSE 0 END) AS untagged_priced_cost,
         COUNT(*) AS billing_records,
         COUNT_IF(unit_list_price IS NULL) AS unpriced_records
  FROM lab_priced_dbu_usage
  WHERE job_id = :job_id AND run_id IN (:standard_run_id, :optimized_run_id)
    AND product = 'JOBS' AND is_serverless = true
  GROUP BY workspace_id, job_id, run_id, performance_target, currency_code
)
SELECT r.run_id,
       CASE WHEN r.run_id = :standard_run_id THEN 'STANDARD'
            ELSE 'PERFORMANCE_OPTIMIZED' END AS expected_mode,
       c.performance_target AS billing_mode,
       r.started_at, r.elapsed_seconds,
       c.total_dbus, c.currency_code,
       ROUND(c.estimated_list_cost, 4) AS estimated_list_cost,
       ROUND(c.untagged_priced_cost, 4) AS untagged_priced_cost,
       CASE WHEN c.billing_records IS NULL THEN 'PENDING_BILLING'
            WHEN c.unpriced_records > 0 THEN 'INCOMPLETE_PRICING'
            WHEN c.performance_target IS NULL THEN 'MISSING_MODE'
            WHEN c.performance_target <>
                 CASE WHEN r.run_id = :standard_run_id THEN 'STANDARD'
                      ELSE 'PERFORMANCE_OPTIMIZED' END THEN 'MODE_MISMATCH'
            ELSE 'BILLING_PRESENT' END AS evidence_status
FROM runs r
LEFT JOIN costs c ON r.workspace_id = c.workspace_id
 AND r.job_id = c.job_id AND r.run_id = c.run_id
ORDER BY r.started_at;
```

Run-level results can have multiple rows if there are differing modes or currencies; investigate before aggregating. A missing run timeline row means execution evidence is unavailable, not zero seconds. Compare exactly two successful job runs. Section 8.5 separately covers the workspace tag-quality view. Check tag propagation for the comparison runs or, if necessary, the additional tagged verification run. Verify the actual expected values, not just non-null tags.

```sql
SELECT job_id, run_id, custom_tags['team'] AS team,
       custom_tags['cost_center'] AS cost_center,
       custom_tags['env'] AS env, SUM(dbus) AS dbus
FROM lab_priced_dbu_usage
WHERE job_id = :job_id
  AND run_id IN (:standard_run_id, :optimized_run_id)
  AND product = 'JOBS' AND is_serverless = true
GROUP BY 1,2,3,4;
```

Expected team=finance-engineering, cost_center=FIN-DEV, env=dev for both runs. Any missing/wrong tag is a remediation action. If using a separate verification run, substitute that run ID locally. 


### 8.7 — SQL warehouse monitoring: queue vs execution and failures

The recovered inventory/query-history exercise is scoped to the lab workspace and one warehouse ID. Query History can contain SQL text, actors and parameters; do not export raw data. Account access can include multiple workspaces. Use aggregate operational statistics rather than exposing query text.

```sql
SELECT compute.warehouse_id AS warehouse_id, execution_status,
       COUNT(*) AS queries,
       ROUND(percentile_approx(total_duration_ms, 0.95)/1000, 2) AS p95_total_s,
       ROUND(percentile_approx(waiting_at_capacity_duration_ms, 0.95)/1000, 2) AS p95_queue_s,
       ROUND(percentile_approx(waiting_for_compute_duration_ms, 0.95)/1000, 2) AS p95_startup_s,
       ROUND(percentile_approx(execution_duration_ms, 0.95)/1000, 2) AS p95_execution_s
FROM system.query.history
WHERE workspace_id = :workspace_id
  AND compute.warehouse_id = :warehouse_id
  AND start_time >= current_timestamp() - INTERVAL 7 DAYS
GROUP BY 1,2
ORDER BY queries DESC;
```

Compare equivalent workload windows and successful queries; inspect failures separately. Missing metrics are unknown, not zero. P95s are separate distributions and not additive. In monitoring UI compare scaling events, active vs queued queries and startup; to investigate idle fraction use warehouse events/uptime windows and query activity aligned on warehouse and time, not the latest config row alone. Warehouse changes are offline recommendations in this lab.

### 8.8 — scheduled anomaly alert and dashboard (optional lab configuration)

Case: yesterday's serverless DBUs for this workspace are at least twice the preceding 7 complete day's average. Do not mix usage units or treat missing delivery as zero. Set the approved workspace literal in the alert query locally (no interactive parameters in a scheduled alert unless supported). This query returns one row: 1 = investigate anomaly, 0 = below threshold, NULL = insufficient data. Days with no DBU rows are treated as unknown until a billing delivery/zero-spend check confirms otherwise.

```sql
WITH daily AS (
  SELECT usage_date, SUM(usage_quantity) AS dbus
  FROM system.billing.usage
  WHERE workspace_id = :workspace_id AND cloud = 'AWS'
    AND product_features.is_serverless = true AND usage_unit = 'DBU'
    AND usage_date BETWEEN date_sub(current_date(),8) AND date_sub(current_date(),1)
  GROUP BY usage_date
), stats AS (
  SELECT MAX(CASE WHEN usage_date = date_sub(current_date(),1) THEN dbus END) AS yesterday,
         AVG(CASE WHEN usage_date < date_sub(current_date(),1) THEN dbus END) AS baseline,
         COUNT_IF(usage_date < date_sub(current_date(),1)) AS baseline_days
  FROM daily
)
SELECT yesterday, baseline, baseline_days,
       CASE WHEN baseline_days <> 7 OR yesterday IS NULL OR baseline <= 0 THEN NULL
            WHEN yesterday >= 2*baseline THEN 1 ELSE 0 END AS anomaly
FROM stats;
```

1. SQL Editor run once with authorized workspace scope; verify window/time zone, billing freshness and correction delivery. No historical rows is not a pass.
2. Alerts > Create Alert > paste query, choose existing approved warehouse, select first value of `anomaly` equals 1. Check Test condition; for a dry test use `SELECT 1 AS anomaly` in a disposable unscheduled test, then restore the real query. If NULL/no data, route as separate telemetry-health finding.
3. In a real deployment schedule daily after the billing ingestion window, use approved notifications, check execution identity and permissions, avoid sensitive output. In this lab leave schedule off unless explicitly approved; regular schedules can incur charges. It is possible to design a faster operational alert for audit events with overlap/deduplication, but billing data is not realtime.
4. Validate trigger and non-trigger using synthetic inputs; verify evaluation history and recipient only if tested. Record alerts disabled after lab. FinOps reviews anomaly and budget separately.
5. Design an AI/BI dashboard (no persistent table creation) from scoped daily/product/cost-center aggregates and month-to-date estimated cost, with explicit untagged and incomplete-price indicators. Share aggregate data with controllers, not actor-level records. For production use an approved governed reporting dataset, freshness and access controls.

### 8.9 — audit and security governance

Case: a support engineer reports finance report stale after a configuration change; Security asks who changed permissions and whether an unauthorized reader gained access. Collect scoped evidence before changing settings. Use account admin and Security owner for account policy; workspace admins for workspace settings; data steward for UC. No real network changes, credential creation, global toggles or IP allowlists in this exercise.

**Audit discovery** — check known local events and action names first. Audit schema uses `response.statusCode` (not `status_code`). System table events can lag or be region-scoped. Account-level events can have workspace_id=0; account admin must use approved separate query and target-object filtering, never expose all account activity to the lab user.

```sql
SELECT service_name, action_name, COUNT(*) AS events,
       COUNT_IF(response.statusCode >= 400) AS failed
FROM system.access.audit
WHERE workspace_id = :workspace_id
  AND event_date >= date_sub(current_date(),7)
GROUP BY 1,2
ORDER BY events DESC LIMIT 25;
```

```sql
SELECT event_time, service_name, action_name, user_identity.email AS actor,
       request_id, response.statusCode AS status_code
FROM system.access.audit
WHERE workspace_id = :workspace_id
  AND event_date >= date_sub(current_date(),7)
  AND (
    lower(action_name) RLIKE 'permission|acl|grant|revoke|policy'
    OR (service_name = 'workspace' AND action_name = 'workspaceConfKeys')
  )
ORDER BY event_time DESC LIMIT 100;
```

The discovery regex is intentionally broad, not a complete detection rule. Verify matching service/action in current [audit event reference](https://docs.databricks.com/aws/en/admin/account-settings/audit-logs) and correlate target ID, request ID, approved ticket, actor and status locally; avoid raw request_params or query text in shared evidence. To detect unexpected admin grants use the exact observed admin-grant action(s), a rolling time window and an allowlist of approved changes, with alert overlap and request/event ID deduplication. Test with an existing approved event or a synthetic row, never grant admin merely to generate an alert. A successful audit API response is not proof that unauthorized access occurred; verify effective ACL and negative test. If no data arrives mark pending, check region and retention.

| Control / where to inspect | Enterprise design | Evidence / caution |
|---|---|---|
| Account console > Security > network policies | Restrict outbound serverless destinations to approved UC locations and permitted FQDN/S3; simulate dry run before enforcement (Enterprise tier); ingress controlled separately | Inspect existence, binding, effective defaults; do not create/apply policy, network endpoints or private connectivity here |
| Workspace Settings > Compute / security | User isolation on classic (deferred); no insecure shared clusters; review shell/DBFS/export controls where applicable | Observe only; serverless has different feature support; no disabling shared workspace features |
| Workspace Settings > Advanced > Verbose audit logs | Security-approved metadata/command audit with controlled retention | Verify status, test harmless existing notebook command only if already enabled; command text availability varies by surface/redaction; do not expose it |
| Account-level RestrictWorkspaceAdmins | Consider status RESTRICT_TOKENS_AND_JOB_RUN_AS and separate disable_gov_tag_creation=true for governance separation | Observe existing account/workspace configuration if permitted. No change; restricts impersonation/token actions but does not remove all job ACL privileges |
| Job ACL and notebook permissions | Deployment principal separate from runtime; approved operators may run, only maintainers edit; narrow outputs | Verify Run as and ACL; no prod SP/token operations |
| UC ownership, grants, governed tags/ABAC | Governance steward owns classification; authorized policies enforce masks/row filters; finance analyst gold only, payroll restricted | Use positive/negative tests section 7, not labels alone; no grants to broad groups |
| Secret access and exports | Prefer workload OAuth/federation and narrow credential scope; avoid printing secrets; review result/download/export posture | Never read secret values or mint tokens in this lab; no broad admin grants |

**Incident simulation: finance daily balances stale.** Analyst signs in 08:10, refresh has transport timeout at 08:11, at 08:20 the refresh principal can read and a guest receives explicit authorization denial. Dashboard nevertheless shows yesterday's date rather than today's close. Sign-in only confirms client ingress; timeout is no evidence of permission denial; successful refresh storage read is not proof that report is current. Hold release, route transport issue to network owner, identity/grant failure to IAM/steward, stale report to engineering. Verify current business date, authorized read and denied unauthorized read before reopening; no public fallback. Record UTC, generic actor, result class and ticket only. In AWS, serverless managed connectivity / context-based egress differs from classic AWS VPC/IAM; Azure serverless NCC and ADLS access connector/private endpoints are a later architecture lab, not configured here.

**Governance / DR tabletop (no failover).** Certified balance manifest A=20, B=30, C=50. Recovered copy A=20, B=30, B=50 has three rows totaling 100 but wrong identities. Compare exact sorted pairs, uniqueness, data watermark, one active writer and positive/negative access checks; do not reopen because totals match. A valid 09:50 recovery point for a 10:00 failure leaves a ten-minute gap; RTO ends at safe business acceptance, not workspace ready. No restore/clone or production catalog change.

### 8.10 — model serving and AI cost controls (optional design only)

Recovered compute material also covers endpoint administration. Bank fraud scoring may have a serving endpoint; conversational analytics may use foundation models. Do not provision or query a model in the current lab. If already authorized, inspect Serving > existing endpoint > Permissions, metrics and AI Gateway / Unity Gateway controls where applicable. Distinguish endpoint CAN QUERY, CAN VIEW, CAN MANAGE from SQL warehouse permissions; built-in models may use UC privileges or gateway policies depending on surface. Track request errors, latency, tokens and rate limits, review usage tracking and inference-table privacy; inference tables can contain sensitive payloads. A rate limit is not a monthly budget and scale-to-zero can add cold-start latency. Do not change defaults. Optional billing read (same approved workspace scope):

```sql
SELECT COALESCE(usage_metadata.endpoint_name,'unallocated') AS endpoint,
       sku_name, usage_unit, SUM(usage_quantity) AS usage
FROM system.billing.usage
WHERE workspace_id = :workspace_id AND cloud = 'AWS'
  AND usage_date >= date_sub(current_date(),7)
  AND billing_origin_product = 'MODEL_SERVING'
GROUP BY 1,2,3;
```

No rows may simply mean no serving usage. Keep each unit separate. No AI endpoints, credentials, inference tables or traffic are created by this lab.

## 9. Acceptance evidence and cleanup

| Control / exercise | Expected evidence | Status at authoring |
|---|---|---|
| Preflight | Existing Azure DEV classic-capable and AWS serverless-only workspaces; no new infrastructure requested by this update | Azure access confirmed; AWS independent |
| Azure account admin baseline | AIM/SSO, feature enablement and account settings reviewed; non-admin login | REVIEWED; see 2A for observed vs recommended settings |
| Azure classic policy creation | Custom lab-finance-dev-standard created, CAN USE granted in isolated lab | PASS (UI); production dedicated engineering group still recommended |
| Non-admin policy enforcement | Only custom policy visible after Personal Compute restriction; max worker 5 rejected; runtime, node type, termination and fixed tags locked | PASS (UI) |
| Classic resource per-user limit; ACL; runtime / library | Second-cluster denial, cross-user attachment and UC authorization, actual Spark and Faker execution | NOT RUN; quota warning: 0 available / 12 requested |
| Azure classic cleanup | Termination request submitted; current workers 0; verify final status/event log/billing | PENDING |
| Additional classic policy families, ACLs, pools and jobs | Reviewed design; no additional provisioning | DEFERRED |
| Identity & notebook | Non-admin current_user, intended entitlement and policy assignment | NOT RUN |
| Serverless job | Two successful equivalent run IDs, only mode varies, scope/timeouts/run-as recorded | NOT RUN |
| Usage policy | Intended group/SP grants, existing lab workspace binding, tags on new usage | NOT RUN |
| SQL warehouse | Existing warehouse, analyst CAN USE, support CAN VIEW, denied unauthorized access, UC checks | NOT RUN |
| Capacity and signed billing simulations | Reproduce results; distinguish rate/quantity and capacity/access | Offline examples verified arithmetically |
| Budget | Workspace scope, four thresholds, owner and recipients; notification if actual crossing | NOT RUN |
| SQL anomaly alert | Test trigger/no-trigger, freshness/NULL branch, no active test schedule | NOT RUN |
| Billing/chargeback | Both modes, price cardinality = 1, correction-aware DBUs/USD, untagged spend | PENDING after runs |
| Audit/governance | Scoped events, effective ACL evidence, no privileged change | NOT RUN |
| AI and network controls | Reviewed design, no endpoint/network change | DESIGN ONLY |

Record: ticket, test persona alias, UTC timestamp, expected/observed, outcome PASS/FAIL/NOT RUN/DEFERRED/PENDING, evidence ID (redacted), affected resource alias, owner, rollback and next checkpoint. Never commit actual identifiers, personal emails, IPs, tokens, sensitive queries or raw outputs. A successful configuration save is only one evidence layer; test behavior and later telemetry independently.

Cleanup: disable/delete only the unscheduled lab job or temporary alert metadata you created after evidence collection; remove only lab-specific policy/budget assignments or objects after checking dependencies and approval. Restore original isolated warehouse ACL/tags if changed; stop only a lab warehouse that you started and own. Do not delete catalogs, shared policy or default groups, alter production job identities, provision cloud resources, or make actual network changes. Check no unintended schedules/runs remain, and revisit billing after ingestion. When in doubt leave resource unchanged and hand over to owner.

## 10. Architect interview checkpoint

For a **platform engineer**, explain request → identity/entitlement → compute configuration → authorization → observation → ticket/rollback. Discuss architecture as the reason for each control, not as a substitute for practical administration.

1. A developer can start a serverless notebook but has no classic policy; expected? Yes: these are separate compute governance surfaces.
2. Why can't a usage policy enforce a dollar cap? It tags supported usage; budgets notify and operational owners respond.
3. Why does a billing estimate require signed records and correct effective prices? Retractions/restatements correct quantities; invalid joins double count costs.
4. Why confirm the runtime identity as well as the person who started a job? The run-as principal controls execution data access; trigger/edit permissions are distinct.
5. Analyst runs SELECT 1 but payroll is denied: how do you resolve? Check effective UC grants, not warehouse size; parent USE and SELECT are separate.
6. BI burst queue rises, query execution constant: investigate concurrency; low queue/slow single query: plan/query layout then size.
7. Does budget threshold kill all jobs? No; separately scoped product features may differ. Escalation and approved intervention are essential.
8. What confirms network recovery? Correct origin DNS, transport, service authentication, UC authorization and data freshness; ingress and egress are distinct.
9. Why not test as admin? Broad privileges mask intended denials; use ordinary persona.
10. Why compare two full run IDs with identical task/environment? Avoid unrelated runs, isolate performance-mode change; check list prices, repeat under comparable load if necessary.
11. Why can a model endpoint rate limit not fix SQL queueing? Separate resources, permission and capacity controls.
12. What if telemetry is late? Mark pending; retry within authorized scope, never report missing usage as zero.

Next: [client connectivity and integration support](databricks-client-connectivity-runbook.md), then automation and operational acceptance in the [implementation walkthrough](enterprise-platform-implementation-walkthrough.md#lab-7--automation-and-operational-acceptance).

## Official references

**AWS — current lab**

- [Serverless usage policies](https://docs.databricks.com/aws/en/admin/usage/budget-policies) · [Tagging](https://docs.databricks.com/aws/en/getting-started/starter-journey/cost-monitoring/tag-compute-and-jobs) · [Serverless jobs](https://docs.databricks.com/aws/en/jobs/run-serverless-jobs) · [Serverless performance modes](https://docs.databricks.com/aws/en/compute/serverless/performance-modes) · [Serverless notebooks](https://docs.databricks.com/aws/en/compute/serverless/notebooks).
- [SQL warehouse create/manage](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) · [Resource ACLs](https://docs.databricks.com/aws/en/security/auth/access-control/) · [Query history schema](https://docs.databricks.com/aws/en/admin/system-tables/query-history) · [SQL alert creation](https://docs.databricks.com/aws/en/sql/user/alerts/create).
- [Budgets](https://docs.databricks.com/aws/en/admin/account-settings/budgets) · [Budget threshold limits](https://docs.databricks.com/aws/en/getting-started/starter-journey/cost-monitoring/budget-alerts) · [Usage schema](https://docs.databricks.com/aws/en/admin/system-tables/billing) · [Pricing schema](https://docs.databricks.com/aws/en/admin/system-tables/pricing) · [Cost queries](https://docs.databricks.com/aws/en/admin/usage/system-tables) · [Job run timelines](https://docs.databricks.com/aws/en/admin/system-tables/jobs).
- [Audit schema](https://docs.databricks.com/aws/en/admin/system-tables/audit-logs) · [Verbose audit logs](https://docs.databricks.com/aws/en/admin/account-settings/verbose-logs) · [Workspace admin restrictions](https://docs.databricks.com/aws/en/admin/workspace-settings/restrict-workspace-admins) · [Serverless egress](https://docs.databricks.com/aws/en/security/network/serverless-network-security/network-policies) · [Security best practices](https://docs.databricks.com/aws/en/voices/security/security-best-practices-aws).
- [Classic compute policies](https://docs.databricks.com/aws/en/admin/clusters/policies/) · [Policy definition](https://docs.databricks.com/aws/en/admin/clusters/policy-definition) · [Policy families](https://docs.databricks.com/aws/en/admin/clusters/policy-families) · [Standard access mode](https://docs.databricks.com/aws/en/compute/standard-overview) · [Pools](https://docs.databricks.com/aws/en/compute/pools) (design only).

**Azure — existing classic DEV policy lab and comparison:** [Classic compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies) · [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies) · [SQL warehouse options](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create-sql-warehouse) · [Cost system tables](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables). An AWS metastore cannot be attached to an Azure Databricks workspace. Same Entra identity provider does not combine cloud accounts or metadata. Keep AWS serverless exercises on the existing AWS workspace; Azure classic policy exercise uses the existing Azure DEV workspace. Azure networking, ADLS Gen2 and access connector changes are separate work.

Review current UI, tier availability, permissions and documentation before execution. Examples are original/adapted from the user's lab simulations and training notes; Azure UI policy creation and selected enforcement checks were observed, while runtime and remaining exercises are unverified.
