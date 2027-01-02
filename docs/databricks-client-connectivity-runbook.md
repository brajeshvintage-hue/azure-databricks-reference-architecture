# Databricks client connectivity and integration support

Platform engineering runbook — reference implementation for DEV, QA and PROD. Examples use generic placeholders; validate prerequisites and permissions in the target environment. No real workspace identifiers or credentials are included.

[Implementation walkthrough](enterprise-platform-implementation-walkthrough.md) · [Network paths](../architectures/02-network-paths.md) · [Identity](../architectures/03-identity.md) · [Serverless/NCC](../architectures/03-unity-serverless.md) · [Operations](../architectures/07-operations.md)


## 0. Study first — client connectivity concepts

| Component / setting | Meaning | What to inspect |
|---|---|---|
| Server hostname | Workspace service endpoint | Warehouse Connection details |
| HTTP path | Identifies target warehouse or supported compute route | Copy exactly from Connection details, not guessed from workspace URL |
| JDBC / ODBC | SQL driver interfaces | Supported Databricks driver, connector and TLS |
| SQL Statement Execution API / SDK | Programmatic execution and orchestration | Workspace URL, appropriate API, warehouse and identity |
| OAuth U2M | Interactive user authentication | User identity and approved consent |
| OAuth M2M | Service principal authentication | Scoped workload identity, approved credential/federation mechanism |
| Workspace assignment / SQL access | Workspace authorization and entitlement where required | Intended account group and effective access |
| Warehouse permission | Authorization to use/manage SQL compute | CAN USE vs CAN VIEW, CAN MONITOR and CAN MANAGE |
| Unity Catalog privileges | Data permissions independent of warehouse ACL | USE CATALOG, USE SCHEMA, SELECT as applicable |
| Private endpoint, DNS, route and firewall | Client ingress path to workspace and separate egress path to data | Test from actual client/gateway or compute origin |
| CloudFetch / result retrieval | Additional result-delivery connectivity requirements | Approved storage/service endpoint access where applicable |
| Power BI Import / DirectQuery | Imported refresh vs query-time data access | Desktop user, service refresh or DirectQuery SSO identity; gateway if required |
| Job invocation | Trigger a Databricks workload, not direct data query | Job permission, run-as identity and job telemetry |

**Study case:** Power BI refresh fails. Identify where it runs (Desktop or Service), which identity actually executes the query, how hostname resolves, whether the gateway can reach the endpoint, what warehouse is targeted and whether UC authorizes the requested asset. Separate DNS/transport, authentication, workspace and warehouse authorization, UC access, query execution and result retrieval. A successful login alone does not prove all seven. Capture only redacted evidence and review the actual connector-specific options using the official references later in this runbook.


## 1. Enterprise architecture — inbound client connectivity

```mermaid
flowchart LR
  subgraph CLIENT["Consumer and application layer"]
    BI["Power BI Service / Tableau Server"]
    PC["Desktop BI / SQL client"]
    APP["Python / Java / dbt / REST app"]
    ADF["ADF / CI orchestration"]
  end
  subgraph HUB["Connectivity subscription — hub network"]
    GW["Approved VNet or self-hosted data gateway"]
    DNS["Private DNS resolver"]
    PE["Workspace inbound Private Link"]
  end
  subgraph CP["Databricks control plane"]
    API["Workspace SQL / REST endpoints"]
    UC["Unity Catalog authorization"]
    JOB["Jobs orchestration"]
  end
  ENTRA["Microsoft Entra ID / OAuth"]
  BI --> GW
  GW -->|HTTPS 443| PE
  PC -->|Corporate private network| PE
  APP -->|HTTPS 443| PE
  ADF -->|Approved API network path| PE
  GW -. DNS lookup .-> DNS
  DNS -. Private DNS .-> PE
  PE --> API
  ENTRA -. Authentication .-> API
  API --> UC
  API --> JOB
  API --> SQL["SQL warehouse"]
  JOB --> COMPUTE["Job compute"]
  UC -. Data authorization .-> SQL
  UC -. Data authorization .-> COMPUTE
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef databricks fill:#fff0eb,stroke:#ff3621,color:#702218
  class GW,DNS,PE,ENTRA azure
  class API,UC,JOB,SQL,COMPUTE databricks
```

The diagram represents a private enterprise target. ADF and third-party SaaS clients require a separately verified supported network path; a Power BI gateway is not a universal proxy for all applications. For approved public workspaces, clients may connect directly over TLS subject to ingress restrictions. Private DNS location and gateway subnet are network-team design choices.

