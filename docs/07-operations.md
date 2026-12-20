# Operations
Collect Azure Activity Log, resource diagnostic categories, firewall logs, storage access logs and Databricks audit/job/billing system tables where available. Route supported diagnostics to Log Analytics; restrict access and set retention. Alert on failed jobs, repeated authorization failures, firewall denies, subnet capacity and budget thresholds. Use correlation IDs and UTC timestamps.

Troubleshooting order: identity/token → DNS → route → NSG/firewall → endpoint approval → storage authorization → UC grants → runtime. For cluster launch failures check capacity, delegation, required outbound dependencies and policy. For serverless check NCC attachment, endpoint state and egress policy rather than customer UDRs.

Cost model: classic DBUs + VM/disk + network; serverless billed usage + networking; shared firewall, ExpressRoute, endpoints, DNS and log ingestion. Tag by environment and owner; budgets are alerts, not spending caps. Define workload SLO, recovery objectives, incident ownership and restore tests. No live tests.

[Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/) · [Databricks docs](https://learn.microsoft.com/en-us/azure/databricks/) · [Cost Management](https://learn.microsoft.com/en-us/azure/cost-management-billing/)
