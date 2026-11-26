# End-to-End Multi-Stream Showcase Runbook (Option 3)

This document walks step by step through a concrete, end-to-end enterprise scenario using **Option 3 (Parameterized `databricks.yml` + Per-Team Integration Branches `integration/team1` & `integration/team2`)**, organized with numbered Medallion layer directories (`01_bronze`, `02_silver`, `03_gold`) and per-table job definitions.

![End-to-End Multi-Stream Showcase](./images/option3_end_to_end_showcase.svg)

---

## 1. Repository & Folder Organization (Designed for Zero Friction)

To prevent multi-team collisions across notebooks, job definitions, and documentation, the repository is organized into four clean areas:

```text
dbx_demo/
├── databricks.yml                                      # 1. Static bundle config (NEVER edited by feature teams)
├── .github/
│   └── workflows/
│       └── deploy.yml                                  # 2. Automated CI/CD (Service Principals for dev, test, main)
├── resources/                                          # 3. One Job YAML per table/pipeline (prevents YAML merge conflicts!)
│   ├── product_category.job.yml                        #    Chains silver_product_category -> gold_product_category
│   ├── product_inventory.job.yml                       #    Chains silver_product_inventory -> gold_product_inventory
│   ├── product_supplier.job.yml                        #    Added by Team 1 (new file = 0 conflict)
│   └── product_discount_rules.job.yml                  #    Added by Team 2 (new file = 0 conflict)
├── src/                                                # 4. Numbered Medallion layer folders + output-table file names
│   ├── 01_bronze/                                      #    Bronze layer notebooks (Platform Team / reference)
│   │   ├── bronze_product_category.ipynb
│   │   ├── bronze_product_inventory.ipynb
│   │   ├── bronze_product_supplier.ipynb               #    Stream 1 upstream table
│   │   └── bronze_product_discount_rules.ipynb         #    Stream 2 upstream table
│   ├── 02_silver/                                      #    Silver layer notebooks (named silver_<table>.ipynb)
│   │   ├── silver_product_category.ipynb
│   │   ├── silver_product_inventory.ipynb
│   │   ├── silver_product_supplier.ipynb               #    Added by Team 1
│   │   └── silver_product_discount_rules.ipynb         #    Added by Team 2
│   └── 03_gold/                                        #    Gold layer notebooks (named gold_<table>.ipynb)
│       ├── gold_product_category.ipynb
│       ├── gold_product_inventory.ipynb
│       ├── gold_product_supplier.ipynb                 #    Added by Team 1
│       └── gold_product_discount_rules.ipynb           #    Added by Team 2
└── docs/                                               # 5. Architecture & Showcase documentation
    ├── MULTI_STREAM_GIT_STRATEGY.md
    ├── OPTION3_SHOWCASE_RUNBOOK.md
    └── images/
```

### Why This Folder Structure Eliminates Team Collisions

1. **`src/01_bronze/`, `src/02_silver/`, `src/03_gold/` with `<layer>_<table_name>.ipynb`**:
   - Folders sort naturally in every IDE (`01_bronze` → `02_silver` → `03_gold`), following the exact data lineage direction.
   - Because every notebook is named after the **output table** it produces (`silver_product_category.ipynb`, `gold_product_category.ipynb`), a `git status` or Pull Request diff immediately shows which exact table and layer a team is touching.
2. **One Job YAML per Table in `resources/` (`resources/<table_name>.job.yml`)**:
   - A common hidden conflict point in DAB projects is putting all tasks into one giant `resources/medallion_job.job.yml` file—when Team 1 adds a task at the bottom and Team 2 adds a different task at the bottom, Git flags a YAML merge conflict.
   - Because `databricks.yml` uses `include: - resources/*.yml`, splitting `resources/` into **one `.job.yml` file per table** (`product_category.job.yml`, `product_inventory.job.yml`, `product_supplier.job.yml`, `product_discount_rules.job.yml`) means adding a new table pipeline is 100% additive (new files only, zero edits to existing YAML files).
3. **Static `databricks.yml`**:
   - Uses `${var.team}` in `dev` and `test` `root_path` (`.../.bundle/${bundle.name}/${var.team}/${bundle.target}`) and omits `${var.team}` in `prod` (`.../.bundle/${bundle.name}/prod`). Neither team ever edits `databricks.yml`.

---

## 2. The End-to-End Scenario: Upstream Bronze Changes + Two Teams Releasing at Different Times

### Starting Baseline in Production (`main` & `product_prod`)
In Production (`product_prod`), only the two core tables exist:
- **`01_bronze` (`product_prod.bronze`)**: `bronze.product_category` and `bronze.product_inventory`.
- **Downstream Code on `main`**:
  - `src/02_silver/silver_product_category.ipynb` & `src/03_gold/gold_product_category.ipynb` (`resources/product_category.job.yml`)
  - `src/02_silver/silver_product_inventory.ipynb` & `src/03_gold/gold_product_inventory.ipynb` (`resources/product_inventory.job.yml`)

