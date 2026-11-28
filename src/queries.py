"""Single source of truth for all SQL used by the dashboard.

Every query reads from the view `vw_delivery_master` (alias v) and contains the
`{where}` placeholder, which the dashboard replaces with the sidebar filters.
Running this module exports them (with no filters) to sql/analysis_queries.sql:

    python -m src.queries
"""
from __future__ import annotations

from textwrap import dedent

from src.utils import SQL_DIR

# KPI rules (all ignore NULLs and exclude In-Transit deliveries where noted)
_S = dict(
    where="{where}",
    # Success rate = Delivered / (Delivered + Delayed + Cancelled); In-Transit not finished yet
    success=("ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / "
             "NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)"),
    # Avg delay = mean delay_hours over completed deliveries (Delivered, Delayed); NULL -> 0
    avg_delay=("ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') "
               "THEN COALESCE(v.delay_hours, 0) END), 2)"),
    # Late % = deliveries with delay_hours > 0 (any lateness) over all deliveries.
    # Note: this is broader than status = 'Delayed' (which only covers significant delays).
    delayed_pct="ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)",
    # Avg rating ignores NULL ratings (AVG skips NULLs); invalid ratings were nulled in cleaning
    avg_rating="ROUND(AVG(v.rating), 2)",
)


def _q(sql: str) -> str:
    return dedent(sql).strip().format(**_S)


