"""Step 7: build the master dataset and business features."""
from __future__ import annotations

import numpy as np
import pandas as pd

WEIGHT_LABELS = ["Light", "Medium", "Heavy", "Very Heavy"]
DISTANCE_LABELS = ["Short", "Medium", "Long", "Very Long"]
EXPERIENCE_BINS = [-np.inf, 2, 5, 10, np.inf]          # <=2 | 3-5 | 6-10 | >10 years
EXPERIENCE_LABELS = ["Junior", "Mid", "Senior", "Expert"]

FEATURE_COLUMNS = [
    "delivery_id", "shipment_date", "delivery_days", "delivery_hours", "is_delayed",
    "weight_category", "distance_category", "experience_level", "delivery_month",
    "delivery_quarter", "day_of_week", "day_of_week_num", "delivery_hour",
]


def build_master(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join the 7 cleaned tables into one delivery-level DataFrame."""
    wh = t["warehouses"].rename(columns={"name": "warehouse_name", "city": "warehouse_city",
                                         "state": "warehouse_state", "capacity": "warehouse_capacity"})
    dr = t["drivers"].rename(columns={"name": "driver_name", "rating": "driver_rating",
                                      "join_date": "driver_join_date"})
    ve = t["vehicles"].rename(columns={"status": "vehicle_status"})
    fb = t["feedback"][["delivery_id", "feedback_id", "rating", "comment", "feedback_dt"]]
    return (t["deliveries"]
            .merge(t["shipments"], on="shipment_id", how="inner")
            .merge(wh, on="warehouse_id").merge(dr, on="driver_id")
            .merge(ve, on="vehicle_id").merge(t["routes"], on="route_id")
            .merge(fb, on="delivery_id", how="left"))


def _quartile_labels(s: pd.Series, labels: list[str]) -> pd.Series:
    """Quartile-based categories (rank first so ties never break the binning)."""
    return pd.qcut(s.rank(method="first"), q=4, labels=labels).astype("object")


def add_features(master: pd.DataFrame) -> pd.DataFrame:
    m = master.copy()
    hours = (m["actual_dt"] - m["shipment_dt"]).dt.total_seconds() / 3600
    m["delivery_hours"] = hours.round(2)
    m["delivery_days"] = (hours / 24).round(2)                       # actual - shipment time
    m["is_delayed"] = (m["delay_hours"].fillna(0) > 0).astype(int)   # delay_hours > 0

    m["weight_category"] = _quartile_labels(m["weight_kg"], WEIGHT_LABELS)
    m["distance_category"] = _quartile_labels(m["distance_km"], DISTANCE_LABELS)
    m["experience_level"] = pd.cut(m["experience"], EXPERIENCE_BINS, labels=EXPERIENCE_LABELS).astype("object")

    ts = m["actual_dt"].fillna(m["shipment_dt"])                     # fall back for cancelled/in-transit
    m["shipment_date"] = m["shipment_dt"].dt.strftime("%Y-%m-%d")
    m["delivery_month"] = ts.dt.strftime("%Y-%m")
    m["delivery_quarter"] = "Q" + ts.dt.quarter.astype(str)
    m["day_of_week"] = ts.dt.day_name()
    m["day_of_week_num"] = ts.dt.dayofweek
    m["delivery_hour"] = ts.dt.hour
    return m


def build_feature_table(featured: pd.DataFrame) -> pd.DataFrame:
    """Subset stored in the SQL table `delivery_features`."""
    return featured[FEATURE_COLUMNS].copy()
