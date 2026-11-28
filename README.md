# LogiTrack: Supply Chain & Logistics Performance Analytics

End-to-end analytics project: raw CSVs -> cleaning -> SQL database -> features -> EDA -> hypothesis tests -> Streamlit dashboard -> business insights.



## Structure
| Path | Purpose |
|---|---|
| `src/utils.py` | paths, DB engine (credentials from env), loaders |
| `src/data_cleaning.py` | quality report + cleaning + FK integrity |
| `src/feature_engineering.py` | master join + features (delivery days, is_delayed, categories, month/day/hour) |
| `src/load_to_sql.py` | create DB, load tables, verify |
| `src/queries.py` | all dashboard SQL (single source of truth) |
| `src/stats_tests.py` | paired t, one-sample t, Pearson, Spearman, Z-score |
| `src/insights.py` | Observation -> Interpretation -> Impact generator |
| `sql/schema.sql` | tables, PK/FK, indexes, `vw_delivery_master` view |
| `dashboard/app.py` | Streamlit app (6 tabs, 6 SQL-driven sidebar filters) |

## Key design decisions
- **Cleaning:** medians for missing numerics; invalid categories -> `Unknown`; negative delay -> 0; ratings outside 1-5 -> NULL; duplicates and orphan FK rows removed; `actual_dt < shipment_dt` set to NULL; one feedback per delivery (latest kept).
- **Features:** weight and distance categories are quartiles; experience: Junior <=2, Mid 3-5, Senior 6-10, Expert >10 years. Edit bins in `feature_engineering.py` to match business definitions.
- **KPI rules** (also shown in the dashboard):
  - Success rate = Delivered / (Delivered + Delayed + Cancelled); In-Transit excluded.
  - Average delay = mean `delay_hours` for Delivered/Delayed; NULL -> 0.
  - Average rating ignores NULL ratings.
- All charts and KPIs query `vw_delivery_master` with the sidebar filters applied (bound parameters, no string-built values).

## Key findings

### Statistical tests (alpha = 0.05)
| Test | Result |
|---|---|
| Paired t-test, delivery time Q1 vs Q2 (75 drivers) | t=0.75, p=0.455 - no significant change |
| One-sample t-test, rating vs 4.0 | mean 3.893, p<0.001 - rating is significantly **below** target |
| Pearson, distance vs delay hours | r=-0.031, p=0.106 - no linear relationship |
| Spearman, experience vs rating | rho=0.030, p=0.100 - no relationship |
| Z-score on delay hours | 90 shipments with abs(Z)>3 (max delay about 48h) |

### Business insights

## 1. Delivery performance
- **Observation:** Success rate is 78.2% (16.8% Delayed, 4.9% Cancelled). 64.6% of all deliveries had some lateness (delay_hours > 0), mostly small delays on 'Delivered' orders.
- **Interpretation:** Delays are the main failure mode, ahead of cancellations; minor lateness is widespread and normal.
- **Business Impact:** Focus on cutting severe delays (status Delayed) first; the success rate is limited mostly by them.

## 2. Route efficiency
- **Observation:** 'Delhi -> Hyderabad' has the highest Delayed rate (46.7% of 15 deliveries); best is 'Mumbai -> Bangalore' (0.0%). Differences across routes: p=0.0676.
- **Interpretation:** Route-to-route differences are within random variation (small samples per route); do not over-read single routes.
- **Business Impact:** Do not re-plan routes on this evidence alone; gather more volume per lane first.

## 3. Driver efficiency
- **Observation:** Delayed rate: Junior 17.6% vs Expert 14.9%; avg delay 7.2h vs 6.2h; avg rating 3.83 vs 3.94 (p=0.515).
- **Interpretation:** Experience shows no significant effect on delays; the gap is small.
- **Business Impact:** Training budget is better spent on process/route factors than on experience-based assignment; still monitor junior drivers' ratings.

## 4. Vehicle optimisation
- **Observation:** Delayed rate by type: Bike 14.6%, Truck 16.3%, Van 16.6% (p=0.503).
- **Interpretation:** Vehicle types perform about equally; no type is clearly more efficient.
- **Business Impact:** Choose vehicles on capacity and cost; use utilisation (load vs capacity) to right-size the fleet.

## 5. Customer satisfaction
- **Observation:** Average rating: Delivered 4.35, Delayed 2.91, Cancelled 1.91 (p=4.91e-266).
- **Interpretation:** Delivery outcome is the key driver of ratings: severe delays and cancellations cost over a point of rating.
- **Business Impact:** Prioritise on-time delivery and proactive communication for delayed/cancelled orders to protect satisfaction and retention.

## 6. Seasonality
- **Observation:** Delayed rate peaks in 2024-03 (20.7%) and is lowest in 2025-02 (10.6%) (p=0.46).
- **Interpretation:** Monthly swings are not statistically significant, so there is no clear seasonal pattern.
- **Business Impact:** No seasonal capacity change justified by this data.

## 7. Warehouse performance
- **Observation:** Best success rate: Warehouse_2 (82.9%); weakest: Warehouse_9 (72.0%). Delayed-rate differences: p=0.167.
- **Interpretation:** Warehouse gaps are modest and not statistically significant; treat rankings as indicative.
- **Business Impact:** Use warehouse rankings for monitoring, not for major restructuring.

