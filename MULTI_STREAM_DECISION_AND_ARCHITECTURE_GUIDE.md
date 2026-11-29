# Multi-Stream Databricks Architecture & Git Methodology Decision Guide

## 1. Foundational Decision: Two Separate Unity Catalogs per Environment vs. One Catalog with Additional Schemas

When designing our multi-stream (2-lane) Azure Databricks platform across **Development (`anoop-dev`)**, **UAT / Test (`anoop-test`)**, and **Production (`anoop-prod`)**, our first architectural decision was **how to isolate Stream 1 (Team 1) and Stream 2 (Team 2) in Unity Catalog**:

1. **Approach A (Chosen): Separate Unity Catalogs per Stream in Lower Environments**
   - **Development (`anoop-dev`)**: `product_dev1` (Stream 1) and `product_dev2` (Stream 2), each containing `bronze`, `silver`, and `gold`.
   - **UAT / Test (`anoop-test`)**: `product_uat1` (Stream 1) and `product_uat2` (Stream 2), each containing `bronze`, `silver`, and `gold`.
   - **Production (`anoop-prod`)**: `product_prod` (Single converged Production catalog), containing `bronze`, `silver`, and `gold`.
2. **Approach B (Rejected): A Single Catalog per Environment with Additional Suffixed Schemas**
   - Using one `product_dev` catalog containing `bronze1`, `bronze2`, `silver1`, `silver2`, `gold1`, `gold2` (and similarly in UAT), converging into `bronze`, `silver`, `gold` in `product_prod`.

We decided to use **two separate Unity Catalogs (`product_dev1` & `product_dev2`, `product_uat1` & `product_uat2`) instead of a single catalog with multiple schemas**, and then paired that catalog topology with **Option 1 (Lane-Specific GitHub Environment Branches)** to make the end-to-end multi-stream lifecycle work seamlessly.

---

### Why We Need Separate Catalogs: Complexities That Arise If You Use Additional Schemas (`bronze1` / `bronze2`) Inside One Catalog

If we had used a single catalog (`product_dev`) with suffixed schemas (`bronze1`, `bronze2`, `silver1`, `silver2`, `gold1`, `gold2`) instead of two separate catalogs (`product_dev1`, `product_dev2`), five major engineering complexities would arise:

| Dimension | Separate Catalogs (`product_dev1`, `product_dev2` → `product_prod`) | Single Catalog with Additional Schemas (`bronze1`/`bronze2` → `bronze`) |
| :--- | :--- | :--- |
| **1. Schema Name Invariance Across Environments** | **Schema names (`bronze`, `silver`, `gold`) are 100% invariant** across Dev, UAT, and Prod. Every notebook only needs a single `catalog` parameter:<br>``f"`{catalog}`.`bronze`.`product_category`"`` | **Schema names mutate across environments** (`bronze1` in Lane 1, `bronze2` in Lane 2, `bronze` in Prod). Every notebook, job YAML, and SQL query must parameterize `bronze_schema`, `silver_schema`, and `gold_schema` (or inject a `schema_suffix` into every schema reference). |
| **2. SQL Queries, Views & `USE CATALOG` Context** | Standard SQL and Spark queries can issue `USE CATALOG ${catalog};` and freely reference `bronze.table_a`, `silver.table_b`, and `gold.table_c` with zero code changes between Dev, UAT, and Prod. | `USE CATALOG` is no longer sufficient because a query joining `silver.orders` and `gold.customers` cannot use `USE SCHEMA` when multiple medallion layers are referenced in the same query. Every cross-layer SQL view breaks between Dev (`silver1`/`gold1`) and Prod (`silver`/`gold`). |
| **3. Governance, RBAC & Blast-Radius Isolation** | Unity Catalog's primary governance, lineage, and managed storage boundary is the **Catalog**. Stream 1 and Stream 2 have clean catalog-level grants (`ALL_PRIVILEGES` on `product_dev1` vs `product_dev2`) and zero risk of accidental cross-stream drops. | Permissions must be managed separately across `3 × N` schemas inside the same catalog (`bronze1`, `silver1`, `gold1`, `bronze2`, `silver2`, `gold2`), increasing Terraform IaC complexity and blast radius. |
| **4. BI Tools (Power BI / Tableau) & Semantic Models** | Downstream BI tools parameterize the **Catalog** name (`product_uat1` vs `product_uat2` vs `product_prod`) while keeping the schema fixed at `gold`. | BI reports cannot simply switch a catalog connection parameter to repoint between UAT Lane 1, UAT Lane 2, and Prod because the schema name itself changes (`gold1` vs `gold2` vs `gold`). |
| **5. Alignment with Databricks Asset Bundles (DABs)** | Maps cleanly to a single `--var="catalog=product_dev1"` override per bundle deployment. | Requires passing either 3 separate schema variables (`--var="bronze_schema=bronze1" --var="silver_schema=silver1" --var="gold_schema=gold1"`) or string-concatenation hacks (`bronze${var.stream_suffix}`) into every job task. |

