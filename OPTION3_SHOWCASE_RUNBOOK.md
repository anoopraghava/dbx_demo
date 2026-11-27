# Option 1 Showcase Runbook: Step-by-Step Team Execution Guide

This runbook documents the complete, step-by-step showcase for **Option 1 (`feature/team* → integration/team* → dev/team* → test/team* → main`)**, where:
1. **Stream 1 Bronze (`product_dev1.bronze`, `product_uat1.bronze`)** and **Stream 2 Bronze (`product_dev2.bronze`, `product_uat2.bronze`)** have different schemas before they converge.
2. **Team 1 goes all the way to Production (`main`) first**, without waiting for Team 2.
3. **Once Team 1 is in Production**, Stream 1 converges into Stream 2 (`main → integration/team2 → dev/team2`), re-tests on `product_dev2`, and then promotes `dev/team2 → test/team2 → main`.

![Option 1 Architecture](./images/option1_lane_branches.svg)
![Option 1 Timeline](./images/multi_stream_timeline.svg)

---

## 1. Repository & GitHub Branch Architecture

### A. Folder Layout in `dbx_demo/`
```text
dbx_demo/
├── databricks.yml                                      # Static config (NEVER edited by feature teams)
├── .github/workflows/deploy.yml                        # Deploys dev/team1, dev/team2, test/team1, test/team2, main
├── resources/                                          # One Job YAML per table (0 YAML merge conflicts)
│   ├── product_category.job.yml                        #   Baseline (5 cols -> Team 1 updates to 7 cols)
│   ├── product_inventory.job.yml                       #   Baseline (7 cols -> Team 2 updates to 10 cols)
│   ├── product_supplier.job.yml                        #   Added by Team 1 (6 cols)
│   └── product_discount_rules.job.yml                  #   Added by Team 2 (7 cols)
└── src/
    ├── 01_bronze/                                      # Platform Team Bronze reference
    ├── 02_silver/                                      # Silver notebooks (named silver_<table>.ipynb)
    │   ├── silver_product_category.ipynb
    │   ├── silver_product_inventory.ipynb
    │   ├── silver_product_supplier.ipynb               #   Added by Team 1
    │   └── silver_product_discount_rules.ipynb         #   Added by Team 2
    └── 03_gold/                                        # Gold notebooks (named gold_<table>.ipynb)
        ├── gold_product_category.ipynb
        ├── gold_product_inventory.ipynb
        ├── gold_product_supplier.ipynb                 #   Added by Team 1
        └── gold_product_discount_rules.ipynb           #   Added by Team 2
```

### B. 1-to-1 Branch-to-Catalog Mapping in GitHub Actions (`.github/workflows/deploy.yml`)

| Git Branch | Triggered GitHub Actions Job | Service Principal Used | Target Workspace & Catalog | Job Name Prefix |
| :--- | :--- | :--- | :--- | :--- |
| **`dev/team1`** | `deploy-dev-team1` | `sp-anoop-dbx-dev` | `anoop-dev` → **`product_dev1`** | `team1_` |
| **`dev/team2`** | `deploy-dev-team2` | `sp-anoop-dbx-dev` | `anoop-dev` → **`product_dev2`** | `team2_` |
| **`test/team1`** | `deploy-test-team1` | `sp-anoop-dbx-test` | `anoop-test` → **`product_uat1`** | `team1_` |
| **`test/team2`** | `deploy-test-team2` | `sp-anoop-dbx-test` | `anoop-test` → **`product_uat2`** | `team2_` |
| **`main`** | `deploy-prod` | `sp-anoop-dbx-prod` | `anoop-prod` → **`product_prod`** | *(None — e.g. `product_category_prod`)* |

---

## 2. Step-by-Step Showcase Execution (`T0` → `T6`)

### `T0`: Initial Baseline State
At `T0`, all branches (`main`, `integration/team1`, `integration/team2`, `dev/team1`, `dev/team2`, `test/team1`, `test/team2`) start at the `T0` baseline:
- **In `product_dev1`, `product_dev2`, `product_uat1`, `product_uat2`, and `product_prod`**:
  - `silver` and `gold` have only the 2 baseline v1 tables: `product_category` (**5 cols**) and `product_inventory` (**7 cols**).
