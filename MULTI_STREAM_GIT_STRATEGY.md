# Multi-Stream (2-Lane) Git Branching & Databricks Asset Bundle (DAB) Strategy

## 1. Problem Statement: The Multi-Stream Enterprise Challenge

In our enterprise Databricks architecture, the Platform Team provisions a **Multi-Lane (Multi-Stream) Unity Catalog topology**:

- **Development (`anoop-dev`)**: Two parallel catalogs — **`product_dev1`** (Lane 1 / Stream 1) and **`product_dev2`** (Lane 2 / Stream 2), each with `bronze`, `silver`, and `gold` schemas.
- **UAT / Test (`anoop-test`)**: Two parallel catalogs — **`product_uat1`** (Lane 1 / Stream 1) and **`product_uat2`** (Lane 2 / Stream 2), each with `bronze`, `silver`, and `gold` schemas.
- **Production (`anoop-prod`)**: A **single** production catalog — **`product_prod`** with `bronze`, `silver`, and `gold` schemas.

Two data engineering teams (**Team 1** on Stream 1, **Team 2** on Stream 2) develop simultaneously in the same repository (`dbx_demo`). Each stream contains shared tables (`product_category`, `product_inventory`) that may have schema/data drift between Stream 1 and Stream 2, as well as stream-exclusive tables (`product_supplier` in Stream 1; `product_discount_rules` in Stream 2).

### The Three Core Problems to Solve

1. **Problem 1 — Databricks Workspace Bundle Collisions**:
   If both teams deploy the same Databricks Asset Bundle (`databricks.yml`) into `anoop-dev` or `anoop-test` using the same `root_path`, DAB's internal Terraform state will treat the second team's deployment as a replacement of the first—overwriting or deleting the first team's jobs in the workspace.
2. **Problem 2 — GitHub Code Overwrites on Shared Branches (`dev` / `test`)**:
   In Git, a single file path on a single branch (e.g., `databricks.yml` or `src/bronze_to_silver.py` on `dev`) can only hold one version of text at any commit. If Team 1 hardcodes `team1` / `product_dev1` / `product_supplier` and Team 2 replaces those lines with `team2` / `product_dev2` / `product_discount_rules`, merging Team 2 into `dev` **overwrites Team 1's code on GitHub**.
3. **Problem 3 — Asynchronous Release Schedules (One Team Must Go to Prod First)**:
   In real projects, **Team 1 frequently needs to promote its features to UAT (`test`) and Production (`main`) before Team 2 is ready**. If both teams merge into a single `dev` branch and the release process blindly promotes `dev → test → main`, Team 2's unfinished `dev` code gets accidentally shipped to Production along with Team 1.

---

## 2. Evaluation of the 3 Git Branching & Promotion Options

### Option 1: Lane-Specific Environment Branches (*"Option B"*: `dev/team1` & `dev/team2`, `test/team1` & `test/team2`, `main`)

In this model, the Git repository duplicates every lower-environment branch per team/lane.

![Option 1: Lane-Specific Environment Branches](./images/option1_lane_branches.svg)

#### Pros
- **Complete Git isolation in lower environments**: `dev/team1` and `dev/team2` are separate branches on GitHub, so Team 2 cannot overwrite Team 1's Dev or UAT branch.
- **Independent promotion to Production**: `test/team1` can merge into `main` without pulling in `dev/team2` or `test/team2`.

#### Cons
- **Late-Stage "Merge Hell" at Production Release**: Because Team 1 and Team 2 never integrate their code together in `dev` or `test`, their branches diverge for weeks. When Team 1 merges `test/team1 → main`, Team 2 faces severe merge conflicts trying to merge `test/team2 → main`.
- **Untested Combined Code**: The first time Team 1's code and Team 2's code ever meet in the same branch is in **`main` (Production)**, violating continuous integration best practices.
- **Branch Sprawl**: Every new stream requires multiplying `dev/*` and `test/*` branches and updating CI/CD branch rules.

---

### Option 2: Classic Linear Promotion (*"Pure Option A"*: `feature/*` → `integration/team*` → `dev` → `test` → `main`)

In this model, each team merges its features into its integration branch (`integration/team1` and `integration/team2`), both integration branches merge into the single `dev` branch, and releases then promote linearly (`dev → test → main`).

![Option 2: Classic Linear Promotion](./images/option2_linear_promotion.svg)

#### Pros
- **True Continuous Integration in `dev`**: By parameterizing `databricks.yml` and writing additive/modular code, both Team 1's and Team 2's code live together on `dev` without overwriting each other.
- **Simple Branch Topology**: Only 3 permanent environment branches (`dev`, `test`, `main`).
- **Dual-Lane Matrix Testing**: Every push to `dev` or `test` automatically deploys and validates the unified codebase against both Stream 1 (`product_dev1` / `product_uat1`) and Stream 2 (`product_dev2` / `product_uat2`).

