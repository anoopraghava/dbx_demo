# Databricks notebook source
# MAGIC %md
# MAGIC # Team 2 (Lane 2 / Source 2) — Silver to Gold Pass-Through Notebook
# MAGIC Reads the three Stream 2 tables (`product_category`, `product_inventory`, `product_discount_rules`) from `<catalog>.<silver_schema>` and writes them directly to `<catalog>.<gold_schema>`.

# COMMAND ----------

dbutils.widgets.text("catalog", "product_dev2", "Target Unity Catalog")
dbutils.widgets.text("silver_schema", "silver", "Source Silver Schema")
dbutils.widgets.text("gold_schema", "gold", "Target Gold Schema")

catalog = dbutils.widgets.get("catalog")
silver_schema = dbutils.widgets.get("silver_schema")
gold_schema = dbutils.widgets.get("gold_schema")

print(f"Widgets -> catalog={catalog}, silver_schema={silver_schema}, gold_schema={gold_schema}")

# COMMAND ----------

LANE2_TABLES = [
    "product_category",
    "product_inventory",
    "product_discount_rules",
]

for table_name in LANE2_TABLES:
    source_table = f"`{catalog}`.`{silver_schema}`.`{table_name}`"
    target_table = f"`{catalog}`.`{gold_schema}`.`{table_name}`"

    print(f"[Team 2 | Silver -> Gold] Reading {source_table} -> Writing {target_table}...")
    df = spark.table(source_table)
    (
        df.write.format("delta")
        .mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(target_table)
    )
    count = spark.table(target_table).count()
    print(f"  -> Wrote {count} rows to {target_table}")
