# Upstream Bronze Evolution & Option 1 Multi-Stream Testing Timeline

This document explains **how Stream 1 and Stream 2 differ in the Bronze layer itself before converging**, and walks through the **chronological timeline (`T0` through `T6`)** using **Option 1 (`feature/team* → integration/team* → dev/team* → test/team* → main`)**.

![Option 1 Multi-Stream Testing and Release Timeline](./images/multi_stream_timeline.svg)

---

## 1. 1-to-1 Mapping Between Git Branches and Unity Catalogs (Option 1)

Because Stream 1 and Stream 2 have **different upstream Bronze schemas** for a period of time before converging, **Option 1** gives each stream its own dedicated Dev and Test branches in GitHub that map **1-to-1** to the 5 Unity Catalogs:

| Environment | Databricks Workspace | Stream 1 (Team 1 Pipeline) | Stream 2 (Team 2 Pipeline) | Single Production Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **Feature Branch** | Local CLI (`--profile anoop-dev`) | `feature/team1_*` | `feature/team2_*` | — |
| **Integration Branch** | Team integration train | `integration/team1` | `integration/team2` | — |
| **Development** | `anoop-dev` (`sp-anoop-dbx-dev`) | **`dev/team1` ↔ `product_dev1`** | **`dev/team2` ↔ `product_dev2`** | — |
| **UAT / Test** | `anoop-test` (`sp-anoop-dbx-test`) | **`test/team1` ↔ `product_uat1`** | **`test/team2` ↔ `product_uat2`** | — |
| **Production** | `anoop-prod` (`sp-anoop-dbx-prod`) | — | — | **`main` ↔ `product_prod`** |

---

## 2. How Stream 1 Bronze and Stream 2 Bronze Differ Before Convergence

Before Team 1 and Team 2 start (`T0`), all catalogs have the same 2 baseline tables (`product_category` with 5 columns, `product_inventory` with 7 columns). Then two separate upstream source changes land in the lower environments:

| Bronze Table | `T0` Production Baseline (`product_prod.bronze`) | `T1–T4` Stream 1 Bronze (`product_dev1.bronze` & `product_uat1.bronze`) | `T2–T4` Stream 2 Bronze (`product_dev2.bronze` & `product_uat2.bronze`) |
| :--- | :--- | :--- | :--- |
| **`bronze.product_category`** | **5 columns (v1)**<br>`category_id`, `category_name`, `department`, `is_active`, `updated_at` | **7 columns (v2 — Changed in Stream 1!)**<br>Adds **`parent_category_id`** and **`gst_rate_pct`** | **5 columns (v1 — Unchanged in Stream 2!)**<br>`category_id`, `category_name`, `department`, `is_active`, `updated_at` |
| **`bronze.product_inventory`** | **7 columns (v1)**<br>`sku_id`, `product_name`, `category_id`, `stock_qty`, `unit_cost_aud`, `warehouse_code`, `last_counted_at` | **7 columns (v1 — Unchanged in Stream 1!)**<br>`sku_id`, `product_name`, `category_id`, `stock_qty`, `unit_cost_aud`, `warehouse_code`, `last_counted_at` | **10 columns (v2 — Changed in Stream 2!)**<br>Adds **`reserved_qty`**, **`currency_code`**, and **`reorder_threshold`** |
| **`bronze.product_supplier`** | *(Does not exist)* | **6 columns (NEW — Exclusive to Stream 1!)** | *(Does not exist in Stream 2)* |
| **`bronze.product_discount_rules`** | *(Does not exist)* | *(Does not exist in Stream 1)* | **7 columns (NEW — Exclusive to Stream 2!)** |

---

## 3. Chronological Walkthrough (`T0` → `T6`)

### `T0` (Day 1) — Current Baseline: All Branches & Environments Start Identical
- All 7 branches (`main`, `integration/team1`, `integration/team2`, `dev/team1`, `dev/team2`, `test/team1`, `test/team2`) start at the `T0` baseline commit:
  - `product_category` (**5 cols v1**)
  - `product_inventory` (**7 cols v1**)
- In `anoop-dev`, `team1` has 2 jobs (`team1_product_category_dev`, `team1_product_inventory_dev`) and `team2` has 2 jobs (`team2_product_category_dev`, `team2_product_inventory_dev`).

---

### `T1` (Day 3) — Upstream Stream 1 Changes Land; Team 1 Deploys to `dev/team1` (`product_dev1`)
- **Upstream Stream 1 (`product_dev1.bronze` & `product_uat1.bronze`)**: `product_category` expands from 5 → **7 columns**, `product_supplier` (**6 columns**) is added, and `product_inventory` remains **7 columns (v1)**.
- **Team 1 Downstream (`feature/team1-* → integration/team1 → dev/team1`)**:
  1. Team 1 updates `02_silver/silver_product_category.ipynb` and `03_gold/gold_product_category.ipynb` (5 → 7 cols).
  2. Team 1 adds `02_silver/silver_product_supplier.ipynb`, `03_gold/gold_product_supplier.ipynb`, and `resources/product_supplier.job.yml`.
  3. Team 1 merges `feature/team1-* → integration/team1`, then merges **`integration/team1 → dev/team1`**.
- **Result in `anoop-dev` at `T1`**:
  - GitHub Actions (`deploy-dev-team1`) deploys **`dev/team1`** strictly to **`product_dev1`**.
  - Team 1 now has **3 jobs** in `anoop-dev` (`team1_product_category_dev`, `team1_product_inventory_dev`, `team1_product_supplier_dev`).
  - **Team 2 (`dev/team2` / `product_dev2`) is 100% untouched** (still at its 2 baseline v1 jobs!).