---

## 2. The Business Requirements We Tested Against (`T0` → `T6`)

Once we established separate Unity Catalogs per stream (`product_dev1` / `product_dev2` and `product_uat1` / `product_uat2` converging into `product_prod`), our GitHub branching and Databricks Asset Bundle (DAB) deployment strategy had to satisfy **two real-world multi-stream requirements**:

1. **Requirement 1 — Upstream Bronze Schemas Differ Between Stream 1 and Stream 2 Before They Converge**:
   - At **`T0` (Baseline)**, all 5 catalogs start with 2 baseline tables:
     - `product_category` (**5 columns v1**: `category_id, category_name, department, is_active, updated_at`)
     - `product_inventory` (**7 columns v1**: `sku_id, product_name, category_id, stock_qty, unit_cost_aud, warehouse_code, last_counted_at`)
   - During **`T1–T4`**, upstream source systems land **different Bronze changes** in Stream 1 vs. Stream 2:
     - **Stream 1 Bronze (`product_dev1.bronze` & `product_uat1.bronze`)**:
       - `product_category` expands to **7 columns (v2)** (`+ parent_category_id`, `+ gst_rate_pct`).
       - `product_inventory` stays at **7 columns (v1)**.
       - `product_supplier` (**6 columns NEW**) is added exclusively in Stream 1.
     - **Stream 2 Bronze (`product_dev2.bronze` & `product_uat2.bronze`)**:
       - `product_category` stays at **5 columns (v1)** *(upstream has NOT upgraded `product_category` in Stream 2 yet!)*.
       - `product_inventory` expands to **10 columns (v2)** (`+ reserved_qty`, `+ currency_code`, `+ reorder_threshold`).
       - `product_discount_rules` (**7 columns NEW**) is added exclusively in Stream 2.
2. **Requirement 2 — Asynchronous Production Releases (One Team Releases to Production Without Waiting for the Other)**:
   - **Team 1** must be able to promote Stream 1 through Dev → UAT → Production (`main` / `product_prod`) at **`T4` (Release 1)** while **Team 2** is still developing/testing Stream 2 in Dev.
   - None of Team 2's in-flight code (`product_inventory` 10 cols or `product_discount_rules`) may leak into Production during Team 1's release.
   - Only after Team 1 is live in Production (`T5`) does Stream 1's Bronze schema converge into Stream 2's Bronze (`product_dev2.bronze` & `product_uat2.bronze`), allowing Team 2 to sync `main`, re-test all 4 tables in Dev and UAT, and release to Production at **`T6` (Release 2)**.

---

## 3. Comparison of the 3 GitHub Methodologies We Evaluated & Tested (Pros, Cons, and Exact Failure Points)

![Option 1: Lane-Specific Environment Branches](./images/option1_lane_branches.svg)
![Option 2: Classic Linear Promotion](./images/option2_linear_promotion.svg)
![Option 3: Hybrid Release Trains](./images/option3_hybrid_integration.svg)

