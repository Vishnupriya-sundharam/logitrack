-- LogiTrack schema (portable across MySQL 8+ and SQLite 3.25+)
DROP VIEW IF EXISTS vw_delivery_master;
DROP TABLE IF EXISTS delivery_features;
DROP TABLE IF EXISTS feedback;
DROP TABLE IF EXISTS deliveries;
DROP TABLE IF EXISTS shipments;
DROP TABLE IF EXISTS routes;
DROP TABLE IF EXISTS vehicles;
DROP TABLE IF EXISTS drivers;
DROP TABLE IF EXISTS warehouses;

CREATE TABLE warehouses (
    warehouse_id INTEGER PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    city         VARCHAR(100),
    state        VARCHAR(100),
    capacity     INTEGER
);

CREATE TABLE drivers (
    driver_id  INTEGER PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    experience INTEGER,
    rating     FLOAT,
    join_date  DATE
);

CREATE TABLE vehicles (
    vehicle_id   INTEGER PRIMARY KEY,
    vehicle_type VARCHAR(20),
    capacity_kg  INTEGER,
    fuel_type    VARCHAR(20),
    status       VARCHAR(20)
);

CREATE TABLE routes (
    route_id    INTEGER PRIMARY KEY,
    origin_city VARCHAR(100),
    dest_city   VARCHAR(100),
    distance_km FLOAT,
    route_type  VARCHAR(20)
);

CREATE TABLE shipments (
    shipment_id  INTEGER PRIMARY KEY,
    warehouse_id INTEGER NOT NULL,
    driver_id    INTEGER NOT NULL,
    vehicle_id   INTEGER NOT NULL,
    route_id     INTEGER NOT NULL,
    shipment_dt  DATETIME,
    weight_kg    FLOAT,
    priority     VARCHAR(10),
    FOREIGN KEY (warehouse_id) REFERENCES warehouses (warehouse_id),
    FOREIGN KEY (driver_id)    REFERENCES drivers (driver_id),
    FOREIGN KEY (vehicle_id)   REFERENCES vehicles (vehicle_id),
    FOREIGN KEY (route_id)     REFERENCES routes (route_id)
);

CREATE TABLE deliveries (
    delivery_id INTEGER PRIMARY KEY,
    shipment_id INTEGER NOT NULL,
    actual_dt   DATETIME,
    status      VARCHAR(20),
    delay_hours FLOAT,
    FOREIGN KEY (shipment_id) REFERENCES shipments (shipment_id)
);

CREATE TABLE feedback (
    feedback_id INTEGER PRIMARY KEY,
    delivery_id INTEGER NOT NULL,
    rating      INTEGER CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT,
    feedback_dt DATE,
    FOREIGN KEY (delivery_id) REFERENCES deliveries (delivery_id)
);

-- Engineered features (Step 7), one row per delivery
CREATE TABLE delivery_features (
    delivery_id       INTEGER PRIMARY KEY,
    shipment_date     VARCHAR(10),
    delivery_days     FLOAT,
    delivery_hours    FLOAT,
    is_delayed        INTEGER,
    weight_category   VARCHAR(20),
    distance_category VARCHAR(20),
    experience_level  VARCHAR(20),
    delivery_month    VARCHAR(7),
    delivery_quarter  VARCHAR(2),
    day_of_week       VARCHAR(10),
    day_of_week_num   INTEGER,
    delivery_hour     INTEGER,
    FOREIGN KEY (delivery_id) REFERENCES deliveries (delivery_id)
);

CREATE INDEX idx_shipments_warehouse ON shipments (warehouse_id);
CREATE INDEX idx_shipments_driver    ON shipments (driver_id);
CREATE INDEX idx_shipments_vehicle   ON shipments (vehicle_id);
CREATE INDEX idx_shipments_route     ON shipments (route_id);
CREATE INDEX idx_deliveries_shipment ON deliveries (shipment_id);
CREATE INDEX idx_feedback_delivery   ON feedback (delivery_id);

-- Denormalised analytics view: every dashboard query reads from here
CREATE VIEW vw_delivery_master AS
SELECT d.delivery_id, d.shipment_id, d.status, d.delay_hours, d.actual_dt,
       s.shipment_dt, s.weight_kg, s.priority,
       w.warehouse_id, w.name AS warehouse_name, w.city AS warehouse_city,
       dr.driver_id, dr.name AS driver_name, dr.experience, dr.rating AS driver_rating,
       v.vehicle_id, v.vehicle_type, v.capacity_kg,
       r.route_id, r.origin_city, r.dest_city, r.route_type, r.distance_km,
       f.rating, f.feedback_dt,
       ft.shipment_date, ft.delivery_days, ft.delivery_hours, ft.is_delayed,
       ft.weight_category, ft.distance_category, ft.experience_level,
       ft.delivery_month, ft.delivery_quarter, ft.day_of_week, ft.day_of_week_num,
       ft.delivery_hour
FROM deliveries d
INNER JOIN shipments  s  ON s.shipment_id  = d.shipment_id
INNER JOIN warehouses w  ON w.warehouse_id = s.warehouse_id
INNER JOIN drivers    dr ON dr.driver_id   = s.driver_id
INNER JOIN vehicles   v  ON v.vehicle_id   = s.vehicle_id
INNER JOIN routes     r  ON r.route_id     = s.route_id
LEFT  JOIN feedback   f  ON f.delivery_id  = d.delivery_id
LEFT  JOIN delivery_features ft ON ft.delivery_id = d.delivery_id
