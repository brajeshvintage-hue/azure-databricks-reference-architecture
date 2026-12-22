# 07 · Operations and platform reliability

For the full V3 diagram walkthrough, see the [dedicated architecture chapter](../architectures/07-operations.md).

![Monitoring and operational readiness](../diagrams/07-operations.svg)

## Observability and security

| Signal | Collection / use |
|---|---|
| Azure activity log | ARM changes, resource and RBAC modifications |
| Azure diagnostic settings | Supported resource logs/metrics sent to Log Analytics or approved archival destination; verify categories, retention and cost |
| Firewall logs | Allow/deny, network and application rules; correlate source and time |
| Databricks system tables (as available) | Audit, billing usage, job and compute telemetry; UC permissions required |
| Workload telemetry | Job run state, failed tasks, cluster lifecycle, Spark metrics; alert on SLO breach |
| Cost | Azure budgets and cost analysis, tagging, Databricks billing usage by workload; compare DBUs, classic VMs, storage, networking and serverless charges |

Avoid logging secrets, unmasked sensitive data or tokens. Enable approved audit/retention, access reviews, workload identity rotation controls and security posture monitoring. Document owners, escalation and rollback. Costs include Private Link, firewall, gateways, logs, NAT and storage; use auto-termination where suitable, cluster policies, workload sizing and serverless budgets/usage controls as supported. Budgets generally notify; they are not spending caps.

## Troubleshooting playbook

| Symptom | First checks | Isolation test |
|---|---|---|
| Cluster cannot start / scale | Paired subnet capacity, delegation, workspace dependencies, NSG/UDR, SCC outbound | Effective routes/rules, platform errors; verify enough addresses in both subnets |
| Workspace SSO fails | Workspace and browser-auth DNS/PE, private link status, Entra Conditional Access | Resolve both names on corporate network; separate browser redirect from API path |
| ADLS timeout | DNS returns intended IP, PE approved, TCP 443, UDR/NSG/firewall | Compare DNS and connectivity from runtime; verify both Blob/DFS paths |
| ADLS 403 | Token/identity, RBAC/ACL and storage network authorization | Distinguish storage service response/error code; test allowed path and denied identity |
| UC permission denied | Metastore, workspace binding, grants, external location/credential, compute mode | Test SELECT with explicit grants then negative test |
| JDBC timeout | DNS, advertised prefix, NSG TCP 1521, firewall logs, symmetric return, listener | Confirm TCP reachability before asking database team to check login |
| Serverless timeout | NCC attachment, region, PE approval/status, egress policy | Confirm supported target/subresource; don't inspect customer compute NSG |
| Unexpected cost | Billing system tables, tags, job duration, idle compute, cross-region network | Correlate daily usage and cost; tune before scaling |

## Portal/lab

Azure Monitor → Diagnostic settings and Alerts → select supported log categories and action group; Log Analytics → query by resource/time. Databricks SQL → system tables → query billing usage and audit logs as permitted. Azure Cost Management → Budgets and Cost analysis; set tag/accountability policy. Establish nonproduction test, incident owner, maintenance and recovery exercise; do not assume workspace or catalog recovery is identical to storage backup.

## Monitoring implementation: official portal walkthroughs

Use the following platform-engineering sequence. Each linked page is vendor documentation; several include actual portal screenshots. This is a reference configuration, not a record of a deployed environment.

### 1. Azure Monitor and network monitoring