---

### `T2` (Day 5) — Parallel Upstream Stream 2 Changes Land; Team 2 Deploys to `dev/team2` (`product_dev2`)
- **Upstream Stream 2 (`product_dev2.bronze` & `product_uat2.bronze`)**: `product_inventory` expands from 7 → **10 columns**, `product_discount_rules` (**7 columns**) is added, and `product_category` remains **5 columns (v1)**.
- **Team 2 Downstream (`feature/team2-* → integration/team2 → dev/team2`)**:
  1. Team 2 updates `02_silver/silver_product_inventory.ipynb` and `03_gold/gold_product_inventory.ipynb` (7 → 10 cols).
  2. Team 2 adds `02_silver/silver_product_discount_rules.ipynb`, `03_gold/gold_product_discount_rules.ipynb`, and `resources/product_discount_rules.job.yml`.
  3. Team 2 merges `feature/team2-* → integration/team2`, then merges **`integration/team2 → dev/team2`**.
- **Result in `anoop-dev` at `T2`**:
  - GitHub Actions (`deploy-dev-team2`) deploys **`dev/team2`** strictly to **`product_dev2`**.
  - Team 2 now has **3 jobs** in `anoop-dev` (`team2_product_category_dev` [5 cols!], `team2_product_inventory_dev` [10 cols!], `team2_product_discount_rules_dev` [7 cols!]).
  - **Every single job in both `product_dev1` (3 jobs) and `product_dev2` (3 jobs) matches its own upstream Bronze catalog 100% and runs with zero errors!**

---

### `T3` (Day 9) — Team 1 Promotes `dev/team1 → test/team1` (UAT on `product_uat1`)
- Team 1 finishes Dev testing and merges **`dev/team1 → test/team1`**.
- GitHub Actions (`deploy-test-team1`) deploys Team 1's 3 jobs to `anoop-test` targeting **`product_uat1`**.
- Team 1 runs UAT validation on `product_uat1.silver` and `product_uat1.gold` (`product_category` 7 cols, `product_inventory` 7 cols, `product_supplier` 6 cols).

---

### `T4` (Day 12) — Release 1: Team 1 Promotes `test/team1 → main` (Production on `product_prod`)
- Team 1 passes UAT and is approved to go to Production **without waiting for Team 2**:
  1. Platform Team promotes Stream 1's Bronze changes (`product_category` 7 cols + `product_supplier` 6 cols) to `product_prod.bronze`.
  2. Team 1 merges **`test/team1 → main`**.
  3. GitHub Actions (`deploy-prod`) deploys `main` to `anoop-prod` targeting **`product_prod`** (creating `product_category_prod`, `product_inventory_prod`, and `product_supplier_prod` with no `team1_` prefix).
- **Result in Production (`product_prod`) at `T4`**:
  - `product_category` (7 cols v2), `product_inventory` (7 cols v1), and `product_supplier` (6 cols) are live in `product_prod.silver` and `product_prod.gold`!
  - Team 2's unfinished Stream 2 work (`product_inventory` 10 cols + `product_discount_rules`) was never touched and remains isolated in `dev/team2`.

---

### `T5` (Day 14) — Convergence: Stream 1 Bronze Converges into Stream 2 & Team 2 Syncs `main → integration/team2 → dev/team2`
Now that Team 1's changes are live in Production (`main`):
1. **Upstream Bronze Convergence**: The Platform Team syncs the new Production Bronze baseline (`product_category` 7 cols + `product_supplier` 6 cols) into Stream 2's Bronze (`product_dev2.bronze` and `product_uat2.bronze`). Now `product_dev2.bronze` and `product_uat2.bronze` have **all 4 tables** (`product_category` 7 cols, `product_inventory` 10 cols, `product_supplier` 6 cols, `product_discount_rules` 7 cols).
2. **Downstream Code Convergence & Re-Test in Dev (`dev/team2`)**:
   - Team 2 merges `main` into `integration/team2`, and then merges `integration/team2` into **`dev/team2`**:
     ```powershell
     git checkout integration/team2
     git merge main --no-edit
     git push origin integration/team2

     git checkout dev/team2
     git merge integration/team2 --no-edit
     git push origin dev/team2
     ```
   - GitHub Actions (`deploy-dev-team2`) deploys the converged 4-table bundle to **`product_dev2`**, where Team 2 re-tests all 4 jobs in `anoop-dev` before going to UAT!

---

### `T6` (Day 18) — Release 2: Team 2 Promotes `dev/team2 → test/team2 → main`
1. **UAT (`dev/team2 → test/team2`)**: Team 2 merges `dev/team2` into `test/team2`, deploying and validating all 4 jobs against `product_uat2` in `anoop-test`.
2. **Production (`test/team2 → main`)**:
   - Platform Team promotes Stream 2's Bronze changes (`product_inventory` 10 cols + `product_discount_rules` 7 cols) to `product_prod.bronze`.
   - Team 2 merges **`test/team2 → main`**.
   - GitHub Actions (`deploy-prod`) deploys all 4 jobs (`product_category_prod`, `product_inventory_prod`, `product_supplier_prod`, `product_discount_rules_prod`) to `anoop-prod` (`product_prod`).
   - **All 4 tables (`product_category` 7c, `product_inventory` 10c, `product_supplier` 6c, `product_discount_rules` 7c) are now live in Production!**