#### Cons
- **Coupled Release Train (Cannot Promote One Team Independently)**: Because `test` is promoted by merging `dev → test` and `main` is promoted by merging `test → main`, **all commits on `dev` travel together**. If Team 2 merges unfinished work into `dev`, Team 1 cannot promote `dev → test → main` without shipping Team 2's code to Production.

---

### Option 3: Hybrid Release Trains (*"Option A + Integration Branches"*: `integration/team1` & `integration/team2` → `dev` / `test` / `main`)

In this model, we combine **Option A's conflict-free, parameterized codebase (`dev`, `test`, `main`)** with per-team **integration branches (`integration/team1` and `integration/team2`)** that control when each team promotes to `dev`, `test`, and `main`.

![Option 3: Hybrid Release Trains (Option A + Integration Branches)](./images/option3_hybrid_integration.svg)

#### Pros
- **Zero Code Overwrites on `dev` on GitHub**: Because `databricks.yml` is parameterized and code changes are additive/modular, merging both `integration/team1` and `integration/team2` into `dev` keeps **both teams' code side by side on `dev`**.
- **Early Integration Detection**: Merging both `integration/team1` and `integration/team2` into `dev` immediately tests that both teams' code compiles, merges cleanly, and runs against both `product_dev1` and `product_dev2`.
- **Independent Promotion to UAT (`test`) and Production (`main`)**: Because promotions to `test` and `main` come from **`integration/team1`** (not from `dev`), Team 1 can promote `integration/team1 → test` and `integration/team1 → main` while Team 2's in-progress work remains safely in `integration/team2` and `dev`.

#### Cons
- **Requires Promotion Discipline**: Teams must follow the rule of promoting `integration/teamX → test` and `integration/teamX → main` (never `dev → test`), and syncing `main → integration/teamY` after a production release.

---

## 3. Conclusion: Why Option 3 Is the Best Option for Your Case

| Requirement | Option 1 (Lane Branches `dev/team1`, `dev/team2`) | Option 2 (Pure Linear `dev → test → main`) | **Option 3 (Option A + `integration/team1` & `2`)** |
| :--- | :---: | :---: | :---: |
| **1. Parallel DAB jobs in Dev & UAT without overwriting jobs** | Yes | Yes | **Yes** |
| **2. Single `dev` branch on GitHub containing both teams' code without overwriting** | No (split across branches) | Yes | **Yes** |
| **3. Early integration testing across both streams in `dev`** | No (diverged until Prod) | Yes | **Yes** |
| **4. Team 1 can go to `test` and `main` (Prod) before Team 2** | Yes | **No** (coupled on `dev`) | **Yes** |

**Why Option 3 wins:**
Your workflow has two non-negotiable requirements:
1. You want a single `dev` branch on GitHub where both teams integrate without overwriting each other's code.
2. **One team must be able to deploy to Production (`main`) before the other team.**

**Option 2** fails requirement #2 because merging `dev → test → main` ships both teams together. **Option 1** fails requirement #1 because it splits `dev` into disconnected branches that only collide at Production release time. **Option 3** satisfies every requirement: both teams merge cleanly into `dev` for continuous integration across `product_dev1` and `product_dev2`, while `integration/team1` and `integration/team2` allow either team to promote independently to `test` and `main` (Prod).

---

## 4. Team Operating Model: How to Manage `databricks.yml` and Code Without Conflicts

To make **Option 3** work with **zero merge conflicts and zero overwrites**, both teams follow three simple rules.

### Rule 1: The "Zero-Touch `databricks.yml`" Rule

**Teams must NEVER edit `databricks.yml` on feature or integration branches to hardcode `team1` vs. `team2` or `product_dev1` vs. `product_dev2`.**

Instead, `databricks.yml` uses bundle variables (`${var.team}` and `${var.catalog}`) and stays **100% identical across every branch (`main`, `dev`, `test`, `integration/team1`, `integration/team2`, `feature/*`)**:

```yaml
bundle:
  name: product_data_platform

include:
  - resources/*.yml

variables:
  team:
    description: "Team / lane name for isolating dev and test bundle locations (team1 or team2)"
    default: "team1"
  catalog:
    description: "Target Unity Catalog"
    default: "product_dev1"

targets:
  dev:
    default: true
    mode: development
    workspace:
      host: https://adb-7405607933695563.3.azuredatabricks.net
      # Includes ${var.team} so team1 and team2 have separate DAB state directories in Dev
      root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${var.team}/${bundle.target}
    variables:
      catalog: "${var.catalog}"

  test:
    mode: production
    workspace:
      host: https://adb-7405619056037777.17.azuredatabricks.net
      # Includes ${var.team} so team1 and team2 have separate DAB state directories in UAT
      root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${var.team}/${bundle.target}
    variables:
      catalog: "${var.catalog}"

  prod:
    mode: production
    workspace:
      host: https://adb-7405607744472199.19.azuredatabricks.net
      # Single bundle location in Prod (no ${var.team})
      root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${bundle.target}
    variables:
      catalog: "product_prod"
```

