# Governance
Azure Policy governs ARM resource configuration; UC governs data access and lineage; Purview provides discovery/classification and supported lineage integrations, not replacement for UC enforcement. Use management group initiatives for allowed regions, diagnostics, public access and tags. Start audit, remediate, then deny with tested exceptions for managed resources.

Separate DEV/QA/PROD workspaces, storage, identities and state; use catalog workspace bindings where supported. Grant production deployment identity only required deployment permissions, not broad data access. Use synthetic test data and group-based UC grants. Configure Purview scanning with supported connector, credentials and network reachability; validate scan scope and lineage coverage.

Evidence: policy compliance, exemption expiry, UC grants, negative tests, audit logs, catalog scan results. No live validation.

[Azure Policy](https://learn.microsoft.com/en-us/azure/governance/policy/) · [Purview](https://learn.microsoft.com/en-us/purview/) · [Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/)
