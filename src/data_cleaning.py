"""Steps 3-5: data-quality report and cleaning for the 7 LogiTrack tables.

Run:  python -m src.data_cleaning
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.utils import CLEAN_DIR, PRIMARY_KEYS, TABLES, load_all_raw

logger = logging.getLogger("logitrack.cleaning")
logging.basicConfig(level=logging.INFO, format="%(message)s")

STATUS_MAP = {
    "delivered": "Delivered", "delayed": "Delayed", "in-transit": "In-Transit",
    "in transit": "In-Transit", "intransit": "In-Transit", "in_transit": "In-Transit",
    "cancelled": "Cancelled", "canceled": "Cancelled",
}
VALID = {
    "vehicle_type": ["Truck", "Van", "Bike"],
    "fuel_type": ["Diesel", "Petrol", "Electric"],
    "vehicle_status": ["Active", "Maintenance", "Retired"],
    "route_type": ["Express", "Standard", "Economy"],
    "priority": ["High", "Medium", "Low"],
}
NULL_TOKENS = {"": np.nan, "nan": np.nan, "NaN": np.nan, "None": np.nan, "NULL": np.nan,
               "null": np.nan, "N/A": np.nan, "n/a": np.nan}


# ------------------------------------------------------------ quality report
def quality_report(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Step 4: missing values, duplicates and PK uniqueness for every table."""
    rows = []
    for name, df in tables.items():
        pk = PRIMARY_KEYS[name]
        rows.append({
            "table": name, "rows": len(df), "columns": df.shape[1],
            "missing_cells": int(df.isna().sum().sum()),
            "duplicate_rows": int(df.duplicated().sum()),
            "duplicate_pk": int(df.duplicated(subset=[pk]).sum()) if pk in df else None,
        })
    return pd.DataFrame(rows).set_index("table")


# ------------------------------------------------------------------ helpers
def _text(series: pd.Series, title: bool = True) -> pd.Series:
    """Trim, collapse whitespace, unify null tokens and (optionally) Title Case."""
    s = series.astype("object").map(lambda x: " ".join(str(x).split()) if pd.notna(x) else np.nan)
    s = s.replace(NULL_TOKENS).astype("object")
    return s.str.title() if title else s


def _categorical(series: pd.Series, valid: list[str], fill: str = "Unknown") -> pd.Series:
    s = _text(series)
    lookup = {v.lower(): v for v in valid}
    s = s.map(lambda x: lookup.get(str(x).lower(), np.nan) if pd.notna(x) else np.nan)
    return s.fillna(fill)


def _numeric(series: pd.Series, lo: float | None = None, hi: float | None = None) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    if lo is not None:
        s = s.where(s >= lo)
    if hi is not None:
        s = s.where(s <= hi)
    return s


def _dedupe(df: pd.DataFrame, name: str) -> pd.DataFrame:
    pk, n0 = PRIMARY_KEYS[name], len(df)
    df = df.dropna(subset=[pk]).drop_duplicates().drop_duplicates(subset=[pk], keep="last")
    if n0 - len(df):
        logger.info("  %-11s removed %d duplicate / null-PK rows", name, n0 - len(df))
    return df


def _ids(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=cols).copy()
    df[cols] = df[cols].astype(int)
    return df


# ----------------------------------------------------------- table cleaners
def clean_warehouses(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["warehouse_id"])
    for c in ("name", "city", "state"):
        df[c] = _text(df[c])
    df["capacity"] = _numeric(df["capacity"], lo=1)
    df["capacity"] = df["capacity"].fillna(df["capacity"].median()).round().astype(int)
    return _dedupe(df, "warehouses").reset_index(drop=True)


def clean_drivers(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["driver_id"])
    df["name"] = _text(df["name"])
    df["experience"] = _numeric(df["experience"], lo=0, hi=50)
    df["experience"] = df["experience"].fillna(df["experience"].median()).round().astype(int)
    df["rating"] = _numeric(df["rating"], lo=1, hi=5)
    df["rating"] = df["rating"].fillna(df["rating"].median()).round(2)
    df["join_date"] = pd.to_datetime(df["join_date"], errors="coerce")
    return _dedupe(df, "drivers").reset_index(drop=True)


def clean_vehicles(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["vehicle_id"])
    df["vehicle_type"] = _categorical(df["vehicle_type"], VALID["vehicle_type"])
    df["fuel_type"] = _categorical(df["fuel_type"], VALID["fuel_type"])
    df["status"] = _categorical(df["status"], VALID["vehicle_status"])
    cap = _numeric(df["capacity_kg"], lo=1)
    df["capacity_kg"] = cap.fillna(cap.groupby(df["vehicle_type"]).transform("median")).fillna(cap.median())
    df["capacity_kg"] = df["capacity_kg"].round().astype(int)
    return _dedupe(df, "vehicles").reset_index(drop=True)


def clean_routes(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["route_id"])
    df["origin_city"], df["dest_city"] = _text(df["origin_city"]), _text(df["dest_city"])
    df["route_type"] = _categorical(df["route_type"], VALID["route_type"])
    dist = _numeric(df["distance_km"], lo=1)
    df["distance_km"] = dist.fillna(dist.groupby(df["route_type"]).transform("median")).fillna(dist.median()).round(2)
    return _dedupe(df, "routes").reset_index(drop=True)