#### How Variables Are Passed Without Editing `databricks.yml`
1. **Locally on a Feature Branch (Personal Databricks CLI Profile)**:
   - **Team 1 Developer**:
     ```powershell
     databricks bundle deploy -t dev --profile anoop-dev --var="team=team1" --var="catalog=product_dev1"
     ```
   - **Team 2 Developer**:
     ```powershell
     databricks bundle deploy -t dev --profile anoop-dev --var="team=team2" --var="catalog=product_dev2"
     ```
2. **In GitHub Actions (`.github/workflows/deploy.yml` via Service Principals)**:
   - When `dev` is pushed, GitHub Actions runs a 2-lane matrix using `sp-anoop-dbx-dev`:
     - Lane 1: `databricks bundle deploy -t dev --var="team=team1" --var="catalog=product_dev1"`
     - Lane 2: `databricks bundle deploy -t dev --var="team=team2" --var="catalog=product_dev2"`
   - When `test` is pushed, GitHub Actions runs a 2-lane matrix using `sp-anoop-dbx-test`:
     - Lane 1: `databricks bundle deploy -t test --var="team=team1" --var="catalog=product_uat1"`
     - Lane 2: `databricks bundle deploy -t test --var="team=team2" --var="catalog=product_uat2"`
   - When `main` is pushed, GitHub Actions runs a single Prod deployment using `sp-anoop-dbx-prod`:
     - Prod: `databricks bundle deploy -t prod --var="catalog=product_prod"`

---

### Rule 2: Write Additive & Stream-Aware Code in `src/`

To prevent Team 1 and Team 2 from overwriting each other's Python notebooks when both merge into `dev`:

1. **Separate Table Registration Blocks (or One Notebook per Table)**:
   - In shared scripts (`src/bronze_to_silver.py` and `src/silver_to_gold.py`), keep separate sections for `TEAM1_TABLES`, `SHARED_TABLES`, and `TEAM2_TABLES` (or place each table's logic in its own notebook file such as `src/product_supplier.py` and `src/product_discount_rules.py`).
   - Because Team 1 only edits `TEAM1_TABLES` (or `src/product_supplier.py`) and Team 2 only edits `TEAM2_TABLES` (or `src/product_discount_rules.py`), Git's 3-way merge automatically combines both teams' work into `dev` with **zero merge conflicts**.
2. **Check Table Existence for Stream-Exclusive Tables**:
   - Guard stream-exclusive tables with `spark.catalog.tableExists(f"{catalog}.{bronze_schema}.{table_name}")` so the merged `dev` code runs cleanly on both `product_dev1` (which has `product_supplier`) and `product_dev2` (which has `product_discount_rules`).
3. **Write Schema-Defensive Logic for Shared Tables (`product_category`, `product_inventory`)**:
   - When Stream 2 introduces a schema change to a shared table (for example, `available_qty` vs. `stock_qty` in `product_inventory`), inspect `df.columns` rather than hardcoding a breaking column drop. That way, the notebook remains backward-compatible with Stream 1 (`product_dev1` / `product_prod`) and forward-compatible with Stream 2 (`product_dev2`).

---

### Rule 3: Step-by-Step Git Promotion Workflow for Teams

1. **Daily Feature Work**:
   - Team 1 merges `feature/team1_abc → integration/team1`.
   - Team 2 merges `feature/team2_xyz → integration/team2`.
2. **Continuous Integration to `dev`**:
   - Team 1 merges `integration/team1 → dev`.
   - Team 2 merges `integration/team2 → dev`.
   - Both teams' code now coexists on `dev`, and GitHub Actions updates both `team1_medallion_pipeline_dev` (`product_dev1`) and `team2_medallion_pipeline_dev` (`product_dev2`).
3. **Independent Promotion to UAT (`test`) and Prod (`main`)**:
   - Suppose Team 1 is approved to release first:
     - Team 1 merges **`integration/team1 → test`** (deploys Team 1's release candidate to `anoop-test`).
     - After UAT sign-off, Team 1 merges **`integration/team1 → main`** (deploys Team 1's release to `anoop-prod` / `product_prod`).
4. **Syncing Production Back to Active Integration Branches**:
   - Immediately after `integration/team1` merges into `main`, Team 2 syncs `main` into `integration/team2`:
     ```powershell
     git checkout integration/team2
     git merge main
     ```
   - When Team 2 is later ready for UAT and Prod, Team 2 merges `integration/team2 → test` and `integration/team2 → main` with zero conflicts.
