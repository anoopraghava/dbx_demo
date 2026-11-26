# Upstream Bronze Evolution & Multi-Stream Testing Timeline

This document explains **what changes upstream in the Bronze layer**, **how Stream 1 and Stream 2 diverge**, and **the chronological timeline (`T0` through `T6`)** of how Team 1 and Team 2 develop, test in parallel, and release to Production at different times.

![Multi-Stream Testing and Release Timeline](./images/multi_stream_timeline.svg)

---

## 1. Environment & Stream Topology

In our company, the **Platform Team** ingests raw source data into the `bronze` schema (`01_bronze`), while **Data Engineering Teams (Team 1 and Team 2)** own the notebooks that populate the `silver` (`02_silver`) and `gold` (`03_gold`) schemas.

To allow two project squads to work in parallel without blocking each other's releases, the lower environments (`anoop-dev` and `anoop-test`) have **two parallel streams (catalogs)**, whereas Production (`anoop-prod`) has a **single unified stream (catalog)**:

| Environment | Databricks Workspace | Stream 1 (Team 1 Lane) | Stream 2 (Team 2 Lane) | Single Production Lane |
| :--- | :--- | :--- | :--- | :--- |
| **Development** | `anoop-dev` | **`product_dev1`**<br>(`bronze`, `silver`, `gold`) | **`product_dev2`**<br>(`bronze`, `silver`, `gold`) | — |
| **UAT / Test** | `anoop-test` | **`product_uat1`**<br>(`bronze`, `silver`, `gold`) | **`product_uat2`**<br>(`bronze`, `silver`, `gold`) | — |
| **Production** | `anoop-prod` | — | — | **`product_prod`**<br>(`bronze`, `silver`, `gold`) |

---

## 2. Chronological Walkthrough (`T0` → `T6`)

### `T0` (Day 1) — Current Baseline: All Streams & Production Are Identical

At `T0`, before any new project work begins, **Stream 1 (`product_dev1`, `product_uat1`), Stream 2 (`product_dev2`, `product_uat2`), and Production (`product_prod`) have the exact same 2 baseline tables and schemas** across `bronze`, `silver`, and `gold`:

1. **`product_category` (Baseline v1 — 5 Columns)**:
   - `category_id`, `category_name`, `department`, `is_active`, `updated_at`
   - Notebooks on `main`: `src/02_silver/silver_product_category.ipynb` & `src/03_gold/gold_product_category.ipynb`
   - Job on `main`: `resources/product_category.job.yml`
2. **`product_inventory` (Baseline v1 — 7 Columns)**:
   - `sku_id`, `product_name`, `category_id`, `stock_qty`, `unit_cost_aud`, `warehouse_code`, `last_counted_at`
   - Notebooks on `main`: `src/02_silver/silver_product_inventory.ipynb` & `src/03_gold/gold_product_inventory.ipynb`
   - Job on `main`: `resources/product_inventory.job.yml`

At `T0`, all 5 Git branches (`main`, `dev`, `test`, `integration/team1`, `integration/team2`) start from this exact same baseline commit.

---

### `T1` (Day 3) — Upstream Change #1 Lands in Stream 1 Bronze; Team 1 Picks It Up

On Day 3, the upstream Merchandising & Vendor source systems introduce changes for **Project 1 (Supply Chain & Tax Hierarchy)**. The Platform Team lands these upstream changes into **Stream 1 Bronze (`product_dev1.bronze` and `product_uat1.bronze`)**:

- **Upstream Change 1A — Schema Evolution on `bronze.product_category` (5 → 7 Columns)**:
  - Two new columns are added upstream: **`parent_category_id`** (`STRING`) and **`gst_rate_pct`** (`DOUBLE`), along with a new category row (`CAT-05` `"Smart Office Collaboration"`).
- **Upstream Change 1B — Brand-New Table `bronze.product_supplier` (6 Columns)**:
  - A new table (`supplier_id`, `supplier_name`, `country`, `primary_category_id`, `lead_time_days`, `reliability_score`) lands in `product_dev1.bronze` and `product_uat1.bronze`.

