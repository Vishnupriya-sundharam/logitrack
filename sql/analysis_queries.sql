-- LogiTrack analysis queries (auto-generated from src/queries.py)
-- Run after sql/schema.sql and src/load_to_sql.py

-- 1. Overall delivery performance
SELECT COUNT(*)                         AS total_deliveries,
       COUNT(DISTINCT v.shipment_id)    AS total_shipments,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)                      AS avg_delay_hours,
       ROUND(AVG(v.rating), 2)                     AS avg_rating,
       ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)                        AS success_rate_pct,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)                    AS delayed_pct,
       ROUND(100.0 * SUM(CASE WHEN v.status = 'Delayed' THEN 1 ELSE 0 END) / COUNT(*), 2) AS status_delayed_pct,
       ROUND(AVG(v.delivery_days), 2)   AS avg_delivery_days
FROM vw_delivery_master v
WHERE 1=1;

-- 2. Average delay by route type
SELECT v.route_type,
       COUNT(*)            AS deliveries,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)         AS avg_delay_hours,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)       AS delayed_pct
FROM vw_delivery_master v
WHERE 1=1
GROUP BY v.route_type
ORDER BY avg_delay_hours DESC;

-- 3. Top performing drivers (CTE + window function)
WITH driver_stats AS (
    SELECT v.driver_id, v.driver_name, v.experience,
           COUNT(*)            AS deliveries,
           COUNT(v.rating)     AS rated_deliveries,
           ROUND(AVG(v.rating), 2)        AS avg_rating,
           ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)           AS success_rate_pct,
           ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)         AS avg_delay_hours
    FROM vw_delivery_master v
    WHERE 1=1
    GROUP BY v.driver_id, v.driver_name, v.experience
    HAVING COUNT(v.rating) >= 3
)
SELECT RANK() OVER (ORDER BY avg_rating DESC, success_rate_pct DESC) AS rank_no,
       driver_id, driver_name, experience, deliveries,
       avg_rating, success_rate_pct, avg_delay_hours
FROM driver_stats
ORDER BY rank_no
LIMIT 10;

-- 4. Delivery performance by warehouse
SELECT v.warehouse_id, v.warehouse_name, v.warehouse_city,
       COUNT(*)           AS deliveries,
       ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)          AS success_rate_pct,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)      AS delayed_pct,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)        AS avg_delay_hours,
       ROUND(AVG(v.rating), 2)       AS avg_rating,
       RANK() OVER (ORDER BY ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2) DESC) AS success_rank
FROM vw_delivery_master v
WHERE 1=1
GROUP BY v.warehouse_id, v.warehouse_name, v.warehouse_city
ORDER BY success_rank;

-- 5. Monthly delivery trends (CTE + LAG)
WITH monthly AS (
    SELECT v.delivery_month,
           COUNT(*)        AS deliveries,
           ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)       AS success_rate_pct,
           ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)   AS delayed_pct,
           ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)     AS avg_delay_hours
    FROM vw_delivery_master v
    WHERE 1=1 AND v.delivery_month IS NOT NULL
    GROUP BY v.delivery_month
)
SELECT delivery_month, deliveries, success_rate_pct, delayed_pct, avg_delay_hours,
       deliveries - LAG(deliveries) OVER (ORDER BY delivery_month)       AS deliveries_change,
       ROUND(delayed_pct - LAG(delayed_pct) OVER (ORDER BY delivery_month), 2) AS delayed_pct_change
FROM monthly
ORDER BY delivery_month;

-- 6. Vehicle utilization
SELECT v.vehicle_type,
       COUNT(DISTINCT v.vehicle_id)                        AS vehicles_used,
       COUNT(*)                                            AS deliveries,
       ROUND(AVG(v.weight_kg), 2)                          AS avg_load_kg,
       ROUND(AVG(v.capacity_kg), 2)                        AS avg_capacity_kg,
       ROUND(AVG(100.0 * v.weight_kg / NULLIF(v.capacity_kg, 0)), 2) AS utilization_pct,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)                                         AS avg_delay_hours,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)                                       AS delayed_pct
FROM vw_delivery_master v
WHERE 1=1
GROUP BY v.vehicle_type
ORDER BY utilization_pct DESC;

-- 7. Rating by delivery status
SELECT v.status,
       COUNT(*)            AS deliveries,
       COUNT(v.rating)     AS rated_deliveries,
       ROUND(AVG(v.rating), 2)        AS avg_rating
FROM vw_delivery_master v
WHERE 1=1
GROUP BY v.status
ORDER BY avg_rating DESC;

-- 8. Delay analysis by distance category
SELECT v.distance_category,
       COUNT(*)                       AS deliveries,
       ROUND(AVG(v.distance_km), 1)   AS avg_distance_km,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)                    AS avg_delay_hours,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)                  AS delayed_pct
FROM vw_delivery_master v
WHERE 1=1 AND v.distance_category IS NOT NULL
GROUP BY v.distance_category
ORDER BY CASE v.distance_category WHEN 'Short' THEN 1 WHEN 'Medium' THEN 2
                                  WHEN 'Long' THEN 3 ELSE 4 END;

-- 9. Driver performance by experience level
SELECT v.experience_level,
       COUNT(DISTINCT v.driver_id)  AS drivers,
       COUNT(*)                     AS deliveries,
       ROUND(100.0 * SUM(CASE WHEN v.status = 'Delivered' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN v.status <> 'In-Transit' THEN 1 ELSE 0 END), 0), 2)                    AS success_rate_pct,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)                AS delayed_pct,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)                  AS avg_delay_hours,
       ROUND(AVG(v.rating), 2)                 AS avg_rating
FROM vw_delivery_master v
WHERE 1=1 AND v.experience_level IS NOT NULL
GROUP BY v.experience_level
ORDER BY CASE v.experience_level WHEN 'Junior' THEN 1 WHEN 'Mid' THEN 2
                                 WHEN 'Senior' THEN 3 ELSE 4 END;

-- 10. Day of week analysis
SELECT v.day_of_week,
       COUNT(*)         AS deliveries,
       ROUND(100.0 * SUM(CASE WHEN v.is_delayed = 1 THEN 1 ELSE 0 END) / COUNT(*), 2)    AS delayed_pct,
       ROUND(AVG(CASE WHEN v.status IN ('Delivered', 'Delayed') THEN COALESCE(v.delay_hours, 0) END), 2)      AS avg_delay_hours,
       ROUND(AVG(v.rating), 2)     AS avg_rating
FROM vw_delivery_master v
WHERE 1=1 AND v.day_of_week IS NOT NULL
GROUP BY v.day_of_week, v.day_of_week_num
ORDER BY v.day_of_week_num;

-- E1. Drivers with no shipments (LEFT JOIN)
SELECT dr.driver_id, dr.name
FROM drivers dr
LEFT JOIN shipments s ON s.driver_id = dr.driver_id
WHERE s.shipment_id IS NULL;

-- E2. Routes with above-average delay (subquery)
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
LIMIT 10;

-- E3. Deliveries without customer feedback (LEFT JOIN)
SELECT COUNT(*) AS deliveries_without_feedback
FROM deliveries d
LEFT JOIN feedback f ON f.delivery_id = d.delivery_id
WHERE f.feedback_id IS NULL;
