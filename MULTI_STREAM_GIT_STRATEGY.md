# Multi-Stream (2-Lane) Git Branching & Databricks Asset Bundle (DAB) Strategy

## 1. Problem Statement: The Multi-Stream Enterprise Challenge

In our enterprise Databricks architecture, the Platform Team provisions a **Multi-Lane (Multi-Stream) Unity Catalog topology**:

- **Development (`anoop-dev`)**: Two parallel catalogs — **`product_dev1`** (Lane 1 / Stream 1) and **`product_dev2`** (Lane 2 / Stream 2), each with `bronze`, `silver`, and `gold` schemas.
- **UAT / Test (`anoop-test`)**: Two parallel catalogs — **`product_uat1`** (Lane 1 / Stream 1) and **`product_uat2`** (Lane 2 / Stream 2), each with `bronze`, `silver`, and `gold` schemas.
- **Production (`anoop-prod`)**: A **single** production catalog — **`product_prod`** with `bronze`, `silver`, and `gold` schemas.

Two data engineering squads (**Team 1** on Stream 1, **Team 2** on Stream 2) develop simultaneously in the same repository (`dbx_demo`).

### The Two Real-World Constraints That Govern Our Architecture

1. **Constraint 1 — Upstream Bronze Schemas Differ Between Streams Before They Converge**:
   For a period of time during development and UAT, **Stream 1 Bronze (`product_dev1.bronze` / `product_uat1.bronze`)** and **Stream 2 Bronze (`product_dev2.bronze` / `product_uat2.bronze`)** have **different schemas and different tables**:
   - In **Stream 1 Bronze**: `product_category` has **7 columns** (upstream added `parent_category_id`, `gst_rate_pct`), `product_inventory` still has **7 baseline columns**, and `product_supplier` (**6 columns**) exists exclusively in Stream 1.
   - In **Stream 2 Bronze**: `product_category` still has **5 baseline columns**, `product_inventory` has **10 columns** (upstream added `reserved_qty`, `currency_code`, `reorder_threshold`), and `product_discount_rules` (**7 columns**) exists exclusively in Stream 2.
2. **Constraint 2 — Asynchronous Production Releases (One Team Goes to Prod Without Waiting for the Other)**:
   Both teams never release to Production at the exact same time. **Team 1 must be able to promote its work through Dev → UAT → Production (`main`) while Team 2 is still testing in Dev or UAT.** Once Team 1 is live in Production (and the upstream Bronze changes converge), Team 2 pulls Production (`main`) into its integration branch, re-tests in Dev and UAT, and then releases to Production.

---

## 2. Evaluation of the 3 Git Branching & Promotion Options

### Option 1 (Recommended): Lane-Specific Environment Branches (`feature/team*` → `integration/team*` → `dev/team*` → `test/team*` → `main`)

In this model, every lower-environment Git branch maps **1-to-1** to its corresponding Unity Catalog (`dev/team1 ↔ product_dev1`, `dev/team2 ↔ product_dev2`, `test/team1 ↔ product_uat1`, `test/team2 ↔ product_uat2`, and `main ↔ product_prod`).

![Option 1: Lane-Specific Environment Branches](./images/option1_lane_branches.svg)

#### Pros
- **1-to-1 Alignment Between Git Branches and Unity Catalogs**:
  - `dev/team1` deploys strictly to `product_dev1` (only Team 1's 3 jobs and Stream 1's 7-column `product_category` + 7-column `product_inventory`).
  - `dev/team2` deploys strictly to `product_dev2` (only Team 2's 3 jobs and Stream 2's 5-column `product_category` + 10-column `product_inventory`).
  - Neither team ever gets the other team's unmerged 4th job or fails due to upstream column mismatches while Stream 1 and Stream 2 Bronze schemas differ.
- **Both Teams Can Be in UAT (`test/team1` and `test/team2`) Simultaneously**:
  - Team 1 validates `test/team1` against `product_uat1` while Team 2 validates `test/team2` against `product_uat2` without interfering with each other.