---

### Method 1 — Option 2: Classic Linear Promotion (`feature/* → integration/team* → dev → test → main`)

In this model, both `integration/team1` and `integration/team2` merge into a single shared `dev` branch, which promotes linearly `dev → test → main`.

#### Pros
- Only 3 long-lived environment branches (`dev`, `test`, `main`).
- Familiar single-trunk promotion path for single-stream teams.

#### Cons & Exact Step Where It Fails
- **Fails at `T2` (Cross-Stream Schema Failure & 4-Job Pollution in `anoop-dev`)**:
  - When `integration/team1` and `integration/team2` both merge into the shared `dev` branch, `dev` contains **all 4 jobs** and Team 1's **7-column** `silver_product_category.ipynb`.
  - Deploying `dev` to Team 2's catalog (`product_dev2`) deploys all 4 jobs (including `team2_product_supplier_dev`, whose Bronze table does not exist in `product_dev2.bronze`) and overwrites `team2_product_category_dev` with the 7-column notebook—which immediately fails with `[UNRESOLVED_COLUMN.WITH_SUGGESTION] parent_category_id` against `product_dev2.bronze.product_category` (5 columns).
- **Fails at `T3` & `T4` (Blocks Independent Production Release)**:
  - Because Team 1's and Team 2's commits are already mixed together on `dev`, Team 1 **cannot** promote `dev → test → main` without deploying Team 2's unfinished Stream 2 code (`product_inventory` 10 cols + `product_discount_rules`) into UAT and Production.

---

### Method 2 — Option 3: Hybrid Release Trains with Shared `dev` and `test` Branches (`integration/team1` & `2` → Shared `dev` / Shared `test` / `main`)

We live-tested this model first. Each team maintained its own release train branch (`integration/team1` and `integration/team2`) that could merge directly to `main` for Production, **but** both teams merged into a single shared `dev` branch and a single shared `test` branch.

#### Pros
- Allows `integration/team1` to promote to `main` (Production) at `T5` without pulling Team 2's unmerged code into `main`.

#### Cons & Exact Steps Where It Failed During Our Live Testing
1. **Failed at `T2` / `T3` — Both Team 1 and Team 2 Received 4 Jobs in `anoop-dev`**:
   - Because GitHub Actions checked out the shared `dev` branch (after both `integration/team1` and `integration/team2` merged into `dev`) and deployed `dev` to both `product_dev1` (`team1`) and `product_dev2` (`team2`), **both teams saw 4 jobs in `anoop-dev`** (`team1` got `team1_product_discount_rules_dev` even though `product_dev1.bronze.product_discount_rules` didn't exist, and `team2` got `team2_product_supplier_dev` even though `product_dev2.bronze.product_supplier` didn't exist).
2. **Failed at `T2` / `T3` — Upstream Bronze Schema Mismatch on Shared `dev`**:
   - Because the shared `dev` branch had Team 1's updated 7-column `silver_product_category.ipynb`, deploying `dev` to Team 2 (`product_dev2`) updated `team2_product_category_dev` to expect 7 columns while `product_dev2.bronze.product_category` still only had 5 columns—breaking Team 2's `product_category` job in Dev!
   - *(Note: We also evaluated whether GitHub Actions on a push to `dev` could check out `integration/team1` and `integration/team2` instead of `dev`, and rejected it as a GitOps anti-pattern because the code deployed by a `dev` workflow would no longer match the commit SHA on the `dev` branch.)*
3. **Failed at `T3` & `T6` — Shared `test` Branch Bottleneck & Missing Dev Re-Test on Convergence**:
   - A single `test` branch cannot simultaneously test two diverged UAT catalogs (`product_uat1` vs `product_uat2`).
   - Furthermore, when Team 2 merged `main → integration/team2` after Release 1, pushing `integration/team2` only ran `bundle validate` and did not re-deploy to `anoop-dev` unless merged again into `dev`.

