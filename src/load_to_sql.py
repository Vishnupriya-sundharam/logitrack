"""Step 6: create the database, load cleaned data + features, verify.

Run:  python -m src.load_to_sql
"""
from __future__ import annotations

import pandas as pd
from sqlalchemy import text

from src.feature_engineering import add_features, build_feature_table, build_master
from src.utils import (SQL_DIR, TABLES, ensure_database, get_database_url, get_engine,
                       load_all_cleaned, run_sql_script)

DATE_ONLY = {"drivers": ["join_date"], "feedback": ["feedback_dt"]}


def _sql_ready(df: pd.DataFrame) -> pd.DataFrame:
    """Convert NaN/NaT/<NA> to None so every driver stores NULL."""
    return df.astype(object).where(df.notna(), None)


def build_database(engine=None) -> None:
    ensure_database()
    engine = engine or get_engine()
    run_sql_script(engine, SQL_DIR / "schema.sql")

    tables = load_all_cleaned()
    features = build_feature_table(add_features(build_master(tables)))

    with engine.begin() as conn:
        for name in TABLES:
            df = tables[name].copy()
            for col in DATE_ONLY.get(name, []):
                df[col] = df[col].dt.date
            _sql_ready(df).to_sql(name, conn, if_exists="append", index=False, chunksize=500)
        _sql_ready(features).to_sql("delivery_features", conn, if_exists="append", index=False, chunksize=500)
    verify(engine, tables, features)


def verify(engine, tables, features) -> None:
    print("Verification (rows loaded vs expected):")
    with engine.connect() as conn:
        for name, df in {**tables, "delivery_features": features}.items():
            n = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            status = "OK" if n == len(df) else "MISMATCH"
            print(f"  {name:<18} {n:>6} / {len(df):<6} {status}")
        orphans = conn.execute(text(
            "SELECT COUNT(*) FROM deliveries d LEFT JOIN shipments s "
            "ON s.shipment_id = d.shipment_id WHERE s.shipment_id IS NULL")).scalar()
        view_rows = conn.execute(text("SELECT COUNT(*) FROM vw_delivery_master")).scalar()
        print(f"  orphan deliveries: {orphans} | rows in vw_delivery_master: {view_rows}")


if __name__ == "__main__":
    print("Database:", get_database_url().split("@")[-1])  # never print credentials
    build_database()
