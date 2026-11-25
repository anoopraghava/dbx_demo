# `dbx_demo` — Data Engineer Databricks Asset Bundle (DABs)

This repository contains the **Data Engineer** workloads deployed across `anoop-dev`, `anoop-test` (UAT), and `anoop-prod` using **Databricks Asset Bundles (DABs)**.

---

## Multi-Lane Target Mapping (`databricks.yml`)

| DAB Target | Databricks Workspace | Unity Catalog | Medallion Schemas | Service Principal |
| :--- | :--- | :--- | :--- | :--- |
| **`dev1`** *(default)* | `anoop-dev` | `product_dev1` (Stream 1) | `bronze`, `silver`, `gold` | `sp-anoop-dbx-dev` |
| **`dev2`** | `anoop-dev` | `product_dev2` (Stream 2) | `bronze`, `silver`, `gold` | `sp-anoop-dbx-dev` |
| **`uat1`** | `anoop-test` | `product_uat1` (Stream 1) | `bronze`, `silver`, `gold` | `sp-anoop-dbx-test` |
| **`uat2`** | `anoop-test` | `product_uat2` (Stream 2) | `bronze`, `silver`, `gold` | `sp-anoop-dbx-test` |
| **`prod`** | `anoop-prod` | `product_prod` (Single Stream) | `bronze`, `silver`, `gold` | `sp-anoop-dbx-prod` |

---

## Compute Options Included

1. **Serverless Compute (Default — `resources/product_serverless_job.job.yml`)**
   - Uses Databricks Serverless (`performance_target: STANDARD`) with zero cluster configuration.
2. **Optional Single-Node Classic Cluster (`resources/product_singlenode_job.job.yml`)**
   - Looks up the Platform Engineer's `policy_single_node_cheap` policy (`0 workers`, `Standard_DS3_v2`, `10 min` auto-termination).

---

## Validate, Deploy, and Run a Lane

```powershell
.\deploy_bundle.ps1 `
  -Target dev1 `
  -WorkspaceUrl "https://adb-7405607933695563.3.azuredatabricks.net" `
  -ClientId "5c5a783b-c49f-4609-b55d-081d34096b3e" `
  -ClientSecret "<sp-anoop-dbx-dev-secret>" `
  -TenantId "8a6c8507-4517-43f8-ac62-b30e2ab6e7cd" `
  -RunServerlessJob
```