## 2. Serverless vs Pro SQL — data access paths

```mermaid
flowchart TB
  CLIENT["Power BI / Tableau / Python / JDBC / ODBC"]
  FRONT["Workspace hostname + HTTP path; inbound Private Link if required"]
  FRONT --> ROUTE["Databricks routes to warehouse ID"]
  CLIENT -->|TLS 443| FRONT
  subgraph DBX["Databricks-managed serverless compute plane"]
    S["Serverless SQL warehouse"]
    NCC["Regional NCC / approved serverless private endpoint"]
    S --> NCC
  end
  subgraph SPOKE["Business unit Azure subscription — spoke VNet"]
    P["Pro SQL warehouse — classic compute"]
    NSG["Host/container subnets + NSG and routing"]
    LPE["ADLS dfs/blob private endpoints"]
    P --> NSG --> LPE
  end
  ROUTE --> S
  ROUTE --> P
  UC["Unity Catalog: grants, ABAC, storage credential"]
  UC -. Authorizes .-> S
  UC -. Authorizes .-> P
  MI["Access Connector managed identity"]
  UC -. Uses .-> MI
  NCC --> DATA["ADLS Gen2 business data / Gold consumption"]
  LPE --> DATA
  MI -. Azure storage RBAC .-> DATA
  classDef azure fill:#e6f2ff,stroke:#0078d4,color:#17365d
  classDef dbx fill:#fff0eb,stroke:#ff3621,color:#702218
  class NSG,LPE,MI,DATA azure
  class S,NCC,P,ROUTE,UC dbx
```

- Both warehouse types require the same kinds of client connection settings, but each warehouse has its own HTTP path. Power BI does not target the underlying node IPs.
- Default to Serverless for BI when supported and approved. Choose Pro for classic networking requirements, unavailable serverless features or validated workload needs. Pro consumes capacity in the customer Azure subscription; Serverless does not consume the classic host/container subnet addresses.
- NCC governs serverless outbound access to resources; it does not create a Power BI inbound connection. Classic egress follows the spoke network design.
- The Access Connector authorizes storage operations via the Unity Catalog storage credential; it is not a client login or a gateway.
- Warehouse auto-stop, scaling limits, query performance and billing attribution remain separate from authorization.

## 3. Connection request intake

Capture the following in the service request before making changes. Do not ask requesters to send credentials in a ticket or chat.

| Field | Example / decision |
|---|---|
| Requester, app owner, support owner | Approved business or engineering team |
| Environment and business unit | DEV / QA / PROD, domain name |
| Integration direction | Client to Databricks / Databricks to external data / job invocation |
| Client and version | Power BI Desktop/Service, Tableau, Python SDK, dbt, JDBC/ODBC driver |
| Execution location | Corporate host, approved VNet, gateway, SaaS, CI runner |
| Use case and volume | BI DirectQuery, scheduled refresh, transformation, application query, concurrency/SLA |
| Required objects and operations | Catalog, schema, table/view, read/write, classification |
| Identity | Entra group for human access; dedicated application principal for unattended use |
| Network requirements | Private DNS, inbound endpoint, gateway, outbound storage/result access, proxy |
| Compute | Existing approved warehouse, new Serverless/Pro warehouse, or job |
| Security approval / expiry | Owner approval, access review and revocation date where applicable |
| Cost attribution | BU, environment, application and cost center |

## 4. Supported request types and client settings