---

### Upstream Changes in `01_bronze` (Landed by Platform Team in Lower Environments)

Two parallel business initiatives start in Dev (`anoop-dev`) and UAT (`anoop-test`):

1. **Stream 1 Upstream Bronze Changes (`product_dev1.bronze` & `product_uat1.bronze`)**:
   - **Schema Evolution on `bronze.product_category`** (`01_bronze/bronze_product_category.ipynb`): Upstream source adds a new column to `product_category`.
   - **New Table `bronze.product_supplier`** (`01_bronze/bronze_product_supplier.ipynb`): Platform Team lands the new supplier table in Stream 1 (`product_dev1.bronze` and `product_uat1.bronze`).
2. **Stream 2 Upstream Bronze Changes (`product_dev2.bronze` & `product_uat2.bronze`)**:
   - **Schema Evolution on `bronze.product_inventory`** (`01_bronze/bronze_product_inventory.ipynb`): Upstream source adds `available_qty`, `reserved_qty`, `currency_code`, and `reorder_threshold` to `product_inventory`.
   - **New Table `bronze.product_discount_rules`** (`01_bronze/bronze_product_discount_rules.ipynb`): Platform Team lands the new discount rules table in Stream 2 (`product_dev2.bronze` and `product_uat2.bronze`).

---

## 3. Step-by-Step Team Execution Walkthrough

### Step 1: Initialize the Integration Branches from `main`
At the start of the sprint, both teams create their integration branches from `main`:

```powershell
git checkout main
git checkout -b integration/team1
git push -u origin integration/team1

git checkout main
git checkout -b integration/team2
git push -u origin integration/team2
```

---

### Step 2: Team 1 Develops Downstream Changes for Stream 1 (`feature/team1-* → integration/team1`)
To consume the Stream 1 upstream Bronze changes in `product_dev1.bronze`:
1. Team 1 branches **`feature/team1-supplier-and-category`** from `integration/team1`.
2. Team 1 updates/creates only the files for its tables (simple copy from `bronze → silver` and `silver → gold`):
   - **Modified:**
     - `src/02_silver/silver_product_category.ipynb`
     - `src/03_gold/gold_product_category.ipynb`
   - **Added (New Files):**
     - `src/02_silver/silver_product_supplier.ipynb`
     - `src/03_gold/gold_product_supplier.ipynb`
     - `resources/product_supplier.job.yml`
3. Team 1 validates and tests locally from the feature branch using their personal CLI profile (`--profile anoop-dev --var="team=team1" --var="catalog=product_dev1"`), then destroys the personal deployment (`databricks bundle destroy`).
4. Team 1 merges the feature branch into **`integration/team1`**:
   ```powershell
   git checkout integration/team1
   git merge feature/team1-supplier-and-category --no-edit
   git push origin integration/team1
   ```

---

### Step 3: Team 2 Develops Downstream Changes for Stream 2 (`feature/team2-* → integration/team2`)
In parallel, to consume the Stream 2 upstream Bronze changes in `product_dev2.bronze`:
1. Team 2 branches **`feature/team2-discounts-and-inventory`** from `integration/team2`.
2. Team 2 updates/creates only the files for its tables:
   - **Modified:**
     - `src/02_silver/silver_product_inventory.ipynb`
     - `src/03_gold/gold_product_inventory.ipynb`
   - **Added (New Files):**
     - `src/02_silver/silver_product_discount_rules.ipynb`
     - `src/03_gold/gold_product_discount_rules.ipynb`
     - `resources/product_discount_rules.job.yml`
3. Team 2 validates and tests locally using `--profile anoop-dev --var="team=team2" --var="catalog=product_dev2"`, then destroys the personal deployment.
4. Team 2 merges the feature branch into **`integration/team2`**:
   ```powershell
   git checkout integration/team2
   git merge feature/team2-discounts-and-inventory --no-edit
   git push origin integration/team2
   ```

---

### Step 4: Both Teams Merge into `dev` (Continuous Integration in `anoop-dev`)
Both teams merge their integration branches into the shared **`dev`** branch:

```powershell
git checkout dev
git merge integration/team1 --no-edit
git merge integration/team2 --no-edit
git push origin dev
```

#### What Happens on GitHub and in Databricks (`anoop-dev`):
1. **Zero Overwrites & Zero Conflicts in Git (`dev` branch)**:
   - Look at the files touched by each team:
     - **Team 1**: `*_product_category.ipynb`, `*_product_supplier.ipynb`, `resources/product_supplier.job.yml`
     - **Team 2**: `*_product_inventory.ipynb`, `*_product_discount_rules.ipynb`, `resources/product_discount_rules.job.yml`
   - Not a single file path overlaps. Both teams' notebooks and job definitions coexist cleanly on `dev`.