---

### Method 3 — Option 1 (Chosen Winner): Lane-Specific Environment Branches (`feature/team* → integration/team* → dev/team* → test/team* → main`)

In **Option 1**, every lower-environment Git branch maps **1-to-1** to its corresponding Unity Catalog:
- **Stream 1 (Team 1)**: `feature/team1_*` → `integration/team1` → **`dev/team1`** (`product_dev1`) → **`test/team1`** (`product_uat1`) → **`main`** (`product_prod`)
- **Stream 2 (Team 2)**: `feature/team2_*` → `integration/team2` → **`dev/team2`** (`product_dev2`) → **`test/team2`** (`product_uat2`) → **`main`** (`product_prod`)

![Option 1 Timeline](./images/multi_stream_timeline.svg)

#### Pros (Verified Live Across `T0` → `T6`)
- **Passed `T1` & `T2` — 1-to-1 Branch-to-Catalog Fidelity in `anoop-dev`**:
  - Pushing `dev/team1` triggers `deploy-dev-team1` and deploys strictly to `product_dev1` (3 jobs: `category` [7 cols], `inventory` [7 cols], `supplier` [6 cols]).
  - Pushing `dev/team2` triggers `deploy-dev-team2` and deploys strictly to `product_dev2` (3 jobs: `category` [5 cols!], `inventory` [10 cols!], `discount_rules` [7 cols!]).
  - Neither team gets 4 jobs during parallel development, and `team2_product_category_dev` continues running its 5-column notebook against `product_dev2.bronze.product_category` (5 cols) with **100% `SUCCESS`**.
- **Passed `T3` — Isolated Parallel UAT (`test/team1` & `test/team2`)**:
  - Team 1 promotes `dev/team1 → test/team1` (`product_uat1`) without touching `test/team2` (`product_uat2`). Both teams can even test in UAT simultaneously on different schemas.
- **Passed `T4` — Independent Production Release (`test/team1 → main`)**:
  - Team 1 merges `test/team1 → main` and goes live in `product_prod` (3 jobs: `product_category_prod` [7 cols], `product_inventory_prod` [7 cols], `product_supplier_prod` [6 cols]) without waiting for Team 2.
- **Passed `T5` & `T6` — Zero-Conflict Convergence & Full Regression Re-Test (`main → integration/team2 → dev/team2 → test/team2 → main`)**:
  - After Release 1, Stream 1's Bronze changes converge into `product_dev2.bronze` and `product_uat2.bronze`.
  - Team 2 merges `main → integration/team2` with **0 merge conflicts**, promotes `integration/team2 → dev/team2` to re-test all 4 converged jobs in `product_dev2`, promotes `dev/team2 → test/team2` to validate all 4 jobs in `product_uat2`, and merges `test/team2 → main` to release all 4 tables to `product_prod`.

#### Cons
- Maintains 7 long-lived branches (`integration/team1`, `integration/team2`, `dev/team1`, `dev/team2`, `test/team1`, `test/team2`, `main`) instead of 3.
- Requires the standard post-release reverse-merge (`main → integration/team2 → dev/team2`) after Release 1 so Team 2 re-tests with the new Production baseline before releasing Release 2.

---

### Summary Comparison Matrix

