"""
Team 1 (Lane 1 / Source 1) — Silver to Gold Pass-Through Task
=============================================================
Reads the three Stream 1 tables from `<catalog>.silver`:
  - product_category
  - product_inventory
  - product_supplier
and writes them directly to `<catalog>.gold` in the same catalog.
"""

import argparse
from pyspark.sql import SparkSession

LANE1_TABLES = [
    "product_category",
    "product_inventory",
    "product_supplier",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Copy Lane 1 tables from silver to gold.")
    parser.add_argument("--catalog", required=True, help="Target Unity Catalog (e.g., product_dev1)")
    parser.add_argument("--silver-schema", default="silver", help="Source Silver schema (default: silver)")
    parser.add_argument("--gold-schema", default="gold", help="Target Gold schema (default: gold)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    spark = SparkSession.builder.getOrCreate()

    for table_name in LANE1_TABLES:
        source_table = f"`{args.catalog}`.`{args.silver_schema}`.`{table_name}`"
        target_table = f"`{args.catalog}`.`{args.gold_schema}`.`{table_name}`"

        print(f"[Team 1 | Silver -> Gold] Reading {source_table} -> Writing {target_table}...")
        df = spark.table(source_table)
        (
            df.write.format("delta")
            .mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(target_table)
        )
        count = spark.table(target_table).count()
        print(f"  -> Wrote {count} rows to {target_table}")


if __name__ == "__main__":
    main()