- **In `bronze` (Upstream changes already landed by Platform Team in lower environments)**:
  - **`product_dev1.bronze` & `product_uat1.bronze` (Stream 1)**: `product_category` (**7 cols v2**), `product_inventory` (**7 cols v1**), `product_supplier` (**6 cols NEW**).
  - **`product_dev2.bronze` & `product_uat2.bronze` (Stream 2)**: `product_category` (**5 cols v1**), `product_inventory` (**10 cols v2**), `product_discount_rules` (**7 cols NEW**).
  - **`product_prod.bronze` (Prod)**: `product_category` (**5 cols v1**), `product_inventory` (**7 cols v1**).

---

### `T1`: Team 1 Develops Stream 1 Changes & Promotes to `dev/team1` (`product_dev1`)

1. **Feature to Integration (`feature/team1-supplier-and-category → integration/team1`)**:
   - Team 1 branches `feature/team1-supplier-and-category` from `integration/team1`.
   - Updates `02_silver/silver_product_category.ipynb` & `03_gold/gold_product_category.ipynb` to select **7 columns** (`+ "parent_category_id"`, `+ "gst_rate_pct"`).
   - Creates `02_silver/silver_product_supplier.ipynb`, `03_gold/gold_product_supplier.ipynb`, and `resources/product_supplier.job.yml` (**6 columns**).
   - Merges `feature/team1-supplier-and-category` into **`integration/team1`**.
2. **Integration to Dev (`integration/team1 → dev/team1`)**:
   ```powershell
   git checkout dev/team1
   git merge integration/team1 --no-edit
   git push origin dev/team1
   ```
3. **What to Showcase in `anoop-dev` at `T1`**:
   - GitHub Actions deploys **`dev/team1`** strictly to **`product_dev1`**.
   - Team 1 has **3 jobs** (`team1_product_category_dev`, `team1_product_inventory_dev`, `team1_product_supplier_dev`).
   - Running Team 1's jobs updates `product_dev1.silver` & `gold` to: `product_category (7 cols)`, `product_inventory (7 cols)`, `product_supplier (6 cols)`.
   - **Team 2 (`product_dev2`) is completely untouched** (still 2 jobs: `product_category (5 cols)`, `product_inventory (7 cols)`).

---

### `T2`: Team 2 Develops Stream 2 Changes in Parallel & Promotes to `dev/team2` (`product_dev2`)

1. **Feature to Integration (`feature/team2-discounts-and-inventory → integration/team2`)**:
   - Team 2 branches `feature/team2-discounts-and-inventory` from `integration/team2`.
   - Updates `02_silver/silver_product_inventory.ipynb` & `03_gold/gold_product_inventory.ipynb` to select **10 columns** (`+ "reserved_qty"`, `+ "currency_code"`, `+ "reorder_threshold"`).
   - Creates `02_silver/silver_product_discount_rules.ipynb`, `03_gold/gold_product_discount_rules.ipynb`, and `resources/product_discount_rules.job.yml` (**7 columns**).
   - Merges `feature/team2-discounts-and-inventory` into **`integration/team2`**.
2. **Integration to Dev (`integration/team2 → dev/team2`)**:
   ```powershell
   git checkout dev/team2
   git merge integration/team2 --no-edit
   git push origin dev/team2
   ```
