# `01_bronze` — Upstream Bronze Layer (Owned by Platform Team)

In our organization, landing data into `<catalog>.bronze` is owned by the **Platform Team** (see `dbx_iac/seed_bronze.py` on branch `platform/bronze-seeding` in `dbx_iac`).

- **Stream 1 Bronze (`product_dev1.bronze`, `product_uat1.bronze`)**:
  - `bronze.product_category`
  - `bronze.product_inventory`
  - `bronze.product_supplier` *(Stream 1 exclusive)*
- **Stream 2 Bronze (`product_dev2.bronze`, `product_uat2.bronze`)**:
  - `bronze.product_category`
  - `bronze.product_inventory`
  - `bronze.product_discount_rules` *(Stream 2 exclusive)*
- **Production Bronze (`product_prod.bronze`)**:
  - Single production stream promoted by the Platform Team.