| Step | Portal configuration | Official implementation guide |
|---|---|---|
| 1 | Log Analytics workspaces > Create; choose the approved subscription, region, retention, access and network design. | [Create Log Analytics workspace](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/quick-create-workspace) |
| 2 | Resource > Monitoring > Diagnostic settings > Add diagnostic setting; select supported logs and metrics and approved destination. Configure each required resource separately. | [Diagnostic settings](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/diagnostic-settings) |
| 3 | Azure Databricks workspace > Monitoring > Diagnostic settings; enable approved workspace-level categories, verify Premium requirements and restrict exported audit data. | [Databricks diagnostic log delivery](https://learn.microsoft.com/en-us/azure/databricks/admin/account-settings/audit-log-delivery) |
| 4 | Azure Firewall > Monitoring > Diagnostic settings; enable approved structured logs; inspect network/application rules and DNS proxy events where configured. | [Firewall monitoring](https://learn.microsoft.com/en-us/azure/firewall/monitor-firewall) · [Network rule log schema](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/AZFWNetworkRule) |
| 5 | Network Watcher > Flow logs; configure VNet flow logs for supported networks and approved storage. Use effective routes/rules and connection troubleshooting independently. | [VNet flow logs](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-overview) · [NSG troubleshooting](https://learn.microsoft.com/en-us/troubleshoot/azure/virtual-network/virtual-network-troubleshoot-nsg-blocking-traffic) |
| 6 | ExpressRoute circuit > Metrics; review BGP availability, traffic and circuit health. Use Connection Monitor where supported. | [ExpressRoute monitoring](https://learn.microsoft.com/en-us/azure/expressroute/monitor-expressroute) · [Connection Monitor](https://learn.microsoft.com/en-us/azure/expressroute/how-to-configure-connection-monitor) |
| 7 | ADLS Gen2 storage > Monitoring > Diagnostic settings; select Blob service logs and relevant metrics, then test request errors and latency. | [Blob storage monitoring](https://learn.microsoft.com/en-us/azure/storage/blobs/monitor-blob-storage) |
| 8 | ADF > Monitoring > Diagnostic settings; choose resource-specific tables where supported. In ADF Studio > Monitor inspect pipeline, activity, trigger and integration runtime health. | [ADF diagnostics](https://learn.microsoft.com/en-us/azure/data-factory/monitor-configure-diagnostics) · [ADF visual monitoring and alerts](https://learn.microsoft.com/en-us/azure/data-factory/monitor-visually) |
| 9 | Azure Monitor > Alerts > Create alert rule; choose scope, signal, condition, severity and action group; test notification delivery. | [Log alert and action group tutorial](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/tutorial-log-alert) · [Activity log and service health alerts](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/alerts-activity-log) |

Do not create new legacy NSG flow logs; Microsoft stopped new creation after June 30, 2025. Use VNet flow logs where supported. Diagnostic settings are not themselves firewall or NSG rules, and network telemetry is not a substitute for testing the actual runtime path.

### 2. Databricks operational monitoring

| Area | Navigation / evidence | Official guide |
|---|---|---|
| Jobs and tasks | Jobs & Pipelines > job > Runs > select run and failed task; inspect duration, error and retries. | [Monitor Lakeflow Jobs](https://learn.microsoft.com/en-us/azure/databricks/jobs/monitor) |
| Job alerts | Job configuration > notifications; configure failure and duration thresholds with approved recipients/destinations. | [Job notifications](https://learn.microsoft.com/en-us/azure/databricks/jobs/notifications) |
| Classic all-purpose and job compute | Compute > resource > Metrics; review CPU, memory, Spark metrics and node outliers. Inspect event logs and Spark UI. | [Compute metrics](https://learn.microsoft.com/en-us/azure/databricks/compute/cluster-metrics) · [Classic compute management](https://learn.microsoft.com/en-us/azure/databricks/compute/clusters-manage) |
| Serverless compute | Use job task details and query history or query profile for supported workloads; do not expect customer-VM metrics. | [Serverless jobs monitoring](https://learn.microsoft.com/en-us/azure/databricks/jobs/run-serverless-jobs) · [Query history](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/query-history) |
| SQL warehouses | SQL Warehouses > select warehouse > Monitoring; inspect running/queued queries, cluster count and performance. | [Monitor SQL warehouses](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/monitor) |
| Governance and security | Governed access to audit and relevant lineage events; account-level visibility is not equivalent to a single workspace role. | [Audit log system table](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/audit-logs) |
| Historical utilization and cost | Use Databricks system tables with scoped grants, and Azure cost analysis separately. | [System tables](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/) · [Monitor Databricks costs](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables) · [Azure budgets](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets) |

### 3. Operational query and alert inventory

| Signal | Table / evidence | Example alert (illustrative; agree thresholds with service owner) |
|---|---|---|
| ADF failed activity | ADFActivityRun (resource-specific mode) | Unexpected failed production activity |
| Storage requests | StorageBlobLogs (where diagnostic settings deliver them) | Sustained unexpected 403/5xx errors |
| Firewall deny | AZFWNetworkRule (structured log mode) | Spike in denies to an approved dependency |
| Databricks failed jobs | system.lakeflow.job_run_timeline | Terminal failed run; deduplicate by workspace/job/run |
| Classic compute utilization | system.compute.node_timeline | Sustained CPU/memory saturation or idle capacity |
| SQL/serverless performance | system.query.history | Slow query or queue time above workload SLO |
| Security changes | system.access.audit | Unapproved privilege or administrative change |
| Databricks usage | system.billing.usage | Usage exceeds workload baseline |
| Data freshness and quality | Application-specific instrumentation or pipeline events | Freshness or quality threshold breached |

Sources: [Jobs table schema](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/jobs), [compute table schema](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/compute), [system table availability](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/). System table visibility, retention and delivery latency vary; multi-hour job runs produce multiple timeline records, so count distinct runs rather than rows. Use native job notifications for timely failures. Databricks system tables are not automatically delivered to Log Analytics.

Sample KQL (run in the approved Log Analytics workspace after enabling corresponding diagnostic categories):

```kusto
AZFWNetworkRule
| where TimeGenerated > ago(1h)
| where Action == "Deny"
| summarize Denies=count() by bin(TimeGenerated, 10m)
```

Sample SQL (run using authorized Databricks SQL compute):

```sql
SELECT usage_date, sku_name, usage_unit, SUM(usage_quantity) AS usage
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 7 DAYS
GROUP BY usage_date, sku_name, usage_unit
ORDER BY usage_date DESC;
```

This SQL measures usage in the reported unit, not invoice currency. For chargeback, use documented price joins and attribution, validate adjustments, and reconcile Azure infrastructure charges separately.

### 4. Monitoring readiness checklist

- [ ] Required diagnostic categories enabled and data arrival confirmed.
- [ ] Restricted Log Analytics and Unity Catalog access tested for platform support, security and FinOps personas.
- [ ] Controlled nonproduction job failure and Azure alert notification tested.
- [ ] Recovery runbook, escalation contacts, severity and expected response time agreed.
- [ ] Data freshness/quality SLOs and cost ownership assigned.
- [ ] Sensitive log fields protected; no secrets, raw customer records or production identifiers in public examples.
- [ ] Retention, ingestion cost, alert noise and telemetry delays reviewed.


## Validation and limitations

Validate log arrival and retention, alert delivery and access controls, negative network/auth tests and cost allocation. Use firewall/NSG effective data and diagnostics rather than relying on a diagram. System tables availability and retention vary; check current documents. Nothing in this repository was deployed; all checks are proposed lab/runbook tasks unless documented in validation status.

## Official references

- [Databricks system tables](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables)
- [Databricks usage management](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/)
- [Cost monitoring](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/cost-monitoring/)
- [Azure Monitor diagnostic settings](https://learn.microsoft.com/azure/azure-monitor/essentials/diagnostic-settings)

Record UTC timestamps and correlation IDs; define recovery objectives and restore tests per service. Monitor repeated authorization failures, firewall denies and IP exhaustion where observable. Query storage access logs when supported.
