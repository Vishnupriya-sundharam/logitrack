# LogiTrack - Business Insights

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