- **Clean Linear Promotion per Team (`integration/team1 → dev/team1 → test/team1 → main`)**:
  - Team 1 promotes all the way to Production (`main`) without waiting for Team 2.
  - Once Team 1 is live on `main` (and Stream 1's Bronze changes converge into Stream 2's Bronze), Team 2 syncs `main → integration/team2`, promotes `integration/team2 → dev/team2 → test/team2 → main`, and releases cleanly.
- **Zero Merge Conflicts When Combined with Our Modular File Structure**:
  - Because we organize notebooks by layer (`01_bronze/`, `02_silver/`, `03_gold/`) and output table name (`silver_<table>.ipynb`), define one job YAML per table (`resources/<table>.job.yml`), and keep `databricks.yml` 100% static, merging `main → integration/team2` produces zero config or YAML conflicts.

#### Cons
- **Requires Post-Release Sync (`main → integration/team2`)**: After Team 1 releases to `main`, Team 2 must merge `main` into `integration/team2` and re-test on `dev/team2` before promoting to `test/team2` and `main` (which is standard engineering discipline).

---

### Option 2: Classic Linear Promotion (`feature/*` → `integration/team*` → `dev` → `test` → `main`)

In this model, both `integration/team1` and `integration/team2` merge into a single shared `dev` branch, and releases promote linearly (`dev → test → main`).

![Option 2: Classic Linear Promotion](./images/option2_linear_promotion.svg)

#### Pros
- Only 3 environment branches (`dev`, `test`, `main`).

#### Cons
- **Fails Constraint #1 (Divergent Upstream Bronze Schemas)**: Merging both teams into one `dev` branch deploys Team 1's 7-column `product_category` notebook to `product_dev2` (where Bronze only has 5 columns!) and deploys all 4 jobs to both teams.
- **Fails Constraint #2 (Cannot Release One Team Independently)**: Because `dev` merges directly to `test` and `main`, Team 1 cannot go to Production without taking Team 2's unfinished `dev` work with it.

---

### Option 3: Hybrid Release Trains with Shared `dev` and `test` Branches (`integration/team1` & `2` → `dev` / `test` / `main`)

In this model, `integration/team1` and `integration/team2` merge into a shared `dev` branch and a shared `test` branch, while promoting from `integration/teamX` to `main`.

![Option 3: Hybrid Release Trains](./images/option3_hybrid_integration.svg)

#### Pros
- Allows `integration/team1` to promote to `main` ahead of `integration/team2`.

#### Cons
- **Fails Constraint #1 on Shared `dev` and `test` Branches**: Because `dev` is still a single shared branch holding both teams' merged code, deploying `dev` to `product_dev1` and `product_dev2` while their upstream Bronze schemas differ causes `team1` and `team2` to each receive all 4 jobs—and causes `team2_product_category_dev` to fail against `product_dev2.bronze.product_category` (5 cols) when Team 1 updates `silver_product_category.ipynb` to 7 cols!
- **Single `test` Branch Bottleneck**: Both teams cannot test diverged upstream schemas in UAT (`test`) at the same time.

---

## 3. Conclusion: Why Option 1 Is the Best Fit for Your Case

| Requirement | **Option 1 (`dev/team1`, `dev/team2`, `test/team1`, `test/team2`, `main`)** | Option 2 (Linear `dev → test → main`) | Option 3 (Shared `dev` & `test` + `integration/*`) |
| :--- | :---: | :---: | :---: |
| **1. Handles different upstream Bronze schemas in Stream 1 vs. Stream 2 before convergence** | **Yes (1-to-1 branch-to-catalog)** | No | **No** (Shared `dev` breaks when upstream schemas differ) |
| **2. Each team only sees its own jobs in `anoop-dev` and `anoop-test` (3 jobs, not 4)** | **Yes** | No (4 jobs on both) | **No** (4 jobs on both in `dev`) |
| **3. Team 1 can go to Production (`main`) without waiting for Team 2** | **Yes** | No | Yes |
| **4. Both teams can test in UAT (`anoop-test`) simultaneously** | **Yes (`test/team1` & `test/team2`)** | No | No (single `test` branch) |
| **5. Zero config/YAML conflicts when syncing `main → integration/team2`** | **Yes (via static `databricks.yml` & per-table files)** | Yes | Yes |