3. **What to Showcase in `anoop-dev` at `T2`**:
   - GitHub Actions deploys **`dev/team2`** strictly to **`product_dev2`**.
   - Team 2 has **3 jobs** (`team2_product_category_dev`, `team2_product_inventory_dev`, `team2_product_discount_rules_dev`).
   - Notice that `team2_product_category_dev` still selects **5 columns** (matching `product_dev2.bronze.product_category`'s 5 columns!), while `team2_product_inventory_dev` selects **10 columns** and `team2_product_discount_rules_dev` selects **7 columns**!
   - **Zero jobs fail in either lane because `dev/team1` and `dev/team2` each match their own stream's Bronze catalog!**

---

### `T3`: Team 1 Promotes `dev/team1 → test/team1` (UAT on `product_uat1`)

```powershell
git checkout test/team1
git merge dev/team1 --no-edit
git push origin test/team1
```
- GitHub Actions deploys `test/team1` to `anoop-test` (`product_uat1`).
- Team 1 runs and verifies `team1_product_category_test` (7 cols) and `team1_product_supplier_test` (6 cols) in `product_uat1.silver` & `gold`.

---

### `T4`: Release 1 — Team 1 Promotes `test/team1 → main` (Production on `product_prod`)

1. **Platform Team Promotes Stream 1 Bronze to `product_prod.bronze`**:
   - `product_prod.bronze` receives Stream 1's `product_category` (7 cols) and `product_supplier` (6 cols), while `product_inventory` remains 7 cols (v1).
2. **Team 1 Merges `test/team1 → main`**:
   ```powershell
   git checkout main
   git merge test/team1 --no-edit
   git push origin main
   ```
3. **What to Showcase in `anoop-prod` at `T4`**:
   - GitHub Actions deploys `main` to `anoop-prod` (`product_prod`).
   - Production now has **3 jobs** (no `team1_` prefix): `product_category_prod`, `product_inventory_prod`, `product_supplier_prod`.
   - `product_prod.silver` & `gold` now have `product_category (7 cols)`, `product_inventory (7 cols v1)`, and `product_supplier (6 cols)`.
   - **Team 1 went to Production without waiting for Team 2, and none of Team 2's code leaked into Production!**

---

### `T5`: Convergence — Stream 1 Converges into Stream 2 & Team 2 Syncs `main → integration/team2 → dev/team2`

1. **Upstream Bronze Convergence (`product_dev2.bronze` & `product_uat2.bronze`)**:
   - Now that Stream 1 is live in Production, the Platform Team syncs Stream 1's Bronze changes (`product_category` 7 cols + `product_supplier` 6 cols) into `product_dev2.bronze` and `product_uat2.bronze`.
2. **Downstream Code Sync (`main → integration/team2 → dev/team2`)**:
   ```powershell
   git checkout integration/team2
   git merge main --no-edit
   git push origin integration/team2

   git checkout dev/team2
   git merge integration/team2 --no-edit
   git push origin dev/team2
   ```
3. **What to Showcase at `T5`**:
   - `git merge main` into `integration/team2` succeeds with **0 merge conflicts**.
   - Pushing `dev/team2` deploys all **4 jobs** (`team2_product_category_dev` [7 cols], `team2_product_inventory_dev` [10 cols], `team2_product_supplier_dev` [6 cols], `team2_product_discount_rules_dev` [7 cols]) to `product_dev2`, where Team 2 re-tests the combined codebase in Dev!

---

### `T6`: Release 2 — Team 2 Promotes `dev/team2 → test/team2 → main`

1. **Promote to UAT (`dev/team2 → test/team2`)**:
   ```powershell
   git checkout test/team2
   git merge dev/team2 --no-edit
   git push origin test/team2
   ```
2. **Promote to Production (`test/team2 → main`)**:
   - Platform Team promotes Stream 2's Bronze changes (`product_inventory` 10 cols + `product_discount_rules` 7 cols) to `product_prod.bronze`.
   - Team 2 merges `test/team2` into `main`:
     ```powershell
     git checkout main
     git merge test/team2 --no-edit
     git push origin main
     ```
3. **Final State in Production (`product_prod` & `main`) at `T6`**:
   - Production (`anoop-prod`) now runs all **4 jobs** (`product_category_prod`, `product_inventory_prod`, `product_supplier_prod`, `product_discount_rules_prod`).
   - `product_prod.silver` & `gold` contain all **4 tables** on their latest schemas (`product_category` 7 cols, `product_inventory` 10 cols, `product_supplier` 6 cols, `product_discount_rules` 7 cols).