#### How Team 1 Responds Downstream (`feature/team1-*` → `integration/team1`):
- Team 1 updates `src/02_silver/silver_product_category.ipynb` and `src/03_gold/gold_product_category.ipynb` to include `"parent_category_id"` and `"gst_rate_pct"` in `.select(...)`.
- Team 1 creates `src/02_silver/silver_product_supplier.ipynb`, `src/03_gold/gold_product_supplier.ipynb`, and `resources/product_supplier.job.yml` to propagate `product_supplier` into Silver and Gold.
- Team 1 merges its feature branch into **`integration/team1`**.

---

### `T2` (Day 5) — Parallel Upstream Change #2 Lands in Stream 2 Bronze; Team 2 Picks It Up

Meanwhile, on Day 5 (while Team 1 is still working), the upstream Warehouse & Promotions systems introduce changes for **Project 2 (Multi-Currency Inventory & Promotional Discounts)**. The Platform Team lands these changes into **Stream 2 Bronze (`product_dev2.bronze` and `product_uat2.bronze`)**:

- **Upstream Change 2A — Schema Evolution on `bronze.product_inventory` (7 → 10 Columns)**:
  - Three new columns are added upstream: **`reserved_qty`** (`INT`), **`currency_code`** (`STRING`), and **`reorder_threshold`** (`INT`), along with multi-currency (`AUD`, `NZD`, `USD`) rows and a new SKU (`SKU-106`).
- **Upstream Change 2B — Brand-New Table `bronze.product_discount_rules` (7 Columns)**:
  - A new table (`rule_id`, `category_id`, `promo_code`, `discount_pct`, `min_order_qty`, `valid_from`, `valid_to`) lands in `product_dev2.bronze` and `product_uat2.bronze`.

#### How Team 2 Responds Downstream in Parallel (`feature/team2-*` → `integration/team2`):
- Team 2 updates `src/02_silver/silver_product_inventory.ipynb` and `src/03_gold/gold_product_inventory.ipynb` to include `"reserved_qty"`, `"currency_code"`, and `"reorder_threshold"` in `.select(...)`.
- Team 2 creates `src/02_silver/silver_product_discount_rules.ipynb`, `src/03_gold/gold_product_discount_rules.ipynb`, and `resources/product_discount_rules.job.yml`.
- Team 2 merges its feature branch into **`integration/team2`**.

---

### `T3` (Day 8) — Parallel Integration Testing in `dev` (`anoop-dev`)

On Day 8, both `integration/team1` and `integration/team2` merge into the shared **`dev`** branch:

1. **In GitHub (`dev` branch)**:
   - Because Team 1 modified `*_product_category.ipynb` + added `*_product_supplier.*`, while Team 2 modified `*_product_inventory.ipynb` + added `*_product_discount_rules.*` (and neither edited `databricks.yml`), **Git merges both integration branches into `dev` with zero conflicts and zero overwrites**.
2. **In Databricks (`anoop-dev`)**:
   - GitHub Actions deploys both streams in parallel using `sp-anoop-dbx-dev`:
     - **Stream 1 (`team1` → `product_dev1`)**: Runs `team1_product_category_dev` (7 cols), `team1_product_inventory_dev`, and `team1_product_supplier_dev` (6 cols).
     - **Stream 2 (`team2` → `product_dev2`)**: Runs `team2_product_category_dev`, `team2_product_inventory_dev` (10 cols), and `team2_product_discount_rules_dev` (7 cols).

---

### `T4` (Day 12) — Release 1: Team 1 Goes to UAT (`test`) and Production (`main`) First

On Day 12, **Team 1's Supply Chain & Tax Hierarchy project is signed off for Production release**, while **Team 2's Inventory & Discounts project is still under business review in Dev** and must **not** go to Production yet.

1. **Promotion to UAT (`integration/team1` → `test`)**:
   - Team 1 merges **`integration/team1`** (not `dev`!) into `test`.
   - `test` receives **only Team 1's changes** (`product_category` 7 cols + `product_supplier` 6 cols) and validates against `product_uat1` in `anoop-test`.
2. **Promotion to Production (`integration/team1` → `main`)**:
   - Platform Team promotes Stream 1's Bronze changes to `product_prod.bronze`.
   - Team 1 merges **`integration/team1`** into `main`.
   - GitHub Actions (`sp-anoop-dbx-prod`) deploys `main` to `anoop-prod` (`product_prod`), creating/updating `product_category_prod`, `product_inventory_prod`, and `product_supplier_prod` (with no `team1_` prefix in Prod).
   - **Production now has Team 1's release live, while Team 2's unfinished code never left `dev` and `integration/team2`.**