| Request | Databricks target | What to provide | Preferred identity / extra checks |
|---|---|---|---|
| Power BI Desktop | SQL warehouse | Server hostname, HTTP path, catalog/schema, Import or DirectQuery | Entra OAuth; grant approved group CAN USE and UC reads |
| Power BI Service | SQL warehouse | Same settings plus gateway/cloud connection mapping and refresh schedule | DirectQuery SSO for viewer-level enforcement where supported; application identity for unattended refresh |
| Tableau Desktop/Server | SQL warehouse | Hostname, HTTP path, approved connector/driver | OAuth user for desktop, approved supported service identity for server; verify live vs extract identity |
| Python SQL application | SQL warehouse | Hostname, HTTP path, connector package/version | Databricks OAuth M2M for automation; U2M for interactive sessions |
| Java / JDBC / DBeaver | SQL warehouse | Hostname, port 443, HTTP path, generated JDBC URL; supported driver version | OAuth M2M or U2M depending on client; configure driver properties per version |
| Excel or other ODBC client | SQL warehouse | Driver, DSN or DSN-less configuration, host, 443, HTTP path, TLS | Supported OAuth flow; avoid deprecated drivers and shared PATs |
| dbt Core / hosted dbt | SQL warehouse or supported compute | Host, HTTP path, catalog, schema, approved target profile | OAuth/approved service identity; write privileges only on approved target schemas |
| SQL Statement Execution REST API | SQL warehouse | Workspace base URL, warehouse ID, catalog/schema, SQL API endpoint | OAuth bearer token, SQL entitlement, CAN USE, UC permissions |
| ADF notebook / job orchestration | Jobs or supported cluster | Workspace URL, linked service, notebook path or job ID, compute policy | Approved managed identity or supported service principal; job permissions, run-as identity and UC rights |
| Databricks → Oracle / Snowflake / Synapse | Source system rather than Databricks warehouse | Source host, port, database, federation or JDBC connection, outbound route | Source-approved identity; UC connection/foreign catalog as applicable |
| Databricks → ADLS Gen2 | UC external location / managed table | ABFSS path, storage credential and external location | Access Connector identity, Azure storage RBAC, classic PE or NCC path |

Use [SQL connectors and drivers](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/index-sql) for current connector-specific capabilities. dbt and other hosted clients require verification against the vendor-supported authentication and private networking options.

## 5. Exact warehouse provisioning and connection handoff

1. Account/workspace admin: verify Entra SCIM provisioning, workspace assignment and Databricks SQL entitlement for the approved group or application principal.
2. Workspace > SQL Warehouses. Select an existing approved endpoint or create one. Choose a name, type, size, min/max scale, auto-stop and mandatory cost tags; review expected concurrency and region support.
3. SQL Warehouses > warehouse menu > Permissions. Grant CAN USE to consumers. CAN VIEW is for viewing where supported; CAN MONITOR permits query execution as well as monitoring, so do not grant it indiscriminately. Reserve CAN MANAGE for authorized platform operators.
4. Catalog Explorer > target catalog/schema/view > Permissions. Confirm workspace binding and grant least-privilege UC access. Use group-based and service-principal grants. Do not grant storage IAM to BI viewers merely to query a UC table.
5. Open the warehouse **details page**, not its Edit form. Select **Connection details**. Copy the hostname and HTTP path; record the warehouse ID for REST calls and support inventory. The ID is generated by Databricks, not typed during warehouse creation.
6. Confirm client network connectivity, gateway and private DNS where required, including result-download paths.
7. Send the non-secret connection details to the request owner. The requester configures OAuth via an approved mechanism; secure application credentials must be obtained through the approved secret store.
8. Validate with the actual human or application identity and correct execution location. Run an allowed query and a deliberately unauthorized-object check; test reconnect, refresh and execution under the production identity.

| Handoff field | Placeholder value |
|---|---|
| Workspace | `https://<workspace-hostname>` |
| Server hostname | `<workspace-hostname>` (no scheme) |
| HTTPS port | `443` |
| SQL HTTP path | `/sql/1.0/warehouses/<warehouse-id>` |
| REST warehouse ID | `<warehouse-id>` |
| Catalog | `finance_prd` |
| Schema | `gold` |
| Access group | `finance-bi-readers` |
| Connectivity | Approved private endpoint / gateway |
| Auth | OAuth / approved workload identity |
| Support contact | Platform support queue |

Azure workspaces use an Azure Databricks hostname; other cloud workspaces may use a different suffix. Always copy the actual hostname from the selected warehouse. Do not hard-code a sample hostname. Copy the driver-specific JDBC URL from Connection details and use the authentication settings for the actual driver version, not arbitrary legacy URL parameters.

Example UC grants for a read-only BI group, executed by an authorized grant administrator:

```sql
GRANT USE CATALOG ON CATALOG finance_prd TO `finance-bi-readers`;
GRANT USE SCHEMA ON SCHEMA finance_prd.gold TO `finance-bi-readers`;
GRANT SELECT ON VIEW finance_prd.gold.v_reporting TO `finance-bi-readers`;
```

The view is an illustrative pre-existing object. Grant only approved existing objects; do not use broad schema-level SELECT if a smaller scope is sufficient.

## 6. Power BI Desktop and Service — official UI practice

**Desktop:** Get Data > Azure Databricks > enter hostname and HTTP path > select Import or DirectQuery > authenticate > select approved tables/views > load or transform.