QUERIES: dict[str, str] = {
    "1. Overall delivery performance": _q("""
        SELECT COUNT(*)                         AS total_deliveries,
               COUNT(DISTINCT v.shipment_id)    AS total_shipments,
               {avg_delay}                      AS avg_delay_hours,
               {avg_rating}                     AS avg_rating,
               {success}                        AS success_rate_pct,
               {delayed_pct}                    AS delayed_pct,
               ROUND(100.0 * SUM(CASE WHEN v.status = 'Delayed' THEN 1 ELSE 0 END) / COUNT(*), 2) AS status_delayed_pct,
               ROUND(AVG(v.delivery_days), 2)   AS avg_delivery_days
        FROM vw_delivery_master v
        WHERE {where}"""),

    "2. Average delay by route type": _q("""
        SELECT v.route_type,
               COUNT(*)            AS deliveries,
               {avg_delay}         AS avg_delay_hours,
               {delayed_pct}       AS delayed_pct
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.route_type
        ORDER BY avg_delay_hours DESC"""),

    "3. Top performing drivers (CTE + window function)": _q("""
        WITH driver_stats AS (
            SELECT v.driver_id, v.driver_name, v.experience,
                   COUNT(*)            AS deliveries,
                   COUNT(v.rating)     AS rated_deliveries,
                   {avg_rating}        AS avg_rating,
                   {success}           AS success_rate_pct,
                   {avg_delay}         AS avg_delay_hours
            FROM vw_delivery_master v
            WHERE {where}
            GROUP BY v.driver_id, v.driver_name, v.experience
            HAVING COUNT(v.rating) >= 3
        )
        SELECT RANK() OVER (ORDER BY avg_rating DESC, success_rate_pct DESC) AS rank_no,
               driver_id, driver_name, experience, deliveries,
               avg_rating, success_rate_pct, avg_delay_hours
        FROM driver_stats
        ORDER BY rank_no
        LIMIT 10"""),

    "4. Delivery performance by warehouse": _q("""
        SELECT v.warehouse_id, v.warehouse_name, v.warehouse_city,
               COUNT(*)           AS deliveries,
               {success}          AS success_rate_pct,
               {delayed_pct}      AS delayed_pct,
               {avg_delay}        AS avg_delay_hours,
               {avg_rating}       AS avg_rating,
               RANK() OVER (ORDER BY {success} DESC) AS success_rank
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.warehouse_id, v.warehouse_name, v.warehouse_city
        ORDER BY success_rank"""),

    "5. Monthly delivery trends (CTE + LAG)": _q("""
        WITH monthly AS (
            SELECT v.delivery_month,
                   COUNT(*)        AS deliveries,
                   {success}       AS success_rate_pct,
                   {delayed_pct}   AS delayed_pct,
                   {avg_delay}     AS avg_delay_hours
            FROM vw_delivery_master v
            WHERE {where} AND v.delivery_month IS NOT NULL
            GROUP BY v.delivery_month
        )
        SELECT delivery_month, deliveries, success_rate_pct, delayed_pct, avg_delay_hours,
               deliveries - LAG(deliveries) OVER (ORDER BY delivery_month)       AS deliveries_change,
               ROUND(delayed_pct - LAG(delayed_pct) OVER (ORDER BY delivery_month), 2) AS delayed_pct_change
        FROM monthly
        ORDER BY delivery_month"""),

    "6. Vehicle utilization": _q("""
        SELECT v.vehicle_type,
               COUNT(DISTINCT v.vehicle_id)                        AS vehicles_used,
               COUNT(*)                                            AS deliveries,
               ROUND(AVG(v.weight_kg), 2)                          AS avg_load_kg,
               ROUND(AVG(v.capacity_kg), 2)                        AS avg_capacity_kg,
               ROUND(AVG(100.0 * v.weight_kg / NULLIF(v.capacity_kg, 0)), 2) AS utilization_pct,
               {avg_delay}                                         AS avg_delay_hours,
               {delayed_pct}                                       AS delayed_pct
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.vehicle_type
        ORDER BY utilization_pct DESC"""),

    "7. Rating by delivery status": _q("""
        SELECT v.status,
               COUNT(*)            AS deliveries,
               COUNT(v.rating)     AS rated_deliveries,
               {avg_rating}        AS avg_rating
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.status
        ORDER BY avg_rating DESC"""),

    "8. Delay analysis by distance category": _q("""
        SELECT v.distance_category,
               COUNT(*)                       AS deliveries,
               ROUND(AVG(v.distance_km), 1)   AS avg_distance_km,
               {avg_delay}                    AS avg_delay_hours,
               {delayed_pct}                  AS delayed_pct
        FROM vw_delivery_master v
        WHERE {where} AND v.distance_category IS NOT NULL
        GROUP BY v.distance_category
        ORDER BY CASE v.distance_category WHEN 'Short' THEN 1 WHEN 'Medium' THEN 2
                                          WHEN 'Long' THEN 3 ELSE 4 END"""),

    "9. Driver performance by experience level": _q("""
        SELECT v.experience_level,
               COUNT(DISTINCT v.driver_id)  AS drivers,
               COUNT(*)                     AS deliveries,
               {success}                    AS success_rate_pct,
               {delayed_pct}                AS delayed_pct,
               {avg_delay}                  AS avg_delay_hours,
               {avg_rating}                 AS avg_rating
        FROM vw_delivery_master v
        WHERE {where} AND v.experience_level IS NOT NULL
        GROUP BY v.experience_level
        ORDER BY CASE v.experience_level WHEN 'Junior' THEN 1 WHEN 'Mid' THEN 2
                                         WHEN 'Senior' THEN 3 ELSE 4 END"""),

    "10. Day of week analysis": _q("""
        SELECT v.day_of_week,
               COUNT(*)         AS deliveries,
               {delayed_pct}    AS delayed_pct,
               {avg_delay}      AS avg_delay_hours,
               {avg_rating}     AS avg_rating
        FROM vw_delivery_master v
        WHERE {where} AND v.day_of_week IS NOT NULL
        GROUP BY v.day_of_week, v.day_of_week_num
        ORDER BY v.day_of_week_num"""),
}