| Evaluation Criterion | **Option 1 (`dev/team*`, `test/team*`, `main`)** | Option 2 (Linear `dev → test → main`) | Option 3 (Shared `dev` & `test` + `integration/*`) |
| :--- | :---: | :---: | :---: |
| **1. Handles divergent upstream Bronze schemas in Stream 1 vs Stream 2 (`T1`–`T4`)** | **Pass** (1-to-1 branch-to-catalog) | **Fails at `T2`** (`team2_product_category_dev` crashes on 7c vs 5c) | **Fails at `T2`** (`team2_product_category_dev` crashes on 7c vs 5c) |
| **2. Each team only gets its own jobs in Dev (`3` jobs each, not `4`)** | **Pass** (`3` jobs on `team1`, `3` jobs on `team2`) | **Fails at `T2`** (`4` jobs deployed to both teams) | **Fails at `T2`** (`4` jobs deployed to both teams) |
| **3. Team 1 can release to Production (`main`) without waiting for Team 2 (`T4`)** | **Pass** (`test/team1 → main`) | **Fails at `T3`/`T4`** (Code mixed on `dev`) | **Pass** (`integration/team1 → main`) |
| **4. Both teams can run UAT in `anoop-test` simultaneously** | **Pass** (`test/team1` & `test/team2`) | **Fail** (Single `test` branch) | **Fail** (Single `test` branch) |
| **5. Clean Dev re-test after convergence (`T5`)** | **Pass** (`main → integration/team2 → dev/team2`) | N/A | **Awkward** (Requires re-merging into shared `dev`) |
| **6. Zero YAML/config merge conflicts on convergence (`T5`)** | **Pass** | **Pass** | **Pass** |

---

## 4. How Our DAB Configurations, Variables, and File Layout Made Option 1 Work with Zero Merge Conflicts

A branching strategy alone is not enough—if two teams edit the same YAML configuration files or overwrite each other's Databricks Asset Bundle (DAB) state in a shared workspace, deployments will still collide. The following **five configuration patterns** in `dbx_demo` made Option 1 work with **zero merge conflicts** and **zero workspace collisions**:

### 1. The "Zero-Touch" Static [databricks.yml](./databricks.yml) with `team`, `job_prefix`, and `catalog` Variables

Developers **never** edit [databricks.yml](./databricks.yml) on feature, integration, dev, or test branches. Instead, `databricks.yml` stays 100% identical across every branch and is parameterized through three variables:

```yaml
variables:
  team:
    description: "Stream / team identifier (team1 or team2) used to isolate bundle state and job names in shared Dev/Test workspaces."
    default: "team1"
  job_prefix:
    description: "Prefix prepended to job names (set to '${var.team}_' in dev/test, and '' in prod so prod jobs have no team prefix)."
    default: "${var.team}_"
  catalog:
    description: "Target Unity Catalog name (e.g. product_dev1, product_dev2, product_uat1, product_uat2, product_prod)."
    default: "product_dev1"
```

- **State Isolation via Per-Team `root_path` in Shared Workspaces (`anoop-dev` and `anoop-test`)**:
  - In `targets.dev` and `targets.test`, `root_path` embeds `${var.team}`:
    ```yaml
    root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${var.team}/dev
    ```
  - Because `sp-anoop-dbx-dev` deploys `dev/team1` to `.../team1/dev` and `dev/team2` to `.../team2/dev`, **Team 1's deployment never touches or deletes Team 2's jobs** even though both run inside `anoop-dev` under the same Service Principal!
- **Clean Production Job Names via `job_prefix: ""` in `targets.prod`**:
  - In `dev` and `test`, `job_prefix` defaults to `"${var.team}_"`, producing `team1_product_category_dev` and `team2_product_category_dev`.
  - In `targets.prod`, we override `job_prefix: ""`:
    ```yaml
    targets:
      prod:
        mode: production
        workspace:
          host: https://adb-7405607744472199.19.azuredatabricks.net
          root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/prod
        variables:
          job_prefix: ""
          catalog: "product_prod"
    ```
  - This ensures Production jobs in `anoop-prod` are named `product_category_prod`, `product_inventory_prod`, `product_supplier_prod`, and `product_discount_rules_prod`—**with no `team1_` or `team2_` prefix**.

### 2. Modular One-File-Per-Table Job Definitions (`resources/<table>.job.yml`)

