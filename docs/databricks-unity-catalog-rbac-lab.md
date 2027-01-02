# Lab 5A — Unity Catalog RBAC administration

**Track:** Databricks platform administration | **Hands-on:** existing AWS Databricks workspace | **Estimated time:** 90–120 minutes

[Implementation walkthrough](enterprise-platform-implementation-walkthrough.md#lab-5--access-connector-and-unity-catalog) · [Account administration](account-console-workspace-lifecycle.md) · [Azure architecture](../architectures/02-unity-classic.md) · [Serverless architecture](../architectures/03-unity-serverless.md)

## Objective

Process a financial analytics access request from intake through provisioning, least-privilege authorization, testing, revocation and audit evidence. Use only synthetic records. Learn the Databricks control surface first; Azure landing-zone and storage provisioning are a separate track. No new S3 bucket, Azure subscription, ADLS account, Access Connector, network endpoint or production workspace is required for this lab.

**Status:** lab instructions prepared, not yet executed against a live workspace. Prerequisites reported by the lab operator: Entra AIM and SSO configured for the AWS-backed account; alternate admin can sign in; a synced ordinary user can authenticate and run `SELECT 1` after removal of an account admin-type role. Verify actual roles and entitlements again below before testing. All names in this guide are illustrative; substitute your own lab group, never a corporate group.


## 0. Study first — Unity Catalog authorization

Before the lab, identify the principal, requested data, access level, scope, approved owner, compute access, and how to verify an allow and a denial.

| Component / exact privilege | Meaning | Example in the finance lab |
|---|---|---|
| Metastore | Regional governance container assigned to workspaces | Verify attached metastore first |
| Catalog | Top-level data namespace and environment/business boundary | `lab_finance_dev` |
| Schema | Organizes related objects under catalog | gold, restricted |
| Table or view | Governed queryable asset | daily balances vs payroll |
| Volume | Governed file data | `READ VOLUME`, `WRITE VOLUME` when required |
| Principal | Account user, service principal or group | Finance analyst group, isolated runtime SP |
| `USE CATALOG` | Access parent namespace; not itself table reading | Lab finance catalog |
| `USE SCHEMA` | Access parent schema | Gold schema only if needed |
| `SELECT` | Query authorized table/view data | Balances; not restricted payroll |
| `MODIFY` | Data modification privilege; additional access may be necessary | Approved ETL writer, not analyst |
| `CREATE TABLE`, `CREATE SCHEMA` | Creation privileges on appropriate parents | Approved developer or owner, not read-only analyst |
| `BROWSE` | Discover metadata without granting underlying data read | Governed discovery |
| Ownership / `MANAGE` | Ownership or delegated privilege administration; sensitive, not ordinary read access | Steward or delegated admin |
| Workspace binding | Limits access from allowed workspaces | DEV versus simulated PROD |
| Inheritance | Eligible parent grants apply to present/future children | Choose schema vs direct table grants intentionally |
| Governed tag / UDF / ABAC | Classify, express filter/mask logic, centrally apply policy | PII masking after access is granted |
| Storage credential / external location | Govern external cloud connectivity and access | Azure Access Connector or cloud equivalent; no new storage in lab |

**RBAC versus ABAC:** RBAC gives principals appropriate privileges on securables; ABAC evaluates governed attributes to determine fine-grained row/column outcomes for authorized queries. A tag alone grants or denies nothing. Table-specific masks/filters and centralized ABAC are distinct. Warehouse CAN USE lets users execute SQL, not read every table. Azure storage RBAC and private connectivity are also separate from UC grants.

**Study example:** request read-only finance balances. Verify account group and workspace access, SQL warehouse CAN USE, parent USE privileges, then narrow SELECT. Test as the ordinary user; payroll should remain denied unless another grant gives access. Revoke the lab-specific grant, re-test and record inherited access that remains. Never use a privileged admin session to prove an ordinary-user denial.

References: [UC access control](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/access-control), [privilege types and valid securables](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/access-control/privileges-reference), [ABAC](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/abac).


## 1. Architecture and permission boundaries

```mermaid
flowchart TD
  Entra[Microsoft Entra ID: security groups] -->|AIM or account SCIM| A[Databricks account identities]
  Entra -->|SSO for humans| W[Workspace sign-in]
  A -->|Workspace USER or ADMIN + entitlements| W
  W -->|Warehouse CAN USE| SQL[Serverless SQL warehouse]
  W -->|Approved policy / compute ACL| CL[UC-compatible classic compute - optional]
  SQL --> UC[Regional Unity Catalog metastore]
  CL --> UC
  UC --> DEV[lab_finance_dev catalog]
  UC --> PROD[lab_finance_prod catalog]
  DEV --> D1[bronze.transactions_raw]
  DEV --> D2[silver.transactions_clean]
  DEV --> D3[gold.daily_balances]
  DEV --> D4[restricted.payroll]
  PROD --> P1[bronze.transactions_raw]
  PROD --> P2[silver.transactions_clean]
  PROD --> P3[gold.daily_balances]
  PROD --> P4[restricted.payroll]
  DEV -. managed storage .-> ST[Databricks default storage or approved cloud storage]
  PROD -. managed storage .-> ST
  UC --> AUD[Audit and query history]
```

Four separate gates: identity/authentication, workspace assignment and entitlements, compute permission, and data authorization. Network and underlying storage authorization are additional gates when using customer-managed storage. A SQL warehouse does not itself grant access to any UC table. Azure RBAC is not a Unity Catalog grant.

### Role design for a financial organization

| Persona / illustrative account group | Workspace capability | Compute | UC scope |
|---|---|---|---|
| `grp-platform-admins` | Approved account/workspace roles only as needed | Manage approved compute | Provision objects and delegate ownership; no routine business-data entitlement |
| `grp-finance-data-owners` | Workspace access as required | Approved compute | Own finance catalog/schema; approve grants |
| `grp-development-engineers` | Workspace + SQL if needed, no unrestricted cluster creation | CAN USE approved classic policy or authorized serverless | Dev USE CATALOG/SCHEMA, CREATE TABLE in designated schemas, SELECT/MODIFY where justified; no prod writes |
| `grp-finance-analysts` | SQL access | CAN USE BI warehouse | USE CATALOG, USE SCHEMA, SELECT on approved gold objects |
| `grp-governance-stewards` | Workspace access as required | Approved compute | Delegated metadata, classification and governance privileges; data SELECT only by approval |
| `grp-platform-support` | Workspace access matched to duty | CAN MONITOR on warehouse where available; no blanket CAN MANAGE | Authorized audit/operational views only, not payroll or raw records |
| `grp-business-consumers` | Consumer access when applicable; SQL access only for direct query users | Artifact access or approved warehouse for direct query users | Approved data/artifacts only |
| `sp-finance-prod-job` | Assigned service principal | Approved job compute | Narrow source read and destination write; job run-as identity, no human credentials |

Use group-based grants and separate deployment and runtime identities. This matrix is the intended enterprise design, not a request to create or assign every role in the personal lab. Use one authorized admin and one non-admin first.

## 2. Preflight — verify account, workspace and test identities

- Account console > User management > Groups: find the Entra-synced test account group (example `databricks_users`). Verify its membership and source. Do not create a duplicate Databricks-managed group with the same name.
- Account console > Workspaces > select lab workspace > Permissions: verify the test group/user is assigned as USER, not ADMIN. Verify individual and inherited memberships; remove any accidental account/workspace/metastore admin, object owner or MANAGE role from the test identity if safe and approved. Keep a separate working admin session.
- Workspace > avatar > Settings > Identity and access (labels may vary): inspect group/user entitlements. Enable SQL access for the test persona if needed. Workspace access may be appropriate for an engineer; unrestricted compute and pool creation are not needed.
- Workspace > SQL Warehouses > existing serverless warehouse > Permissions: grant or verify CAN USE for the test account group. Do not change shared defaults or existing access unnecessarily. Use a small existing warehouse, short auto-stop and no new cluster.
- Open admin and non-admin sessions in separate browser profiles. In each, use SQL Editor, connect to the same warehouse and run:

```sql
SELECT current_user() AS acting_identity,
       is_account_group_member('databricks_users') AS in_test_group,
       current_catalog() AS active_catalog,
       current_schema() AS active_schema;
SELECT 1 AS compute_connectivity;
```

Replace `databricks_users` in every SQL block with the verified test group's exact account name. If the non-admin membership returns false, fix identity provisioning/assignment before changing UC permissions. Record expected identity and result privately. Do not post real email addresses, IDs or screenshots containing them.

### Optional full persona onboarding

Create the seven human role groups in Entra ID as security groups. Sync or discover them through AIM; verify that the configured visibility rules cover the intended groups and that membership is actually effective. Do not assume that nesting a group automatically makes it visible. Keep a general onboarding group separate from role-specific UC grants. Assign only approved personas to the existing workspace and their required entitlements. For the gold-only test, use `grp-finance-analysts` in place of `databricks_users` throughout if you created that persona; do not reuse a group containing administrators or engineers with conflicting privileges.

Create `sp-finance-prod-job` as a Databricks-managed service principal under Account console > User management > Service principals. No Entra app registration is needed for this lab identity. In Workspaces > existing workspace > Permissions, assign USER and workspace access; SQL access only if using SQL tasks. Do not grant admin or consumer access. Compute, job/delegation and data privileges remain separate (see 7D).

### Official UI references

- [Databricks warehouse ACLs](https://docs.databricks.com/aws/en/security/auth/access-control/#sql-warehouse-acls)
- [Catalog ownership and grant UI walkthrough](https://docs.databricks.com/aws/en/getting-started/starter-journey/infra-setup/metastore-admins/uc-assets-ownership)
- [Existing illustrated permissions screens (vendor examples)](enterprise-platform-implementation-walkthrough.md#unity-catalog-rbac--catalog-ownership-and-grants)

## 3. Create an isolated synthetic finance sandbox (admin)

### Decide where managed data lives

Open workspace Catalog Explorer. Confirm the workspace is UC-enabled; the region/metastore attachment can be checked from account console > Catalog/Workspaces. In Catalog Explorer > Create catalog, choose **Use default storage** if the option exists. This is supported on serverless workspaces and does not require customer-managed bucket credentials. If using a classic workspace with suitable metastore managed storage, a standard managed catalog can inherit it. If neither option exists or privileges are absent, stop and ask the administrator; do not create cloud infrastructure for this lab.

Fallback for an existing eligible workspace catalog: under a catalog you own and that has managed storage, create four uniquely named schemas (`lab_finance_bronze`, `lab_finance_silver`, `lab_finance_gold`, `lab_finance_restricted`) and adapt the SQL to those identifiers. Use this only if the test user has no broad inherited grants that invalidate the negative tests. Do not revoke existing workspace-wide permissions or change the original catalog. If inherited access cannot be isolated, stop and use a separately authorized catalog later.

### Create catalogs and schemas

Use two catalogs in the **existing** non-production workspace: `lab_finance_dev` and `lab_finance_prod`. Both have bronze, silver, gold and restricted schemas. The second catalog only simulates production; it is not a real production environment. If an older lab used `lab_finance_prd`, use that existing name consistently instead; do not create a third catalog or rename one automatically. Confirm ownership and that these are disposable synthetic lab objects, not existing project assets.

Catalog Explorer > Create catalog > Standard > Use default storage (where offered). On the selected catalog page, use **Create schema** at the top right; leave managed storage location blank to inherit eligible catalog storage. If the catalogs already exist, skip the following catalog commands. Otherwise use the UI or SQL for new catalogs, not both.

```sql
SHOW CATALOGS;
CREATE CATALOG IF NOT EXISTS lab_finance_dev COMMENT 'Synthetic finance RBAC practice';
CREATE CATALOG IF NOT EXISTS lab_finance_prod COMMENT 'Synthetic production isolation practice';
```

### Complete both environments — append-only setup SQL

**Existing lab:** paste this block into a new SQL notebook cell after the earlier setup. Do not rerun your original INSERT statements. **New lab:** run this block after catalog creation. Use your admin session and eligible serverless compute or SQL warehouse. This single block handles both fresh and partially created lab objects. All statements are explicitly qualified, and inserts only fill missing keys. No drop, overwrite, update, or copying production data to development. Verify existing object schemas and unique seed keys first; if they differ from these definitions, stop and reconcile them. No automatic repair of inconsistent existing records is attempted.

```sql
-- DEV: create missing schemas and tables.
CREATE SCHEMA IF NOT EXISTS lab_finance_dev.bronze;
CREATE SCHEMA IF NOT EXISTS lab_finance_dev.silver;
CREATE SCHEMA IF NOT EXISTS lab_finance_dev.gold;
CREATE SCHEMA IF NOT EXISTS lab_finance_dev.restricted;
CREATE TABLE IF NOT EXISTS lab_finance_dev.bronze.transactions_raw (
  transaction_id INT, region STRING, amount DECIMAL(12,2)
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_dev.silver.transactions_clean (
  transaction_id INT, region STRING, amount DECIMAL(12,2)
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_dev.gold.daily_balances (
  region STRING, total_balance DECIMAL(22,2), txn_count BIGINT
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_dev.restricted.payroll (
  employee_key INT, department STRING, salary DECIMAL(12,2)
) USING DELTA;

-- Insert only missing raw transaction keys.
MERGE INTO lab_finance_dev.bronze.transactions_raw AS t
USING (SELECT * FROM VALUES
  (1, 'CA', CAST(100.00 AS DECIMAL(12,2))),
  (2, 'CA', CAST(250.00 AS DECIMAL(12,2))),
  (3, 'US', CAST(80.00 AS DECIMAL(12,2)))
  AS v(transaction_id, region, amount)) AS s
ON t.transaction_id = s.transaction_id
WHEN NOT MATCHED THEN INSERT (transaction_id, region, amount)
VALUES (s.transaction_id, s.region, s.amount);

-- Populate missing silver keys using this environment's own bronze.
MERGE INTO lab_finance_dev.silver.transactions_clean AS t
USING (
  SELECT transaction_id, upper(trim(region)) AS region, amount
  FROM lab_finance_dev.bronze.transactions_raw
  WHERE transaction_id IS NOT NULL AND region IS NOT NULL AND amount IS NOT NULL
) AS s
ON t.transaction_id = s.transaction_id
WHEN NOT MATCHED THEN INSERT (transaction_id, region, amount)
VALUES (s.transaction_id, s.region, s.amount);

-- Populate missing gold regions; do not overwrite an existing aggregate.
MERGE INTO lab_finance_dev.gold.daily_balances AS t
USING (
  SELECT region, SUM(amount) AS total_balance, COUNT(*) AS txn_count
  FROM lab_finance_dev.silver.transactions_clean GROUP BY region
) AS s
ON t.region = s.region
WHEN NOT MATCHED THEN INSERT (region, total_balance, txn_count)
VALUES (s.region, s.total_balance, s.txn_count);

-- Independent fictional payroll records.
MERGE INTO lab_finance_dev.restricted.payroll AS t
USING (SELECT * FROM VALUES
  (201, 'Finance', CAST(65000.00 AS DECIMAL(12,2))),
  (202, 'Technology', CAST(82000.00 AS DECIMAL(12,2)))
  AS v(employee_key, department, salary)) AS s
ON t.employee_key = s.employee_key
WHEN NOT MATCHED THEN INSERT (employee_key, department, salary)
VALUES (s.employee_key, s.department, s.salary);

-- PROD: create missing schemas and tables.
CREATE SCHEMA IF NOT EXISTS lab_finance_prod.bronze;
CREATE SCHEMA IF NOT EXISTS lab_finance_prod.silver;
CREATE SCHEMA IF NOT EXISTS lab_finance_prod.gold;
CREATE SCHEMA IF NOT EXISTS lab_finance_prod.restricted;
CREATE TABLE IF NOT EXISTS lab_finance_prod.bronze.transactions_raw (
  transaction_id INT, region STRING, amount DECIMAL(12,2)
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_prod.silver.transactions_clean (
  transaction_id INT, region STRING, amount DECIMAL(12,2)
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_prod.gold.daily_balances (
  region STRING, total_balance DECIMAL(22,2), txn_count BIGINT
) USING DELTA;
CREATE TABLE IF NOT EXISTS lab_finance_prod.restricted.payroll (
  employee_key INT, department STRING, salary DECIMAL(12,2)
) USING DELTA;

-- Insert only missing raw transaction keys.
MERGE INTO lab_finance_prod.bronze.transactions_raw AS t
USING (SELECT * FROM VALUES
  (1001, 'CA', CAST(120.00 AS DECIMAL(12,2))),
  (1002, 'CA', CAST(280.00 AS DECIMAL(12,2))),
  (1003, 'US', CAST(90.00 AS DECIMAL(12,2)))
  AS v(transaction_id, region, amount)) AS s
ON t.transaction_id = s.transaction_id
WHEN NOT MATCHED THEN INSERT (transaction_id, region, amount)
VALUES (s.transaction_id, s.region, s.amount);

-- Populate missing silver keys using this environment's own bronze.
MERGE INTO lab_finance_prod.silver.transactions_clean AS t
USING (
  SELECT transaction_id, upper(trim(region)) AS region, amount
  FROM lab_finance_prod.bronze.transactions_raw
  WHERE transaction_id IS NOT NULL AND region IS NOT NULL AND amount IS NOT NULL
) AS s
ON t.transaction_id = s.transaction_id
WHEN NOT MATCHED THEN INSERT (transaction_id, region, amount)
VALUES (s.transaction_id, s.region, s.amount);

-- Populate missing gold regions; do not overwrite an existing aggregate.
MERGE INTO lab_finance_prod.gold.daily_balances AS t
USING (
  SELECT region, SUM(amount) AS total_balance, COUNT(*) AS txn_count
  FROM lab_finance_prod.silver.transactions_clean GROUP BY region
) AS s
ON t.region = s.region
WHEN NOT MATCHED THEN INSERT (region, total_balance, txn_count)
VALUES (s.region, s.total_balance, s.txn_count);

-- Independent fictional payroll records.
MERGE INTO lab_finance_prod.restricted.payroll AS t
USING (SELECT * FROM VALUES
  (101, 'Finance', CAST(75000.00 AS DECIMAL(12,2))),
  (102, 'Technology', CAST(92500.00 AS DECIMAL(12,2)))
  AS v(employee_key, department, salary)) AS s
ON t.employee_key = s.employee_key
WHEN NOT MATCHED THEN INSERT (employee_key, department, salary)
VALUES (s.employee_key, s.department, s.salary);

```

### Validate both catalogs before assigning permissions

```sql
SELECT 'DEV' AS environment, 'bronze.transactions_raw' AS object_name, COUNT(*) AS row_count FROM lab_finance_dev.bronze.transactions_raw
UNION ALL SELECT 'DEV' AS environment, 'silver.transactions_clean' AS object_name, COUNT(*) AS row_count FROM lab_finance_dev.silver.transactions_clean
UNION ALL SELECT 'DEV' AS environment, 'gold.daily_balances' AS object_name, COUNT(*) AS row_count FROM lab_finance_dev.gold.daily_balances
UNION ALL SELECT 'DEV' AS environment, 'restricted.payroll' AS object_name, COUNT(*) AS row_count FROM lab_finance_dev.restricted.payroll
UNION ALL SELECT 'PROD' AS environment, 'bronze.transactions_raw' AS object_name, COUNT(*) AS row_count FROM lab_finance_prod.bronze.transactions_raw
UNION ALL SELECT 'PROD' AS environment, 'silver.transactions_clean' AS object_name, COUNT(*) AS row_count FROM lab_finance_prod.silver.transactions_clean
UNION ALL SELECT 'PROD' AS environment, 'gold.daily_balances' AS object_name, COUNT(*) AS row_count FROM lab_finance_prod.gold.daily_balances
UNION ALL SELECT 'PROD' AS environment, 'restricted.payroll' AS object_name, COUNT(*) AS row_count FROM lab_finance_prod.restricted.payroll
ORDER BY object_name, environment;

SELECT * FROM lab_finance_dev.gold.daily_balances ORDER BY region;
SELECT * FROM lab_finance_prod.gold.daily_balances ORDER BY region;
```

| Schema | Table in DEV and PROD | Expected rows in each fresh catalog |
|---|---|---:|
| bronze | transactions_raw | 3 |
| silver | transactions_clean | 3 |
| gold | daily_balances | 2 |
| restricted | payroll | 2 |

Expected DEV gold: CA 350.00 / 2, US 80.00 / 1. Expected PROD gold: CA 400.00 / 2, US 90.00 / 1. Any extra rows, duplicates or stale aggregates already present are preserved: inspect and reconcile separately before expecting these exact counts. This is an insert-only lab, not a production CDC or aggregate-refresh pipeline. Both environments have the same structure but independent fictional records; promote reviewed code and DDL, not DEV data. No new user/data grants are issued in this setup. Any extra manually created raw tables require a separate schema review; the script covers the checked-in lab tables only.

## 4. Prove the negative baseline (non-admin)

Run statements one at a time (failure is expected and should not stop later tests).

```sql
SELECT 1;
SELECT * FROM lab_finance_dev.gold.daily_balances;
SELECT * FROM lab_finance_dev.bronze.transactions_raw;
SELECT * FROM lab_finance_dev.silver.transactions_clean;
SELECT * FROM lab_finance_dev.restricted.payroll;
SELECT * FROM lab_finance_prod.bronze.transactions_raw;
SELECT * FROM lab_finance_prod.silver.transactions_clean;
SELECT * FROM lab_finance_prod.gold.daily_balances;
SELECT * FROM lab_finance_prod.restricted.payroll;
```

`SELECT 1` should work. All eight data queries should fail before grants. A catalog may still be discoverable because of BROWSE, which grants metadata visibility, not table SELECT. If a query unexpectedly succeeds, inspect direct/group grants, parent grants and ownership before continuing; do not change existing shared permissions.

## 5. Fulfill a read-only finance analyst request (admin)

Business request: the user needs the gold balance summary in development. No raw transactions, simulated payroll or table creation.

UI route: Catalog Explorer > `lab_finance_dev` > Permissions > Grant > choose test account group > USE CATALOG. Then select `gold` schema > Permissions > Grant > USE SCHEMA. Finally select `daily_balances` table > Permissions > Grant > SELECT. Use individual privileges instead of broad presets. Run the equivalent SQL below or perform the UI sequence, not both.

```sql
GRANT USE CATALOG ON CATALOG lab_finance_dev TO `databricks_users`;
GRANT USE SCHEMA ON SCHEMA lab_finance_dev.gold TO `databricks_users`;
GRANT SELECT ON TABLE lab_finance_dev.gold.daily_balances TO `databricks_users`;

SHOW GRANTS ON CATALOG lab_finance_dev;
SHOW GRANTS ON SCHEMA lab_finance_dev.gold;
SHOW GRANTS ON TABLE lab_finance_dev.gold.daily_balances;
SHOW GRANTS ON CATALOG lab_finance_prod;
```

The three privileges form the minimum path to read this single table. Neither parent USE privilege confers SELECT or MODIFY. Avoid `ALL PRIVILEGES` and catalog-wide SELECT for this request. Review effective inherited grants as well as these explicit assignments.

## 6. Validate the access decision (non-admin)

| Test | SQL | Expected |
|---|---|---|
| Compute | `SELECT 1` | Success |
| Authorized gold | `SELECT * FROM lab_finance_dev.gold.daily_balances ORDER BY region` | Two expected aggregate rows |
| Raw transactions | `SELECT * FROM lab_finance_dev.bronze.transactions_raw` | Denied |
| DEV silver | `SELECT * FROM lab_finance_dev.silver.transactions_clean` | Denied |
| DEV restricted payroll | `SELECT * FROM lab_finance_dev.restricted.payroll` | Denied |
| Simulated PROD bronze/silver | Query `lab_finance_prod.bronze.transactions_raw` and `lab_finance_prod.silver.transactions_clean` separately | Denied |
| Simulated PROD gold | `SELECT * FROM lab_finance_prod.gold.daily_balances` | Denied |
| Simulated production payroll | `SELECT * FROM lab_finance_prod.restricted.payroll` | Denied |
| Unauthorized table creation | `CREATE TABLE lab_finance_dev.gold.unauthorized_test (id INT) USING DELTA` | Denied |
| Unauthorized write | `INSERT INTO lab_finance_dev.gold.daily_balances VALUES ('TEST',0,0)` | Denied |
| Privilege escalation | ``GRANT SELECT ON TABLE lab_finance_dev.gold.daily_balances TO `databricks_users` `` | Denied |

Execute only against freshly created synthetic lab objects. If a negative test succeeds, stop, preserve evidence, inspect the actual identity and inherited permissions and have the admin remove any lab-only test row/object before proceeding. Do not treat a missing table or connectivity error as proof of permission denial: confirm the admin can query the same object.

## 7. Learn inheritance, delegation and workspace binding

### 7A. Schema-level grants include current and future tables

Admin creates another synthetic gold table. The non-admin should not be able to read it with only the earlier table-level SELECT.

```sql
CREATE TABLE lab_finance_dev.gold.monthly_balances USING DELTA AS
SELECT * FROM lab_finance_dev.gold.daily_balances;
-- In non-admin session: expect denial
SELECT * FROM lab_finance_dev.gold.monthly_balances;
```

Admin (temporary lab-only expanded approval):

```sql
GRANT SELECT ON SCHEMA lab_finance_dev.gold TO `databricks_users`;
CREATE TABLE lab_finance_dev.gold.future_balances USING DELTA AS
SELECT * FROM lab_finance_dev.gold.daily_balances;
```

Non-admin queries both `monthly_balances` and `future_balances`: expect success. Admin revokes schema-level SELECT:

```sql
REVOKE SELECT ON SCHEMA lab_finance_dev.gold FROM `databricks_users`;
```

Re-test: monthly and future denied; daily still succeeds due to its direct grant. Revoking a child grant cannot eliminate a remaining inherited parent grant.

### 7B. Ownership and delegation

Catalog Explorer > select catalog/schema/table > Overview > Owner. Inspect who owns it and who has MANAGE. Object ownership and MANAGE are powerful delegation rights; neither should be used for routine analysts. In enterprise production, transfer ownership to an approved owner group (not the test analyst group) and test the receiving group can administer it.

Illustrative command only; run in a later exercise only after confirming a separate eligible owner group and a recovery administrator:

```sql
-- ALTER CATALOG lab_finance_dev OWNER TO `grp-finance-data-owners`;
```

### 7C. Workspace binding (optional, requires two existing authorized workspaces)

Same-region workspaces attached to a metastore can share governed catalogs subject to bindings and grants. Catalog Explorer > catalog > Workspaces: inspect whether the catalog is open or restricted; default-storage catalogs are initially bound to their creation workspace. For an isolated catalog, grant access only to designated workspaces; choose read-only where offered for a consumption workspace. Binding is an independent gate and does not replace UC grants.

If a second workspace already exists and is eligible, test with a user who holds the required data grants from both workspaces: allowed workspace succeeds, unbound workspace fails. Do not create another workspace merely for this exercise. In a single workspace, mark cross-workspace test Not Run; the two synthetic catalogs only demonstrate grant-based isolation.

### 7D. Service principal runtime authorization (optional)

Use the existing service principal, not a human login. Account console > User management > Service principals > select the principal > permissions/roles: an authorized deployment operator needs Service Principal User to configure Run as; Manager alone is insufficient. Never grant this role to all workspace users.

For a simple smoke test, create a separate read-only notebook with a SQL cell (not the administrator setup notebook). Give the service principal only the required notebook access, and grant the required USE CATALOG, USE SCHEMA, SELECT using its application ID as the Unity Catalog principal (substitute the actual ID; do not publish it).

```sql
-- Replace the placeholder with the service principal application ID.
GRANT USE CATALOG ON CATALOG lab_finance_prod TO `<application-id>`;
GRANT USE SCHEMA ON SCHEMA lab_finance_prod.gold TO `<application-id>`;
GRANT SELECT ON TABLE lab_finance_prod.gold.daily_balances TO `<application-id>`;
```

Jobs & Pipelines > Create job > Notebook task > select the read-only notebook and eligible serverless job compute. Set Run as to the service principal; run once. If using a SQL warehouse instead, separately grant CAN USE and verify the chosen SQL task's execution identity (saved SQL assets can have different sharing behavior). No classic cluster policy is required for serverless job compute.

Notebook smoke test:

```sql
SELECT current_user() AS execution_identity;
SELECT * FROM lab_finance_prod.gold.daily_balances ORDER BY region;
```

Confirm the execution identity is the service principal and the two expected rows return on clean data. In a separate test run, query PROD restricted payroll and expect permission denial. Do not grant payroll or raw access simply to make it work. For a future transformation job, authorize only the required source SELECT and target SELECT/MODIFY and use a different task with approved DML. Keep job management and run permissions narrow because a privileged job can expose output. Revoke temporary principal grants on these lab objects when finished.

## 8. Revoke access, demonstrate offboarding and capture evidence

Admin revokes the temporary analyst grant (only on lab objects):

```sql
REVOKE SELECT ON TABLE lab_finance_dev.gold.daily_balances FROM `databricks_users`;
SHOW GRANTS ON TABLE lab_finance_dev.gold.daily_balances;
```

Non-admin repeats the gold query: expected permission denial, while SELECT 1 still works. This isolates UC revocation from compute or login. Restore SELECT only if needed for subsequent ABAC training.

Enterprise leaver process: remove user from approved Entra group, wait for AIM/SCIM membership update, confirm the effective account group membership and terminate/revoke active access as required. Check separate assignments, remaining nested groups, credentials and ownership. Do not remove the only functioning admin or change IAM/SSO during this lab.

### Audit evidence (authorized admin only)

Use Catalog Explorer permissions and SQL Query History first. If system tables are available and access is approved, run these read-only queries; allow for ingestion delay. If unavailable on the current plan, record Not Available and capture UI evidence.

```sql
-- Inspect recent Unity Catalog permission / ownership activity.
SELECT event_time, workspace_id, user_identity.email AS actor,
       service_name, action_name, request_params, response.status_code AS status_code
FROM system.access.audit
WHERE event_time >= current_timestamp() - INTERVAL 24 HOURS
  AND lower(service_name) = 'unitycatalog'
  AND (lower(to_json(request_params)) LIKE '%lab_finance_dev%'
       OR lower(to_json(request_params)) LIKE '%lab_finance_prod%')
ORDER BY event_time DESC
LIMIT 100;

-- Query History for success and denial evidence.
SELECT start_time, workspace_id, statement_id, executed_by,
       execution_status, error_message, statement_text
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 24 HOURS
  AND (lower(statement_text) LIKE '%lab_finance_dev%'
       OR lower(statement_text) LIKE '%lab_finance_prod%')
  AND lower(statement_text) NOT LIKE '%system.query.history%'
ORDER BY start_time DESC
LIMIT 100;
```

Review the actual action names and fields returned, rather than assuming every grant event has one universal action name. Capture actor, timestamp, target object, granted/revoked privilege, status, statement ID and negative test result. Some audit parameters or statement text may be masked or unavailable; classic notebook coverage differs from SQL warehouse/serverless history. Restrict raw audit results to authorized staff. No real identities or sensitive query texts should be committed.

## 9. Platform support ticket playbook

| Symptom | Check first | Resolution |
|---|---|---|
| Sign-in fails | Entra user, SSO mappings, MFA, account provisioning | Resolve identity, not UC grants |
| Cannot see workspace | Account assignment, entitlement and group sync | Assign approved USER group; verify |
| Cannot select warehouse | Warehouse CAN USE, SQL entitlement | Grant approved warehouse access, not admin |
| SELECT 1 succeeds but table fails | Exact namespace, USE CATALOG, USE SCHEMA, SELECT, bindings | Add missing authorized privilege, not ALL PRIVILEGES |
| Can browse table but cannot read it | BROWSE vs SELECT | Grant approved data read only |
| User reads unexpected tables | Parent inheritance, group membership, ownership | Correct excessive access at source; re-test |
| One workspace works, another fails | Metastore region, workspace binding, compute compatibility | Authorize intended workspace only |
| Storage error despite UC grants | Storage credential, IAM/RBAC, bucket/firewall, DNS/network | Escalate to storage/network owner; do not add user data permissions as workaround |
| Revoked access still appears | Direct and inherited grants, other groups, sync/session status | Trace effective authorization; collect timestamps and evidence |

## 10. Cloud and compute architecture nuances — same administration step

| Step | AWS Databricks (current lab) | Azure Databricks (future deployment) |
|---|---|---|
| Human identity | Current lab uses external Entra AIM/SSO integration; enterprise AWS may use another IdP | Native Azure Databricks integrates with the Microsoft Entra tenant; approved AIM or account SCIM; do not duplicate provisioning |
| Workspace/metastore | AWS workspace attached to regional AWS UC metastore | Azure workspace attached to regional Azure UC metastore; not the same AWS metastore |
| Managed storage | Databricks default storage for eligible serverless workspace; approved S3 for customer-managed locations | Approved ADLS Gen2 for customer-managed storage; eligible product-specific defaults where supported |
| Storage credential | AWS IAM role and correct trust/bucket policy for governed S3 | Azure Databricks Access Connector managed identity with scoped Storage Blob Data permissions on ADLS |
| External location | S3 URL plus storage credential | ABFSS URL plus storage credential |
| Data authorization | Same UC USE CATALOG, USE SCHEMA, SELECT, MODIFY, ownership and bindings | Same UC SQL and group-first model; Azure IAM is a separate layer |
| Audit | Databricks system tables plus AWS evidence when applicable | Databricks system tables plus Azure Activity/Storage/network evidence as applicable |

| Dimension | Classic compute | Serverless compute |
|---|---|---|
| Compute network | Customer-side VPC (AWS) or VNet (Azure), security groups/NSGs, route tables and endpoints | Databricks-managed compute network; NCC for supported private resources |
| AWS external S3 | Authorized IAM/bucket and VPC endpoint/routing as designed | Approved S3 reachability/bucket policy, NCC private connectivity where supported and available; check feature status |
| Azure external ADLS | Customer spoke host/container subnets; storage private endpoints in suitable non-delegated subnet; private DNS, routes and firewall | Account-level regional NCC, private endpoint rules for supported storage subresources, approve on target ADLS; no reuse of spoke endpoint NICs |
| Compute authorization | UC-compatible Standard or Dedicated mode; policy CAN USE and cluster ACL as applicable | Serverless workspace/workload permissions, SQL warehouse CAN USE; usage policies/tags for attribution where supported |
| Default-storage catalog | Cannot use classic compute to query Databricks default-storage data | Use UC-enabled serverless compute |
| UC table grants | Same logical privileges; compatible access mode and runtime required | Same logical privileges; supported workload required |
| Cost controls | Compute policies, size, idle termination, job clusters | Serverless performance mode where applicable, warehouse scaling/auto-stop, usage tags, budgets (alerts) |

```mermaid
flowchart LR
  U[Authorized account group] --> UC[Unity Catalog privilege checks]
  UC --> A[AWS storage credential: IAM role]
  UC --> Z[Azure storage credential: Access Connector MI]
  A --> S[S3 approved location]
  Z --> D[ADLS Gen2 approved location]
  C[Classic compute: customer VPC/VNet] -->|cloud-specific private network path| S
  C -->|cloud-specific private network path| D
  N[Serverless compute: managed network] -->|supported NCC / storage access| S
  N -->|supported NCC / storage access| D
```

These are alternatives for separate cloud deployments, not a recommendation to connect the AWS lab to Azure or share a metastore across clouds. The diagram separates authorization from data movement; actual network paths depend on the deployment. Default-storage lab avoids both external storage paths.

## 11. Completion checklist and next lab

| Evidence | Expected | Status |
|---|---|---|
| Admin/non-admin login and membership | Distinct identities; ordinary user in verified group | Pending |
| Warehouse access | SELECT 1 succeeds | Re-verify |
| Managed storage/catalog creation | Four matching schemas and four populated tables per catalog; admin reads all | Re-verify |
| Runtime service principal | Workspace USER assignment; job runs as intended principal, gold read succeeds, payroll denied | Workspace assignment reported; job test pending |
| Negative baseline | Non-admin denied before grants | Pending |
| Least-privilege grant | Gold daily read succeeds; raw/prod/create/write/grant denied | Pending |
| Inheritance | Schema grant covers current/future tables; revoke removes only inherited path | Pending |
| Ownership/binding | Owner verified; second workspace test if available | Pending / Not Run |
| Revocation | Gold read denied; warehouse still works | Pending |
| Audit | UI evidence; relevant system records if available | Pending |

Keep the synthetic objects for the next ABAC exercise: governed tags, row filtering, column masking and separate identity tests. Restore the direct daily SELECT only if the next exercise requires it. For cleanup after all labs, confirm the catalogs contain only your disposable objects, have no dependents and are not existing project catalogs. Then as owner drop the four explicitly created tables (`bronze.transactions_raw`, `silver.transactions_clean`, `gold.daily_balances`, `restricted.payroll`) in each lab catalog, plus DEV-only temporary `gold.monthly_balances` and `gold.future_balances` if created. Drop the four empty schemas in each catalog and finally each empty lab catalog (avoid CASCADE). Do not drop automatically created system schemas; inspect other objects first. Remove only lab-specific job and temporary access assignments. Stop or allow auto-stop of the lab warehouse; never delete shared compute.

**Rehearsal answer:** First I verify the user is synced from Entra and assigned to the correct workspace. Then I give the user access to the approved SQL warehouse, but that does not grant data access. In Unity Catalog I grant the approved group USE CATALOG, USE SCHEMA and SELECT on the required gold table. I validate with an ordinary user, including denied raw and production queries and write attempts. I can revoke access independently of compute and prove the change in audit/query history. The same UC model works on AWS and Azure; the cloud storage identity and classic/serverless network path are what differ.

## Official references

- [Default storage and eligible serverless workspace requirements](https://docs.databricks.com/aws/en/storage/default-storage)
- [Create catalogs](https://docs.databricks.com/aws/en/catalogs/create-catalog) · [Create schemas](https://docs.databricks.com/aws/en/schemas/create-schema)
- [Manage privileges](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges) · [Securable objects and inheritance](https://docs.databricks.com/aws/en/data-governance/unity-catalog/securable-objects)
- [Workspace-catalog binding](https://docs.databricks.com/aws/en/data-governance/unity-catalog/access-control/workspace-catalog-binding) · [UC best practices](https://docs.databricks.com/aws/en/data-governance/unity-catalog/best-practices)
- [Account group membership SQL function](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_account_group_member)
- [Audit system table](https://docs.databricks.com/aws/en/admin/system-tables/audit-logs) · [Query history system table](https://docs.databricks.com/aws/en/admin/system-tables/query-history)
- [AWS object storage credential model](https://docs.databricks.com/aws/en/getting-started/starter-journey/access-your-data/cloud-object-storage/) · [AWS serverless networking](https://docs.databricks.com/aws/en/security/network/serverless-network-security)
- [Azure managed identities for UC](https://learn.microsoft.com/en-us/azure/databricks/connect/unity-catalog/cloud-storage/azure-managed-identities) · [Azure serverless private connectivity](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/serverless-private-link)
- [MERGE SQL reference](https://docs.databricks.com/aws/en/sql/language-manual/delta-merge-into) · [Manage service principals](https://docs.databricks.com/aws/en/admin/users-groups/manage-service-principals) · [Service principal roles](https://docs.databricks.com/aws/en/security/auth/access-control/service-principal-acl) · [Job execution privileges](https://docs.databricks.com/aws/en/jobs/privileges)
- [Next: official ABAC tutorial](https://docs.databricks.com/aws/en/data-governance/unity-catalog/abac/tutorial)
