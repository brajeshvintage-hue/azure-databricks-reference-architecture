# Lab 6 — Classic compute policies and serverless administration

**Track:** Databricks platform administration | **Hands-on:** existing AWS Databricks lab workspace | **Estimated time:** 90–150 minutes, excluding provisioning delays.

[Platform implementation roadmap](enterprise-platform-implementation-walkthrough.md#lab-6--classic-compute-policies-and-serverless-usage) · [Lab 5A — Unity Catalog RBAC](databricks-unity-catalog-rbac-lab.md) · [Client connectivity — Lab 6A](databricks-client-connectivity-runbook.md)

**Status:** instructions prepared; live implementation and acceptance checks pending. Lab 5A concepts were reviewed; its remaining live authorization evidence is not a prerequisite for policy design. Run any data-access tests only after the relevant grants have been verified.

## 1. Enterprise support request

Finance development engineers need interactive Spark compute; finance analysts need SQL; a finance processing job needs a stable non-human execution identity. As platform administrator, design a controlled compute service with an approved runtime, bounded capacity, individual data authorization, cost attribution and an operational support model.

Do not create new cloud accounts or workspaces for this exercise. Use the existing non-production lab only. The `lab_finance_dev` catalog is synthetic; `lab_finance_prod` and the older `lab_finance_prd` are simulated production catalogs, not actual production workspaces. Do not change either production catalog. Names below are lab placeholders. Creating policies does not require starting a cluster, but cluster, warehouse and serverless execution may incur charges. Review estimated cost and stop resources when finished.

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
4. Check whether this AWS workspace supports classic compute, which node types are offered, and whether a supported LTS runtime is selectable. Some workspace configurations support serverless only. If classic compute is unavailable or cost approval is absent, complete the design and serverless sections; mark classic execution NOT RUN.
5. Confirm a serverless notebook and SQL warehouse are available before using them. Check current feature/region eligibility and pricing. Never assume that Azure VM SKUs are valid AWS instance types.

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

**Request:** allow development engineers to create one bounded interactive classic cluster each, without unrestricted cluster creation.

### Step 1 — policy design

| Control | Lab target | Reason |
|---|---|---|
| Workload type | All-purpose only | Dedicated policy for jobs later |
| Access mode | Standard | User-isolated shared execution with UC |
| Runtime | One approved supported LTS identifier from this workspace | Repeatable dependencies and support lifecycle |
| Driver and worker types | One suitably small approved AWS node type, or equivalent Azure SKU in an Azure lab | Prevent expensive machine selection |
| Workers | Autoscale 1–2 | Bound lab capacity |
| Auto-termination | 15 minutes | Avoid idle charges |
| Resources per user | 1 (policy advanced setting) | Reduce concurrent cluster proliferation |
| Cost tags | `bu=finance`, `env=dev`, `application=compute-lab` | Cost ownership and allocation |
| DBU/hour limit | Optional after estimating selected configuration | Per-resource consumption guardrail, not an account spending cap |

Standard access mode is appropriate for supported collaborative Spark workloads. Dedicated access mode assigns compute to an approved user or group; group execution has different data-authorization semantics. Check the runtime-specific access-mode limitations before allowing ML, GPUs, R, RDDs or specialized APIs. Do not create legacy no-isolation shared compute.

### Step 2 — create and configure

1. Compute > Policies > Create policy.
2. Name it `lab-finance-dev-standard`. Choose a custom definition (no family) for this exercise or deliberately review a chosen family's existing rules.
3. Under Advanced options, set the maximum resources per user to 1. Set the cluster type and optional DBU/h ceiling consistently with the JSON.
4. In Definitions, use Edit definition as JSON. Replace BOTH placeholder IDs with exact selectable IDs for a supported non-ML LTS runtime and an approved small node type in your cloud. Do not paste unresolved placeholders or guess instance availability.
5. Save the policy and review its effective definition and tags. If your UI uses different labels, use the equivalent fields in the official policy reference.

```json
{
  "cluster_type": {"type":"fixed","value":"all-purpose"},
  "data_security_mode": {"type":"fixed","value":"USER_ISOLATION"},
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

Use UI inspection first; do not launch a second cluster just to demonstrate denial. If authorized, create one cluster, attach an isolated lab notebook and run a small test:

```python
spark.sql("SELECT current_user() AS executed_by, 1 AS health_check").show()
```

Capture policy name, selected runtime, access mode, autoscale bounds, effective principal and redacted result. Stop the cluster from Compute after testing; auto-termination is a backup safeguard, not a substitute for cleanup.

**Lifecycle:** changing policy rules does not necessarily update existing compute automatically. Review compliance and plan enforcement/restart; reducing the resource-count limit does not automatically terminate existing resources. Deleting a policy does not automatically terminate its governed clusters.

## 4. Exercise 6.B — access modes and resource ACLs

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

Create a separate design named `lab-finance-dev-job` using Job Compute family or custom rules: `cluster_type=job`, approved LTS and nodes, bounded workers, compatible UC access mode, required cost tags. Do not reuse the all-purpose policy or copy its idle-time rule blindly: job-created compute normally terminates after the job.

- In the lab use an isolated DEV runtime service principal, not the simulated PROD identity. Ensure it has the workspace assignment, needed policy access and narrowly scoped UC grants. If selecting it as Run as, the configuring user needs appropriate Service Principal User delegation.
- In Jobs & Pipelines, create a job with one notebook task and approved new job compute (or serverless in section 6). Choose the DEV principal in Run as; set a small timeout (e.g. 10 minutes) and no automatic retry for the simple exercise.
- Run once only if cost is approved. Use the health-check notebook, check the actual execution identity and run result, record the run ID, confirm job compute shuts down after completion. Do not create or update business data.
- In an enterprise, a deployment principal creates/updates the job, a runtime principal executes it, and platform admins manage policies and ACLs. Grant each separately; do not give the runtime identity broad admin rights.

## 6. Exercise 6.D — serverless notebooks, jobs and spend attribution

Serverless is not a classic cluster with an invisible VM selection form. Databricks manages infrastructure and scaling; the administrator governs supported features, data access, environment dependencies, outbound connectivity, workload controls and cost allocation.

1. Workspace settings > Compute > Serverless usage policies > Manage > Create (if available).
2. Create `lab-finance-dev-serverless`, limit availability to the lab workspace where supported, and set the same `bu`, `env` and `application` tags as section 3.
3. In the policy Permissions tab grant User to the authorized lab group or runtime principal, and Manager only to delegated administrators. Verify workspace bindings.
4. Open a notebook, choose Serverless in the compute selector, review Environment version and dependency configuration, select the correct usage policy if offered. A user with only one assigned policy may have it automatically applied to newly created supported resources; verify rather than assume.
5. Run the health-check code and record identity and query performance. For a serverless job, configure the corresponding environment and supported task; select the correct usage policy and approved run-as identity. Check timeout, network connectivity and run results.

**Usage policies are attribution tags, not a hard monetary cap or a general permission to use serverless.** Workspace users may have serverless notebook access by default; separate feature and workload controls apply. Budget alerts do not normally shut workloads down. Where approved and available, separately evaluate serverless compute rate limits for supported jobs/pipelines; these are workload scaling controls, not monthly spending limits. Do not enable preview features just for this lab.

Classic DBR lifecycle and serverless environment versions are separate. Benchmark supported dependencies/runtime upgrades and Photon-compatible workloads before changing production defaults.

## 7. Exercise 6.E — SQL warehouse administration

Use an existing disposable lab warehouse where possible; do not change a shared warehouse. If authorized, create `lab-finance-dev-sql` in SQL Warehouses, choose serverless if supported, the smallest appropriate available size, min 1/max 1 cluster for the initial test when configurable, and a short supported auto-stop. Use tags and verify estimated charges.

- Grant CAN USE to the finance analyst group, CAN MANAGE to authorized platform admins. CAN VIEW is the read-only monitoring option; CAN MONITOR also permits query execution. Do not reveal sensitive query history unnecessarily.
- Test `SELECT 1`, then the already-authorized gold query; compare policy, warehouse ACL, SQL entitlement and UC grants. Stop the lab warehouse after testing.
- A larger warehouse size helps resource-intensive individual queries; additional clusters primarily address concurrency. Review query profile and queue time before changing either.
- Pro/Classic warehouses require classic capacity and network validation. Serverless requires its own supported network access path. SQL warehouses have sizing/ACL/tagging controls separate from classic compute policies.

## 8. Exercise 6.F — cost monitoring, operations and troubleshooting

Read-only query for an authorized billing/reporting principal; system tables and tags must be available. Filter the result to the authorized workspace using its known ID when the account contains other workspaces. Usage may arrive after a delay and corrections can be signed. DBUs are usage units, not dollars.

```sql
SELECT usage_date,
       workspace_id,
       sku_name,
       coalesce(custom_tags['env'], 'unallocated') AS env,
       coalesce(custom_tags['application'], 'unallocated') AS application,
       SUM(usage_quantity) AS dbus
FROM system.billing.usage
WHERE usage_date >= date_sub(current_date(), 7)
  AND usage_unit = 'DBU'
  AND custom_tags['application'] = 'compute-lab'
GROUP BY 1, 2, 3, 4, 5
ORDER BY usage_date DESC, dbus DESC;
```

Inspect unmatched/untagged usage separately so missing cost allocation is not hidden. Join approved list-price data when estimating cost; reconcile actual invoices. Classic AWS EC2 or Azure VM, disk, network and storage charges must be considered separately from Databricks DBUs without double counting.

| Support ticket | First checks |
|---|---|
| Engineer cannot create compute | Workspace assignment, effective entitlements, policy CAN USE, compute type and quota |
| Cluster stuck pending or terminated | Events, node type availability, cloud vCPU/service quotas, subnet/IP headroom, bootstrap/network/DNS and IAM |
| Policy rejects settings | Effective JSON, fixed/allowlist/range rules, family inheritance, DBU and per-user limits |
| Cannot attach notebook | Cluster state, ACL, Standard/Dedicated assignment, workspace access |
| Library installation fails | Runtime compatibility, policy-controlled libraries, approved package egress and allowlists |
| SQL warehouse query fails | SQL access, CAN USE, warehouse state, network path, UC privileges |
| Job runs as wrong identity or fails | Run as, service principal assignment/delegation, job permissions, policy and UC grants |
| Serverless cannot reach data source | Supported network path/endpoint rules, egress controls and data credential; classic spoke routes do not govern serverless |
| Unexpected cost spike | Tags, billing usage, cluster idle time, job retries, warehouse queue/scale and query history; coordinate before changing resources |

**Cloud comparison:** classic AWS uses AWS instance types, VPC connectivity and AWS IAM where needed; classic Azure uses Azure VM SKUs, VNet connectivity, NSGs/UDRs/Firewall and Azure identities where applicable. Govern UC data separately via credentials/external locations. Serverless private connectivity requires the applicable network connectivity configuration or supported endpoint/egress controls for the cloud; do not assume a classic private link or VNet/VPC configuration is inherited.

## 9. Acceptance evidence and cleanup

| Evidence | Status |
|---|---|
| Available compute types, policies, entitlement paths and cost constraints | Pending |
| Classic policy definition saved, bounded settings confirmed | Pending / NOT RUN if classic unavailable |
| Non-admin engineer policy creation/denial and ACL checks | Pending |
| Standard identity and UC tests, where prerequisites met | Pending |
| Job run-as and termination evidence | Pending |
| Serverless usage policy and workload attribution | Pending |
| SQL warehouse authorization, size and auto-stop | Pending |
| Billing/monitoring evidence and cleanup | Pending |

For each executed check record timestamp, test persona (generic label), expected/observed result, screenshot or redacted run ID, PASS/FAIL/NOT RUN. Never commit account IDs, actual group identifiers, token values, network ranges or sensitive query text.

Stop lab clusters/warehouses, cancel only lab jobs if needed, remove lab-only ACLs/policies when no longer required after checking dependencies, and confirm no unexpected running compute. Do not remove existing non-lab resources or simulated finance catalogs. Verify delayed billing later.

## 10. Architect interview checkpoint

1. Why does granting CAN USE on a compute policy not grant SELECT on a table?
2. Why is removing Unrestricted cluster creation insufficient by itself to control all compute?
3. When would you select Dedicated rather than Standard access mode?
4. How do policy limits, auto-termination, serverless usage tags and budget alerts differ?
5. How do you isolate deployment identity from job execution?
6. How do you diagnose slow SQL: increase warehouse size or maximum clusters?
7. How do you validate networking differently for classic and serverless?
8. A policy is updated while clusters are running: what must you check before enforcing compliance?

Next: [client connectivity and integration support](databricks-client-connectivity-runbook.md), then automation and operational acceptance in the [implementation walkthrough](enterprise-platform-implementation-walkthrough.md#lab-7--automation-and-operational-acceptance).

## Official references

- AWS: [Classic compute policies](https://docs.databricks.com/aws/en/admin/clusters/policies/) · [Policy definition reference](https://docs.databricks.com/aws/en/admin/clusters/policy-definition) · [Standard access mode](https://docs.databricks.com/aws/en/compute/standard-overview) · [Classic compute](https://docs.databricks.com/aws/en/compute/use-compute/) · [Resource ACLs](https://docs.databricks.com/aws/en/security/auth/access-control/).
- AWS: [Serverless notebook compute](https://docs.databricks.com/aws/en/compute/serverless/notebooks) · [Serverless jobs](https://docs.databricks.com/aws/en/jobs/run-serverless-jobs) · [Serverless usage policies](https://docs.databricks.com/aws/en/admin/usage/budget-policies) · [SQL warehouse creation](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) · [Compute system tables](https://docs.databricks.com/aws/en/admin/system-tables/compute).
- Azure: [Classic compute policies](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policies) · [Policy definition](https://learn.microsoft.com/en-us/azure/databricks/admin/clusters/policy-definition) · [Runtime releases](https://learn.microsoft.com/en-us/azure/databricks/release-notes/runtime/releases) · [Serverless usage policies](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/budget-policies) · [SQL warehouse options](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create-sql-warehouse) · [Cost system tables](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables).

Review current product availability and UI labels in the lab before execution.