In [databricks.yml](./databricks.yml), we load all job definitions via a wildcard include:
```yaml
include:
  - resources/*.yml
```
And inside [resources/](./resources/), every table owns its own dedicated `.job.yml` file:
- [resources/product_category.job.yml](./resources/product_category.job.yml)
- [resources/product_inventory.job.yml](./resources/product_inventory.job.yml)
- [resources/product_supplier.job.yml](./resources/product_supplier.job.yml) *(Added by Team 1 at `T1`)*
- [resources/product_discount_rules.job.yml](./resources/product_discount_rules.job.yml) *(Added by Team 2 at `T2`)*

Because Team 1 created `product_supplier.job.yml` and Team 2 created `product_discount_rules.job.yml` instead of editing a single monolithic `jobs.yml` file, **merging `main → integration/team2` at `T5` produced zero YAML merge conflicts**.

### 3. Numbered Medallion Layer Folders (`01_bronze`, `02_silver`, `03_gold`) & Explicit Column Selection

Under [src/](./src/), notebooks are organized by medallion layer and named after the target table they write:
- `src/01_bronze/` *(Platform Team Bronze seeding reference)*
- `src/02_silver/silver_<table_name>.ipynb` *(Reads `<catalog>.bronze.<table>` → writes `<catalog>.silver.<table>`)*
- `src/03_gold/gold_<table_name>.ipynb` *(Reads `<catalog>.silver.<table>` → writes `<catalog>.gold.<table>`)*

Every notebook receives `catalog` from its job task's `base_parameters: catalog: "${var.catalog}"` and uses an **explicit `.select(...)` column list** rather than `SELECT *`:
- When Team 1 upgraded `product_category` (5 → 7 cols) and added `product_supplier` (6 cols), Team 1 only touched `silver_product_category.ipynb`, `gold_product_category.ipynb`, `silver_product_supplier.ipynb`, and `gold_product_supplier.ipynb`.
- When Team 2 upgraded `product_inventory` (7 → 10 cols) and added `product_discount_rules` (7 cols), Team 2 only touched `silver_product_inventory.ipynb`, `gold_product_inventory.ipynb`, `silver_product_discount_rules.ipynb`, and `gold_product_discount_rules.ipynb`.
- Zero files overlapped during the `T5` convergence merge (`main → integration/team2`).

### 4. 1-to-1 Branch-to-Catalog Routing in GitHub Actions ([.github/workflows/deploy.yml](./.github/workflows/deploy.yml))

In [.github/workflows/deploy.yml](./.github/workflows/deploy.yml), each of the 5 environment branches triggers its own dedicated deployment job authenticated with that environment's Microsoft Entra ID Service Principal:

| Git Branch Push | GitHub Actions Job | CLI Command Executed by GitHub Actions | Service Principal |
| :--- | :--- | :--- | :--- |
| **`dev/team1`** | `deploy-dev-team1` | `databricks bundle deploy -t dev --var="team=team1" --var="catalog=product_dev1"` | `sp-anoop-dbx-dev` |
| **`dev/team2`** | `deploy-dev-team2` | `databricks bundle deploy -t dev --var="team=team2" --var="catalog=product_dev2"` | `sp-anoop-dbx-dev` |
| **`test/team1`** | `deploy-test-team1` | `databricks bundle deploy -t test --var="team=team1" --var="catalog=product_uat1"` | `sp-anoop-dbx-test` |
| **`test/team2`** | `deploy-test-team2` | `databricks bundle deploy -t test --var="team=team2" --var="catalog=product_uat2"` | `sp-anoop-dbx-test` |
| **`main`** | `deploy-prod` | `databricks bundle deploy -t prod --var="catalog=product_prod"` | `sp-anoop-dbx-prod` |

### 5. Fast Serverless Execution (`performance_target: PERFORMANCE_OPTIMIZED`)

Every job YAML specifies `performance_target: PERFORMANCE_OPTIMIZED` on Serverless compute, reducing two-task (`silver → gold`) job run times from 4–6 minutes (`STANDARD` mode) down to **~20–40 seconds**, making iterative multi-stream testing and CI/CD validation fast and responsive.
