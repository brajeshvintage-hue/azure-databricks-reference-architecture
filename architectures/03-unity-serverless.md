# Serverless compute with Unity Catalog
Serverless runs in Databricks-managed networking, not customer host/container subnets. Customer UDRs and NSGs do not control its outbound traffic. Use account-level regional NCC attached to eligible workspace; create private endpoint rules for target Azure resources, approve requests on target resource, wait for establishment. For ADLS consider both blob and dfs subresources according to workload. Configure serverless egress policy separately; confirm supported features, region, quotas and pricing.

Use UC storage credential and external location as in classic architecture. NCC provides connectivity, not authorization. Inbound workspace Private Link is independent. For hybrid resources use supported private connectivity pattern, such as Private Link service behind load balancer where appropriate; do not assume ExpressRoute is directly reachable from serverless.

Validate endpoint approval and established status, supported workload access, denied unauthorized destinations and UC permissions. Compare network charges and workload cost against classic. No live tests.

[Serverless private connectivity](https://learn.microsoft.com/azure/databricks/security/network/serverless-network-security/serverless-private-link) · [Private connectivity to VNet](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/pl-to-internal-network)