---

### `T5` (Day 14) — Post-Release Sync: Team 1's Production Code Merges into `integration/team2`

On Day 14, now that Team 1's code is live in Production (`main`), **Team 2 syncs `main` into `integration/team2`** before Team 2 prepares for its own UAT/Prod release:

```powershell
git checkout integration/team2
git merge main --no-edit
```

- This brings Team 1's live Production code (`product_category` 7-column v2 + `product_supplier` notebooks and job) into `integration/team2` alongside Team 2's `product_inventory` 10-column v2 + `product_discount_rules` notebooks and job.
- Because the files are separated by output table name, the merge completes cleanly with zero conflicts.

---

### `T6` (Day 18) — Release 2: Team 2 Promotes to UAT (`test`) and Production (`main`)

On Day 18, Team 2 receives business sign-off:

1. **Promotion to UAT (`integration/team2` → `test`)**:
   - Team 2 merges `integration/team2` into `test` and validates against `product_uat2` in `anoop-test`.
2. **Promotion to Production (`integration/team2` → `main`)**:
   - Platform Team promotes Stream 2's Bronze changes (`product_inventory` 10 cols + `product_discount_rules` 7 cols) to `product_prod.bronze`.
   - Team 2 merges `integration/team2` into `main`.
   - GitHub Actions (`sp-anoop-dbx-prod`) deploys `main` to `anoop-prod` (`product_prod`).
   - **Production (`main` and `product_prod`) now runs all 4 tables (`product_category` v2, `product_inventory` v2, `product_supplier`, and `product_discount_rules`) with zero overwrites.**

---

## 3. Complete Schema & Table Evolution Matrix (`T0` → `T6`)

| Table Name | `T0` Baseline (All Catalogs) | `T1–T3` Stream 1 (`product_dev1` / `product_uat1`) | `T2–T3` Stream 2 (`product_dev2` / `product_uat2`) | `T4` Production Release 1 (`product_prod` — Team 1 Live) | `T6` Production Release 2 (`product_prod` — Both Teams Live) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`product_category`** | **5 cols (v1)**<br>`category_id`<br>`category_name`<br>`department`<br>`is_active`<br>`updated_at` | **7 cols (v2 - Team 1)**<br>`+ parent_category_id`<br>`+ gst_rate_pct` | **5 cols (v1)**<br>*(Bronze has 7c; Silver/Gold on Team 2 branch still v1 until T5 sync)* | **7 cols (v2 - Team 1)**<br>`+ parent_category_id`<br>`+ gst_rate_pct` | **7 cols (v2)**<br>`+ parent_category_id`<br>`+ gst_rate_pct` |
| **`product_inventory`** | **7 cols (v1)**<br>`sku_id`<br>`product_name`<br>`category_id`<br>`stock_qty`<br>`unit_cost_aud`<br>`warehouse_code`<br>`last_counted_at` | **7 cols (v1)**<br>*(Unchanged in Stream 1)* | **10 cols (v2 - Team 2)**<br>`+ reserved_qty`<br>`+ currency_code`<br>`+ reorder_threshold` | **7 cols (v1)**<br>*(Team 2 not in Prod yet)* | **10 cols (v2 - Team 2)**<br>`+ reserved_qty`<br>`+ currency_code`<br>`+ reorder_threshold` |
| **`product_supplier`** | *(Does not exist)* | **6 cols (NEW - Team 1)**<br>`supplier_id`<br>`supplier_name`<br>`country`<br>`primary_category_id`<br>`lead_time_days`<br>`reliability_score` | *(Not in Stream 2)* | **6 cols (NEW - Team 1)** | **6 cols** |
| **`product_discount_rules`** | *(Does not exist)* | *(Not in Stream 1)* | **7 cols (NEW - Team 2)**<br>`rule_id`<br>`category_id`<br>`promo_code`<br>`discount_pct`<br>`min_order_qty`<br>`valid_from`<br>`valid_to` | *(Does not exist — Team 2 not in Prod yet)* | **7 cols (NEW - Team 2)** |