# Supporting queries for individual dashboard charts
AUX_QUERIES: dict[str, str] = {
    "status_dist": _q("""
        SELECT v.status, COUNT(*) AS deliveries
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.status
        ORDER BY deliveries DESC"""),
    "driver_level": _q("""
        SELECT v.driver_id, v.driver_name, v.experience, v.experience_level,
               COUNT(*)         AS deliveries,
               {avg_rating}     AS avg_rating,
               {delayed_pct}    AS delayed_pct,
               {avg_delay}      AS avg_delay_hours
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.driver_id, v.driver_name, v.experience, v.experience_level"""),
    "vehicle_level": _q("""
        SELECT v.vehicle_id, v.vehicle_type,
               COUNT(*)                                             AS deliveries,
               ROUND(AVG(100.0 * v.weight_kg / NULLIF(v.capacity_kg, 0)), 2) AS utilization_pct,
               {delayed_pct}                                        AS delayed_pct
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.vehicle_id, v.vehicle_type
        ORDER BY deliveries DESC"""),
    "route_perf": _q("""
        SELECT v.route_id, v.origin_city, v.dest_city, v.route_type, v.distance_km,
               COUNT(*)         AS deliveries,
               {delayed_pct}    AS delayed_pct,
               {avg_delay}      AS avg_delay_hours
        FROM vw_delivery_master v
        WHERE {where}
        GROUP BY v.route_id, v.origin_city, v.dest_city, v.route_type, v.distance_km"""),
    "rating_dist": _q("""
        SELECT v.rating, COUNT(*) AS feedbacks
        FROM vw_delivery_master v
        WHERE {where} AND v.rating IS NOT NULL
        GROUP BY v.rating
        ORDER BY v.rating"""),
    "rating_trend": _q("""
        SELECT v.delivery_month, {avg_rating} AS avg_rating, COUNT(v.rating) AS feedbacks
        FROM vw_delivery_master v
        WHERE {where} AND v.delivery_month IS NOT NULL AND v.rating IS NOT NULL
        GROUP BY v.delivery_month
        ORDER BY v.delivery_month"""),
}

# Extra analysis queries on base tables (LEFT JOIN, subquery) - exported to the .sql file
EXTRA_QUERIES: dict[str, str] = {
    "E1. Drivers with no shipments (LEFT JOIN)": dedent("""
        SELECT dr.driver_id, dr.name
        FROM drivers dr
        LEFT JOIN shipments s ON s.driver_id = dr.driver_id
        WHERE s.shipment_id IS NULL""").strip(),
    "E2. Routes with above-average delay (subquery)": dedent("""
        SELECT r.route_id, r.origin_city, r.dest_city, r.route_type,
               COUNT(*) AS deliveries, ROUND(AVG(d.delay_hours), 2) AS avg_delay_hours
        FROM deliveries d
        INNER JOIN shipments s ON s.shipment_id = d.shipment_id
        INNER JOIN routes r    ON r.route_id = s.route_id
        WHERE d.status IN ('Delivered', 'Delayed')
        GROUP BY r.route_id, r.origin_city, r.dest_city, r.route_type
        HAVING AVG(d.delay_hours) > (SELECT AVG(delay_hours) FROM deliveries
                                     WHERE status IN ('Delivered', 'Delayed'))
        ORDER BY avg_delay_hours DESC
        LIMIT 10""").strip(),
    "E3. Deliveries without customer feedback (LEFT JOIN)": dedent("""
        SELECT COUNT(*) AS deliveries_without_feedback
        FROM deliveries d
        LEFT JOIN feedback f ON f.delivery_id = d.delivery_id
        WHERE f.feedback_id IS NULL""").strip(),
}


def render(sql: str, where: str = "1=1") -> str:
    return sql.replace("{where}", where)


def export_sql_file() -> None:
    parts = ["-- LogiTrack analysis queries (auto-generated from src/queries.py)\n"
             "-- Run after sql/schema.sql and src/load_to_sql.py\n"]
    for title, sql in {**QUERIES, **EXTRA_QUERIES}.items():
        parts.append(f"\n-- {title}\n{render(sql)};\n")
    (SQL_DIR / "analysis_queries.sql").write_text("".join(parts))
    print("Wrote", SQL_DIR / "analysis_queries.sql")


if __name__ == "__main__":
    export_sql_file()
