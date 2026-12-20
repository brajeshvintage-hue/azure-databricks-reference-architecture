# 07 · Observability, security operations, reliability and cost management

![07 · Observability, security operations, reliability and cost management](../diagrams/07-operations.png)

[Vector SVG](../diagrams/07-operations.svg) · [Editable Draw.io](../diagrams/07-operations.drawio) · [All 12 architecture views](../README.md#12-architecture-views)

## 1. Purpose and architecture decision

Operating the platform is a first-class architecture concern. Instrument the network, data services and Databricks workloads independently, then correlate evidence by time and identifiers. A pipeline producing correct output once does not demonstrate availability, security, recoverability or cost control.

## 2. Read the telemetry boundaries

| Diagram component | Evidence / responsibility |
|---|---|
| Azure Firewall | Resource logs for matching network/application decisions and connectivity failures, where enabled. |
| NSGs / route tables | Effective rules and routes; supported flow telemetry as configured. Routes themselves are configuration, not packet logs. |
| Private DNS Resolver | Resolution/reachability checks and supported metrics/logs; verify available signals, don't assume every query is logged. |
| ExpressRoute gateway/circuit | Connection status, BGP/session health, throughput and redundancy metrics where available. |
| Databricks workspace | Cluster/job/task events and supported Azure diagnostic categories; network/compute mode context. |
| ADLS Gen2 | Storage requests, error codes and capacity/latency; verify service-specific diagnostic scope. |
| Databricks system tables | Governed account/workload audit, billing, lineage and jobs/compute telemetry when available. They remain in Databricks, not automatically in Log Analytics. |
| Azure Monitor / Log Analytics | Metrics, subscription activity log and selected resource diagnostics, centralized according to approved retention/access design. |
| Alert rules / cost management | Detect SLO, security and budget deviations; route to owner. Azure budgets are notification controls, not hard spend caps. |

Thin connectors show telemetry/configuration association. Azure Monitor and UC system tables are complementary: consult both rather than assuming one contains every signal.

## 3. Telemetry plan and operating controls

| Signal | Collection plan | Example alert / action |
|---|---|---|
| ARM changes | Subscription activity log, export to approved workspace for extended retention | Unexpected role assignment, public-access change, endpoint deletion → security/owner review. |
| Network | Firewall/resource diagnostics and representative effective routes | Sudden denies or ER session degradation → connectivity team; confirm baseline. |
| Storage | Enable supported service request logs and metrics | Sustained authorization failures, elevated latency/throttling or capacity threshold → storage/data owner. |
| Workspace | Supported diagnostic settings plus job/run/compute telemetry | Repeated failed tasks, cluster provisioning or scaling errors → data/platform team. |
| UC audit and lineage | System tables, scoped audit access and retention | Unexpected grant/location changes, anomalous access → data governance/security. |
| Cost | Azure Cost Management tags/budgets plus Databricks billing system tables | Unexpected daily or per-workload spend → investigate DBUs, Azure VMs, serverless/networking and storage. |

Activity logs cover management events; resource logs require per-resource configuration, where supported. Log categories, retention and schemas vary by service/region. Resource diagnostic exports require authorization and network compatibility, and data can arrive with delay. Configure alerts/action groups, approved retention, access reviews and data classification. Avoid exporting raw sensitive system-table records unnecessarily or logging credentials. Track service-level indicators such as job success, data freshness, processing latency and recovery objectives.

## 4. Incident playbook — diagnose in layers

| Symptom | Diagnostic sequence and evidence |
|---|---|
| Classic cluster cannot start | Verify workspace state, addresses in both delegated subnets, required NSG rules/UDRs, SCC control-plane dependencies, back-end PE/DNS if configured. Compare cluster error and network logs. |
| Browser login fails | Validate workspace UI/API and regional browser-auth DNS/PE; then CA/SSO and account/workspace assignment. Compare API test versus browser redirect. |
| Oracle JDBC timeout | Test DNS, effective route to source, subnet NSG, firewall allow/deny, ER and enterprise return route. Validate listener/TLS only after connectivity. |
| ADLS timeout | Confirm DNS returns the correct DFS/Blob private IP, endpoint approved, TLS reachable, effective route and intended network path. |
| ADLS 403 | Inspect service error code, identity and token context, Azure roles, ACLs and storage network restrictions. Distinguish from a TCP failure. |
| UC permission denied | Confirm job run-as, account groups, metastore, workspace-catalog binding, grants, credential and external location. Check compatible compute mode separately. |
| Serverless cannot reach ADLS | Confirm NCC regional workspace attachment, endpoint rule established/approved, correct subresources and network policy. Classic customer-subnet rules are not the direct path. |
| Unexpected cost | Compare billing usage, tags, idle/oversized compute, repeated jobs, log retention, gateway/firewall/PE costs, and network egress. |

Use UTC time, workspace/run IDs, request correlation ID where present, sanitized source/destination category and a change reference. Establish incident owner, escalation, mitigation and verification; never include company IPs, credentials or unredacted data in a public portfolio.

## 5. Release and recovery acceptance

Enable diagnostic settings and validate that expected logs arrive; prove action group delivery in a controlled test; inspect access rights to logs. Define SLOs, alert thresholds, response procedures, cost owners, runbook rotation and recovery expectations. Test recovery of storage and workspace/job configuration according to service-specific capabilities; do not assume restoring workspace configuration restores data or metastore permissions. Define safe retry/idempotency for ingestion and coordinate source-side recovery. Execute positive and negative access tests after changes.

Proposed checks and metrics are not observed production results. See [operational runbook notes](../docs/07-operations.md) and [validation status](../docs/validation.md).

## 6. Interview explanation

"I troubleshoot by layers: identity, DNS, route selection, NSG/firewall, private endpoint, storage authorization and Unity Catalog. I use Azure Monitor for infrastructure signals and Databricks' governed operational system tables for workload/audit/billing. Together they establish what changed, why a job failed, whether security controls worked and whether cost deviated."

## Official references

- [Azure Monitor diagnostic settings](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/diagnostic-settings)
- [Azure Activity Log](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/activity-log)
- [Databricks system tables reference](https://learn.microsoft.com/en-us/azure/databricks/administration-guide/system-tables/)
- [Databricks operational excellence](https://learn.microsoft.com/en-us/azure/databricks/lakehouse-architecture/operational-excellence/best-practices)
- [Databricks cost monitoring](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/cost-monitoring/)
