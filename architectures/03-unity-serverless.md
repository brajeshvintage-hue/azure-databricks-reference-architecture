# 04C · Serverless compute — Unity Catalog

![UC serverless networking and credentials](../diagrams/04c-uc-serverless.svg)

[PNG](../diagrams/04c-uc-serverless.png) · [Editable Draw.io](../diagrams/04c-uc-serverless.drawio)

## Design decisions and flow

- Serverless compute for supported SQL warehouses, notebooks, jobs and pipelines runs in Databricks-managed infrastructure, not in your VNet-injected classic subnets. Customer NSGs/UDRs do not directly govern that compute. Inbound workspace access is a separate concern.
- UC governance and a supported storage credential (managed identity via Access Connector is preferred; review SPN restrictions for selected serverless workload) still authorize storage access. Vending temporary scoped credentials is independent of the network path.
- An account-level, regional Network Connectivity Configuration (NCC) associated with the workspace configures supported serverless networking. For private egress to ADLS, add appropriate private endpoint rules (DFS and Blob when required), approve the connection on the target and allow provisioning to complete. These are not the same customer-VNet private endpoints as classic. Follow current region, workspace SKU, compute and resource type requirements.
- Configure supported serverless network policies to limit egress destinations. Do not assume customer Azure Firewall is in the serverless path or that arbitrary on-premises connectivity via ExpressRoute works. Review documented supported private connectivity for non-storage resources and restrictions; classic may remain appropriate for hybrid requirements.

### Portal/lab

1. Databricks account console → Cloud resources / Network connectivity configurations → create NCC in workspace region; attach workspace.
2. Create private endpoint rules for target storage resource IDs and subresources required. Azure storage Networking → Private endpoint connections → approve pending connection. Wait for ready/established status.
3. Configure UC credential and external location, grants or managed storage. Choose an eligible serverless workload.
4. Configure egress policy supported for the account/workspace; test blocked destinations and approved paths. Verify serverless storage firewall configuration following product guidance before disabling public paths.

### Validation and limitations

Inspect NCC attachment, endpoint status, storage endpoint approval, supported region/features and effective egress policy. Run a small non-sensitive test only in a sanctioned lab; verify UC allow/deny tests and audit records. Compare serverless cost/latency and classic hybrid requirements. A customer's front-end workspace private link does not imply serverless storage private egress. No serverless resources have been created here.

## Official references

- [Serverless private connectivity](https://learn.microsoft.com/azure/databricks/security/network/serverless-network-security/serverless-private-link)
- [Serverless network policies](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/network-policies)
- [Azure cloud storage setup](https://learn.microsoft.com/en-us/azure/databricks/getting-started/starter-journey/access-your-data/cloud-object-storage/azure)
- [UC storage credentials](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/storage-credentials)

For eligible hybrid connectivity, evaluate [private connectivity to an internal VNet via supported Private Link service design](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/pl-to-internal-network), including quotas and pricing.
