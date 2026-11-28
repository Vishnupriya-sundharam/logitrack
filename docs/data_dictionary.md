# LogiTrack Data Dictionary

Relationships: warehouses, drivers, vehicles, routes (1) -> shipments (many); shipments (1) -> deliveries (many); deliveries (1) -> feedback (one kept per delivery after cleaning).

## warehouses (15 rows)
| Column | Type | Description |
|---|---|---|
| warehouse_id | INT, PK | Unique warehouse identifier |
| name | VARCHAR | Warehouse name |
| city / state | VARCHAR | Location |
| capacity | INT | Storage capacity (units) |

## drivers (75 rows)
| Column | Type | Description |
|---|---|---|
| driver_id | INT, PK | Unique driver identifier |
| name | VARCHAR | Driver name |
| experience | INT | Years of experience |
| rating | FLOAT | Average driver rating (1-5) |
| join_date | DATE | Joining date |

## vehicles (45 rows)
| Column | Type | Description |
|---|---|---|
| vehicle_id | INT, PK | Unique vehicle identifier |
| vehicle_type | VARCHAR | Truck, Van, Bike |
| capacity_kg | INT | Load capacity in kg |
| fuel_type | VARCHAR | Diesel, Petrol, Electric |
| status | VARCHAR | Active, Maintenance, Retired |

## routes (150 rows)
| Column | Type | Description |
|---|---|---|
| route_id | INT, PK | Unique route identifier |
| origin_city / dest_city | VARCHAR | Start and destination city |
| distance_km | FLOAT | Route distance |
| route_type | VARCHAR | Express, Standard, Economy |

## shipments (3,000 rows)
| Column | Type | Description |
|---|---|---|
| shipment_id | INT, PK | Unique shipment identifier |
| warehouse_id, driver_id, vehicle_id, route_id | INT, FK | Origin warehouse, assigned driver, assigned vehicle, route taken |
| shipment_dt | DATETIME | Shipment date/time |
| weight_kg | FLOAT | Shipment weight |
| priority | VARCHAR | High, Medium, Low |

## deliveries (3,000 rows)
| Column | Type | Description |
|---|---|---|
| delivery_id | INT, PK | Unique delivery identifier |
| shipment_id | INT, FK | Related shipment |
| actual_dt | DATETIME | Actual delivery time |
| status | VARCHAR | Delivered, Delayed, In-Transit, Cancelled |
| delay_hours | FLOAT | Hours delayed (0 if on time) |

## feedback (3,000 rows)
| Column | Type | Description |
|---|---|---|
| feedback_id | INT, PK | Unique feedback identifier |
| delivery_id | INT, FK | Related delivery |
| rating | INT | Customer rating (1-5) |
| comment | TEXT | Customer comment |
| feedback_dt | DATE | Feedback date |

## Engineered features (table `delivery_features`, joined in view `vw_delivery_master`)
| Feature | Rule |
|---|---|
| delivery_hours / delivery_days | actual_dt - shipment_dt |
| is_delayed | 1 if delay_hours > 0 |
| weight_category | Quartiles: Light, Medium, Heavy, Very Heavy |
| distance_category | Quartiles: Short, Medium, Long, Very Long |
| experience_level | Junior (<=2 yrs), Mid (3-5), Senior (6-10), Expert (>10) |
| delivery_month, delivery_quarter, day_of_week, delivery_hour | Derived from actual_dt (shipment_dt if missing) |
| shipment_date | Date part of shipment_dt (used by the dashboard date filter) |

## Data notes
- Status vs delay: 'Delivered' orders can carry small delays (up to about 20 h); 'Delayed' status marks delays of 2 h or more. Both views are shown in the dashboard.
- Cancelled and In-Transit deliveries have delay_hours = 0 and are excluded from average-delay and success-rate calculations where noted.