2. **Parallel Job Deployment in `anoop-dev`**:
   - Pushing `dev` triggers GitHub Actions (`sp-anoop-dbx-dev`), deploying:
     - **Lane 1 (`.../.bundle/product_data_platform/team1/dev`)** → writes to `product_dev1.silver` & `product_dev1.gold`.
     - **Lane 2 (`.../.bundle/product_data_platform/team2/dev`)** → writes to `product_dev2.silver` & `product_dev2.gold`.

---

### Step 5: Release 1 — Team 1 Goes to UAT (`test`) and Production (`main`) FIRST
Business decides **Team 1 (Stream 1)** must go live to Production today, while **Team 2 (Stream 2)** remains in `dev`.

1. **Team 1 Promotes `integration/team1` → `test` (UAT)**:
   ```powershell
   git checkout test
   git merge integration/team1 --no-edit
   git push origin test
   ```
   - Because we merged **`integration/team1`** (not `dev`) into `test`, only Team 1's `product_category` updates and `product_supplier` files are on `test`. Team 2's `product_inventory` and `product_discount_rules` changes are **not** on `test`.
   - GitHub Actions (`sp-anoop-dbx-test`) deploys to `anoop-test` (`product_uat1`).

2. **Platform Team Promotes Stream 1 Bronze to `product_prod.bronze` & Team 1 Promotes `integration/team1` → `main` (Prod)**:
   - Platform Team applies Stream 1's upstream Bronze changes (`bronze.product_category` new column + `bronze.product_supplier`) to `product_prod.bronze`.
   - Team 1 merges **`integration/team1` → `main`**:
     ```powershell
     git checkout main
     git merge integration/team1 --no-edit
     git push origin main
     ```
   - GitHub Actions (`sp-anoop-dbx-prod`) deploys `main` to the single Production bundle location (`.../.bundle/product_data_platform/prod` → `product_prod`).

---

### Step 6: Sync Team 1's Production Code into Team 2's Integration Branch (`main → integration/team2`)
Now that Team 1's code is live in Production (`main`), **Team 2 merges `main` into `integration/team2`** before Team 2 promotes to UAT (`test`) or Production (`main`):

```powershell
git checkout integration/team2
git merge main --no-edit
git push origin integration/team2
```

- `integration/team2` now has Team 1's live Production files (`*_product_category.ipynb` + `*_product_supplier.ipynb` + `resources/product_supplier.job.yml`) alongside Team 2's files (`*_product_inventory.ipynb` + `*_product_discount_rules.ipynb` + `resources/product_discount_rules.job.yml`).
- Because the files are modularized by layer (`02_silver/`, `03_gold/`) and table name (`resources/<table>.job.yml`), `git merge main` finishes with **zero merge conflicts**.

---

### Step 7: Release 2 — Team 2 Promotes to UAT (`test`) and Production (`main`)
Once Team 2 completes validation:

1. **Team 2 Promotes `integration/team2` → `test` (UAT)**:
   ```powershell
   git checkout test
   git merge integration/team2 --no-edit
   git push origin test
   ```
2. **Platform Team Promotes Stream 2 Bronze to `product_prod.bronze` & Team 2 Promotes `integration/team2` → `main` (Prod)**:
   ```powershell
   git checkout main
   git merge integration/team2 --no-edit
   git push origin main
   ```
   - Production (`main` and `product_prod`) now runs the complete combined baseline + Team 1 (Release 1) + Team 2 (Release 2) without a single overwrite or rollback.

---

## 4. End-to-End File State Summary Across Branches

| Stage | Git Action | Files on `dev` | Files on `test` (UAT) | Files on `main` (Prod) |
| :--- | :--- | :--- | :--- | :--- |
| **Start** | Baseline initialized | `product_category` (v1)<br>`product_inventory` (v1) | `product_category` (v1)<br>`product_inventory` (v1) | `product_category` (v1)<br>`product_inventory` (v1) |
| **Parallel Dev** | `integration/team1 → dev`<br>`integration/team2 → dev` | `product_category` **(v2 - Team 1)**<br>`product_supplier` **(NEW - Team 1)**<br>`product_inventory` **(v2 - Team 2)**<br>`product_discount_rules` **(NEW - Team 2)** | `product_category` (v1)<br>`product_inventory` (v1) | `product_category` (v1)<br>`product_inventory` (v1) |
| **Release 1 (Team 1 First)** | `integration/team1 → test`<br>`integration/team1 → main` | Baseline + Team 1 + Team 2 | `product_category` **(v2 - Team 1)**<br>`product_supplier` **(NEW - Team 1)**<br>`product_inventory` (v1) | `product_category` **(v2 - Team 1)**<br>`product_supplier` **(NEW - Team 1)**<br>`product_inventory` (v1) |
| **Post-Release Sync** | `main → integration/team2` | Baseline + Team 1 + Team 2 | Baseline + Team 1 | Baseline + Team 1 |
| **Release 2 (Team 2 Second)** | `integration/team2 → test`<br>`integration/team2 → main` | Baseline + Team 1 + Team 2 | **All 4 Tables (v2)** | **All 4 Tables (v2)** |