def clean_shipments(df: pd.DataFrame) -> pd.DataFrame:
    fks = ["shipment_id", "warehouse_id", "driver_id", "vehicle_id", "route_id"]
    df = _ids(df.copy(), fks)
    df["shipment_dt"] = pd.to_datetime(df["shipment_dt"], errors="coerce")
    df = df.dropna(subset=["shipment_dt"])
    w = _numeric(df["weight_kg"], lo=0.01)
    df["weight_kg"] = w.fillna(w.median()).round(2)
    df["priority"] = _categorical(df["priority"], VALID["priority"])
    return _dedupe(df, "shipments").reset_index(drop=True)


def clean_deliveries(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["delivery_id", "shipment_id"])
    df["actual_dt"] = pd.to_datetime(df["actual_dt"], errors="coerce")
    df["delay_hours"] = _numeric(df["delay_hours"])
    df.loc[df["delay_hours"] < 0, "delay_hours"] = 0          # early delivery == on time
    s = _text(df["status"]).str.lower()
    df["status"] = s.map(STATUS_MAP)
    # Infer a missing/invalid status from delay_hours where possible, else drop.
    df.loc[df["status"].isna() & (df["delay_hours"] > 0), "status"] = "Delayed"
    df.loc[df["status"].isna() & (df["delay_hours"] == 0), "status"] = "Delivered"
    df = df.dropna(subset=["status"])
    df.loc[(df["status"] == "Delivered") & df["delay_hours"].isna(), "delay_hours"] = 0
    med = df.loc[(df["status"] == "Delayed") & (df["delay_hours"] > 0), "delay_hours"].median()
    df.loc[(df["status"] == "Delayed") & df["delay_hours"].isna(), "delay_hours"] = med
    df["delay_hours"] = df["delay_hours"].round(2)           # Cancelled / In-Transit stay NULL
    bad = ((df["status"] == "Delivered") & (df["delay_hours"] > 0)).sum() \
        + ((df["status"] == "Delayed") & (df["delay_hours"] == 0)).sum()
    if bad:
        logger.info("  deliveries  %d rows where status and delay_hours disagree (kept, flagged)", bad)
    return _dedupe(df, "deliveries").reset_index(drop=True)


def clean_feedback(df: pd.DataFrame) -> pd.DataFrame:
    df = _ids(df.copy(), ["feedback_id", "delivery_id"])
    r = _numeric(df["rating"], lo=1, hi=5).round()            # invalid ratings -> NULL
    df["rating"] = r.astype("Int64")
    df["comment"] = _text(df["comment"], title=False)
    df["feedback_dt"] = pd.to_datetime(df["feedback_dt"], errors="coerce")
    df = _dedupe(df, "feedback")
    # One feedback per delivery: keep the latest
    df = df.sort_values("feedback_dt").drop_duplicates("delivery_id", keep="last")
    return df.sort_values("feedback_id").reset_index(drop=True)


CLEANERS = {
    "warehouses": clean_warehouses, "drivers": clean_drivers, "vehicles": clean_vehicles,
    "routes": clean_routes, "shipments": clean_shipments, "deliveries": clean_deliveries,
    "feedback": clean_feedback,
}


# ------------------------------------------------------ referential integrity
def enforce_integrity(t: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Drop orphan rows so every foreign key resolves, and fix impossible dates."""
    s = t["shipments"]
    ok = (s["warehouse_id"].isin(t["warehouses"]["warehouse_id"])
          & s["driver_id"].isin(t["drivers"]["driver_id"])
          & s["vehicle_id"].isin(t["vehicles"]["vehicle_id"])
          & s["route_id"].isin(t["routes"]["route_id"]))
    logger.info("  shipments   dropped %d orphan rows", (~ok).sum())
    t["shipments"] = s[ok].reset_index(drop=True)

    d = t["deliveries"]
    ok = d["shipment_id"].isin(t["shipments"]["shipment_id"])
    logger.info("  deliveries  dropped %d orphan rows", (~ok).sum())
    d = d[ok].copy()
    ship_dt = d["shipment_id"].map(t["shipments"].set_index("shipment_id")["shipment_dt"])
    impossible = d["actual_dt"] < ship_dt                        # delivered before shipped
    d.loc[impossible, "actual_dt"] = pd.NaT
    logger.info("  deliveries  %d rows had actual_dt < shipment_dt (set to NULL)", impossible.sum())
    t["deliveries"] = d.reset_index(drop=True)

    f = t["feedback"]
    ok = f["delivery_id"].isin(t["deliveries"]["delivery_id"])
    logger.info("  feedback    dropped %d orphan rows", (~ok).sum())
    t["feedback"] = f[ok].reset_index(drop=True)
    return t


def clean_all(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    logger.info("Cleaning tables...")
    cleaned = {name: CLEANERS[name](raw[name]) for name in TABLES}
    return enforce_integrity(cleaned)


def save_cleaned(tables: dict[str, pd.DataFrame]) -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(CLEAN_DIR / f"{name}.csv", index=False)


def main() -> None:
    raw = load_all_raw()
    print("=== RAW DATA QUALITY ===")
    print(quality_report(raw))
    cleaned = clean_all(raw)
    print("\n=== CLEANED DATA QUALITY ===")
    print(quality_report(cleaned))
    save_cleaned(cleaned)
    print(f"\nSaved cleaned CSVs to {CLEAN_DIR}")


if __name__ == "__main__":
    main()