![Official connector selection](https://learn.microsoft.com/en-us/power-query/connectors/media/databricksazure/get-data-dbc.png)

![Official SQL warehouse connection fields](https://learn.microsoft.com/en-us/power-query/connectors/media/databricksazure/azdbc-sql-endpoint.png)

**Service:** Publish the semantic model. In its settings, map the correct gateway or cloud connection, configure supported credentials, schedule refresh for Import, and verify the execution identity. For private workspaces use a supported gateway with routing/DNS to the workspace endpoint. Gateway availability, capacity and authentication combinations must be checked for the deployment.

![Official online connection settings](https://learn.microsoft.com/en-us/power-query/connectors/media/databricksazure/azconnect-setting-cred.png)

Source images: [Microsoft Power Query Azure Databricks connector](https://learn.microsoft.com/en-us/power-query/connectors/databricks-azure). These are vendor sample screenshots, not deployment evidence. External images may change.

| Security / support decision | Import | DirectQuery |
|---|---|---|
| Query execution | At refresh, using configured refresh identity | At report query time, using configured identity or supported SSO |
| Data placement | Imported into Power BI model | Queried from Databricks; caching may apply |
| Governance | UC applies to the source query; enforce viewer security in Power BI RLS/OLS where appropriate | With correctly configured SSO, UC can enforce each viewer's privileges/masks; test with restricted users |
| Operational checks | Refresh history, gateway status, credential expiration | Query latency, concurrency, gateway availability and SSO identity |

**CloudFetch:** a successful login and `SELECT 1` do not prove large result retrieval works. With workspace-storage firewall enabled, verify the gateway/client can reach the required workspace storage endpoints and resolve DNS. Confirm certificate revocation and required storage domains per current connector documentation. Microsoft also documents disabling CloudFetch with `EnableQueryResultDownload=0` where supported; evaluate performance before approving this alternative. Do not confuse workspace storage result retrieval with business ADLS access through UC/NCC.

## 7. API and application requests

For a Python connector workload use `databricks-sql-connector` and the supported OAuth flow; configure server hostname and HTTP path. The documented Python connector does not directly implement Azure managed identity authentication; don't assume every driver supports the same identity options.

For REST queries use `POST /api/2.0/sql/statements` on the workspace URL with an OAuth bearer token. Example non-secret payload:

```json
{
  "warehouse_id": "<warehouse-id>",
  "catalog": "finance_prd",
  "schema": "gold",
  "statement": "SELECT 1",
  "wait_timeout": "10s"
}
```

Handle asynchronous execution and polling, cancellation, bounded retries and result retrieval as specified by the API. Do not log authorization headers, signed result URLs or sensitive query results.

ADF job invocation is not SQL warehouse connectivity: configure the linked service, approved identity, job or notebook and appropriate compute. Verify the actual run-as identity and its UC permissions. Follow the official linked-service prerequisites; Azure resource-level permissions, where required by that connector, must be approved and scoped separately from Databricks object privileges.

## 8. Troubleshooting decision tree

```mermaid
flowchart TD
  R["Connection incident: capture client, environment, identity, error and time"] --> D{"Hostname resolves correctly from actual runtime?"}
  D -->|No| DNS["Network: DNS zones, VNet links, resolver and gateway"]
  D -->|Yes| T{"TCP 443 / TLS succeeds?"}
  T -->|No| NET["Network: route, NSG, firewall, proxy, endpoint approval"]
  T -->|Yes| A{"Authentication succeeds?"}
  A -->|No| IAM["Identity: token audience, expiry, OAuth flow, SCIM / assignment"]
  A -->|Yes| W{"Correct warehouse path and CAN USE?"}
  W -->|No| ACL["Platform: warehouse existence, SQL entitlement and ACL"]
  W -->|Yes| Q{"SELECT 1 succeeds?"}
  Q -->|No| RUN["Platform: warehouse startup, query history and service health"]
  Q -->|Yes| UC{"Approved table query succeeds?"}
  UC -->|No| DATA["Governance / storage: UC grants, bindings, identity, NCC or PE"]
  UC -->|Yes| L{"Large result or scheduled refresh succeeds?"}
  L -->|No| FETCH["BI / network: gateway mapping, CloudFetch, result storage, credentials"]
  L -->|Yes| PERF["Review latency, concurrency, query plan and cost; close with evidence"]
```

| Symptom | First investigation | Owner |
|---|---|---|
| Hostname cannot resolve / public IP for private-only workspace | DNS from the gateway or app runtime; check forwarding and workspace private zone records | Network |
| Timeout or TLS failure | TCP 443, endpoint status, routing/firewall/proxy, certificate trust and revocation | Network |
| 401 / token expired | OAuth flow and issuer/audience; correct workspace and token rotation | Identity / app owner |
| 403 / warehouse denied | Workspace assignment, SQL entitlement, CAN USE | Platform |
| Invalid HTTP path / wrong warehouse | Copy latest Connection details from correct workspace; verify warehouse exists | Platform |
| Empty catalog navigator / permission denied | USE CATALOG, USE SCHEMA, SELECT and catalog workspace binding | Governance |
| Storage access denied | UC storage credential, Access Connector RBAC, outbound network for selected compute | Platform / network |
| Desktop works but Service fails | Gateway/cloud connection, identity and network path from service runtime | BI / network |
| Small query succeeds but refresh/large result fails | CloudFetch/result storage, gateway connectivity, driver version, query timeout | BI / platform |
| Queries queued or slow | Warehouse size, autoscale, startup, query history, profile, downstream source latency | Platform / data engineering |
| Expected mask not applied | Check current execution identity, governed tags/ABAC, SSO configuration and imported data handling | Governance / BI |

Do not infer the root cause from HTTP status alone. Capture the exact error, correlation/request ID, query ID (when available), timestamp, source runtime and non-secret connection parameters.

From an approved Windows client or gateway host, use `Resolve-DnsName <workspace-hostname>` and `Test-NetConnection <workspace-hostname> -Port 443`. These verify DNS and TCP, not authorization. Use a supported client for the actual SQL/authentication test.

```sql
SELECT current_user(), current_catalog(), current_schema();
SELECT 1;
SELECT * FROM finance_prd.gold.v_reporting LIMIT 10;
```

Only run the view query using authorized test data. A successful `SELECT 1` validates basic execution, not data access or result-download networking.

## 9. Operational closure and monitoring

- Record request approval, grants, compute and network change references, connection handoff and positive/negative tests.
- Review warehouse Monitoring and Query History; use authorized access to `system.query.history` and `system.billing.usage` for query failures, latency, identity and spend. Query text can contain sensitive data; restrict monitoring access.
- Verify refresh history in BI service, gateway availability and credential rotation. Track application owners, environment mappings and dependencies before replacing or resizing warehouses.
- Test revoked user access, disabled application identity and unsupported environment access. For imported models, removal from Databricks alone does not revoke access to previously copied data.
- On decommission, coordinate removal of client connection mappings, token/secret references, grants and dedicated warehouse resources. Do not remove shared endpoint or DNS infrastructure without dependency review.
- Mark tests PASS / FAIL / NOT TESTED; this runbook is a reference, not a completed live test.

## Official implementation references

- [Power BI Desktop](https://learn.microsoft.com/en-us/azure/databricks/partners/bi/power-bi/desktop) · [Power BI Service](https://learn.microsoft.com/en-us/azure/databricks/partners/bi/power-bi/service) · [Power Query connector / CloudFetch](https://learn.microsoft.com/en-us/power-query/connectors/databricks-azure) · [VNet data gateway](https://learn.microsoft.com/en-us/data-integration/vnet/use-data-gateways-sources-power-bi)
- [Create/manage SQL warehouse and ACLs](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/create-sql-warehouse) · [Warehouse types](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/warehouse-types) · [Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/concepts/private-link)
- [Tableau](https://learn.microsoft.com/en-us/azure/databricks/partners/bi/tableau) · [Python SQL connector](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/python-sql-connector) · [JDBC configuration](https://learn.microsoft.com/en-us/azure/databricks/integrations/jdbc-oss/configure) · [JDBC authentication](https://learn.microsoft.com/en-us/azure/databricks/integrations/jdbc-oss/authentication) · [ODBC](https://learn.microsoft.com/en-us/azure/databricks/integrations/odbc-oss)
- [OAuth M2M](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-m2m) · [Statement Execution API](https://learn.microsoft.com/en-us/azure/databricks/sql/admin/sql-execution-tutorial) · [ADF linked service](https://learn.microsoft.com/en-us/azure/data-factory/transform-data-using-databricks-notebook)
- [Federated queries](https://learn.microsoft.com/en-us/azure/databricks/query-federation/database-federation) · [SQL warehouse monitoring](https://learn.microsoft.com/en-us/azure/databricks/compute/sql-warehouse/monitor/queries)
