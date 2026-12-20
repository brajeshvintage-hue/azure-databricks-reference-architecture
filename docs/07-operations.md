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

## Validation and limitations

Validate log arrival and retention, alert delivery and access controls, negative network/auth tests and cost allocation. Use firewall/NSG effective data and diagnostics rather than relying on a diagram. System tables availability and retention vary; check current documents. Nothing in this repository was deployed; all checks are proposed lab/runbook tasks unless documented in validation status.

## Official references

- [Databricks system tables](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/system-tables)
- [Databricks usage management](https://learn.microsoft.com/en-us/azure/databricks/admin/usage/)
- [Cost monitoring](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/cost-monitoring/)
- [Azure Monitor diagnostic settings](https://learn.microsoft.com/azure/azure-monitor/essentials/diagnostic-settings)

Record UTC timestamps and correlation IDs; define recovery objectives and restore tests per service. Monitor repeated authorization failures, firewall denies and IP exhaustion where observable. Query storage access logs when supported.