**Conclusion:**
Because **(1) Upstream Bronze schemas in Stream 1 and Stream 2 genuinely differ for a period of time before converging**, and **(2) One team must go to Production without waiting for the other**, **Option 1** is the only architecture where every Git environment branch (`dev/team1`, `dev/team2`, `test/team1`, `test/team2`, `main`) matches the exact schema of its target Unity Catalog (`product_dev1`, `product_dev2`, `product_uat1`, `product_uat2`, `product_prod`) at every point in time.

---

## 4. Team Operating Model: How to Manage `databricks.yml` and Code Without Conflicts in Option 1

### Rule 1: The "Zero-Touch `databricks.yml`" Rule

**Teams must NEVER edit `databricks.yml` on feature, integration, dev, or test branches.**
[databricks.yml](./databricks.yml) uses `${var.team}`, `${var.job_prefix}`, and `${var.catalog}` so it remains **100% identical across all branches**:

- **In `dev` (`dev/team1` and `dev/team2`)**:
  - `root_path` isolates each team's DAB state: `/Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${var.team}/dev`
  - `job_prefix` is `"${var.team}_"` → jobs are named `team1_product_category_dev` and `team2_product_category_dev`.
- **In `test` (`test/team1` and `test/team2`)**:
  - `root_path` isolates each team's UAT DAB state: `/Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${var.team}/test`
  - `job_prefix` is `"${var.team}_"` → jobs are named `team1_product_category_test` and `team2_product_category_test`.
- **In `prod` (`main`)**:
  - `root_path` is a single unified Production location: `/Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/prod`
  - `job_prefix` is `""` (empty) → jobs are named `product_category_prod`, `product_inventory_prod`, etc. (no `team1_` prefix in Production!).

### Rule 2: Organize by Numbered Layer Folders (`01_bronze`, `02_silver`, `03_gold`) & One Job YAML per Table

- **Notebooks (`src/`)**:
  - `src/01_bronze/` *(Platform Team reference)*
  - `src/02_silver/silver_<table_name>.ipynb` *(Explicitly lists columns in `.select(...)` from `bronze.<table>` → writes `silver.<table>`)*
  - `src/03_gold/gold_<table_name>.ipynb` *(Explicitly lists columns in `.select(...)` from `silver.<table>` → writes `gold.<table>`)*
- **Job Definitions (`resources/`)**:
  - One `.job.yml` file per table (`product_category.job.yml`, `product_inventory.job.yml`, `product_supplier.job.yml`, `product_discount_rules.job.yml`).
  - When Team 1 adds `product_supplier.job.yml` and Team 2 adds `product_discount_rules.job.yml`, neither team edits an existing YAML file.

### Rule 3: End-to-End Promotion & Convergence Workflow

1. **Team 1 Pipeline (Stream 1)**:
   `feature/team1_*` → `integration/team1` → **`dev/team1`** (`product_dev1`) → **`test/team1`** (`product_uat1`) → **`main`** (`product_prod`)
2. **Team 2 Pipeline (Stream 2, developing in parallel)**:
   `feature/team2_*` → `integration/team2` → **`dev/team2`** (`product_dev2`)
3. **Convergence After Team 1 Releases to `main` (Prod)**:
   - Platform Team converges Stream 1's Bronze changes into Stream 2's Bronze (`product_dev2.bronze` & `product_uat2.bronze`).
   - Team 2 merges **`main → integration/team2`**, then promotes **`integration/team2 → dev/team2`** (re-testing on `product_dev2`), **`dev/team2 → test/team2`** (`product_uat2`), and **`test/team2 → main`** (`product_prod`).
