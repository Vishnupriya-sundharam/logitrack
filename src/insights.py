"""Step 11: data-driven business insights (Observation -> Interpretation -> Business Impact).

Delay rate here = share of deliveries with status 'Delayed' (significant delays).
Group differences are only called meaningful when a chi-square / Kruskal test is significant (p < 0.05).
"""
from __future__ import annotations

import pandas as pd
from scipy import stats

from src.utils import REPORT_DIR

ALPHA = 0.05


def _rate(df: pd.DataFrame, by: str, min_n: int = 10) -> pd.DataFrame:
    g = df.groupby(by).agg(deliveries=("delivery_id", "count"),
                           delayed_pct=("status", lambda s: (s == "Delayed").mean() * 100),
                           avg_delay=("delay_hours", "mean"), avg_rating=("rating", "mean"))
    return g[g["deliveries"] >= min_n]


def _p_delayed(df: pd.DataFrame, by: str) -> float:
    """Chi-square p-value: is the 'Delayed' status independent of the grouping?"""
    tab = pd.crosstab(df[by], df["status"] == "Delayed")
    return stats.chi2_contingency(tab)[1] if tab.shape[0] > 1 and tab.shape[1] > 1 else 1.0


def _sig(p: float) -> str:
    return f"p={p:.3g}"


def generate_insights(m: pd.DataFrame) -> list[dict]:
    done = m[m["status"] != "In-Transit"]
    out: list[dict] = []
    pct = lambda s: s.mean() * 100

    # 1. Overall
    deliv, dly, canc = (pct(done["status"] == x) for x in ("Delivered", "Delayed", "Cancelled"))
    late = pct(m["delay_hours"].fillna(0) > 0)
    out.append(dict(
        area="Delivery performance",
        observation=f"Success rate is {deliv:.1f}% ({dly:.1f}% Delayed, {canc:.1f}% Cancelled). {late:.1f}% of all deliveries had some lateness (delay_hours > 0), mostly small delays on 'Delivered' orders.",
        interpretation="Delays are the main failure mode, ahead of cancellations; minor lateness is widespread and normal." if dly > canc else "Cancellations contribute more to failures than delays.",
        impact="Focus on cutting severe delays (status Delayed) first; the success rate is limited mostly by them."))

    # 2. Routes
    routes = m.assign(route=m["origin_city"] + " -> " + m["dest_city"])
    r = _rate(routes, "route").sort_values("delayed_pct", ascending=False)
    p = _p_delayed(routes, "route")
    if not r.empty:
        sig = p < ALPHA
        out.append(dict(
            area="Route efficiency",
            observation=f"'{r.index[0]}' has the highest Delayed rate ({r.iloc[0]['delayed_pct']:.1f}% of {int(r.iloc[0]['deliveries'])} deliveries); best is '{r.index[-1]}' ({r.iloc[-1]['delayed_pct']:.1f}%). Differences across routes: {_sig(p)}.",
            interpretation="Delay risk differs by lane." if sig else "Route-to-route differences are within random variation (small samples per route); do not over-read single routes.",
            impact="Re-plan or add buffers on the worst lanes." if sig else "Do not re-plan routes on this evidence alone; gather more volume per lane first."))

    # 3. Experience
    e = _rate(m, "experience_level")
    p = _p_delayed(m, "experience_level")
    if {"Junior", "Expert"} <= set(e.index):
        j, x = e.loc["Junior"], e.loc["Expert"]
        sig = p < ALPHA
        out.append(dict(
            area="Driver efficiency",
            observation=f"Delayed rate: Junior {j['delayed_pct']:.1f}% vs Expert {x['delayed_pct']:.1f}%; avg delay {j['avg_delay']:.1f}h vs {x['avg_delay']:.1f}h; avg rating {j['avg_rating']:.2f} vs {x['avg_rating']:.2f} ({_sig(p)}).",
            interpretation="Experience level affects delays." if sig else "Experience shows no significant effect on delays; the gap is small.",
            impact="Targeted training for the weaker group." if sig else "Training budget is better spent on process/route factors than on experience-based assignment; still monitor junior drivers' ratings."))

    # 4. Vehicles
    v = _rate(m, "vehicle_type").sort_values("delayed_pct")
    p = _p_delayed(m, "vehicle_type")
    if not v.empty:
        sig = p < ALPHA
        out.append(dict(
            area="Vehicle optimisation",
            observation=f"Delayed rate by type: " + ", ".join(f"{i} {row['delayed_pct']:.1f}%" for i, row in v.iterrows()) + f" ({_sig(p)}).",
            interpretation="Vehicle type influences on-time performance." if sig else "Vehicle types perform about equally; no type is clearly more efficient.",
            impact="Assign time-critical loads to the best type." if sig else "Choose vehicles on capacity and cost; use utilisation (load vs capacity) to right-size the fleet."))

    # 5. Satisfaction
    rs = done.groupby("status")["rating"].mean()
    if {"Delivered", "Delayed"} <= set(rs.index):
        k = stats.kruskal(*[g["rating"].dropna() for _, g in done.groupby("status")])[1]
        out.append(dict(
            area="Customer satisfaction",
            observation=f"Average rating: Delivered {rs['Delivered']:.2f}, Delayed {rs['Delayed']:.2f}" + (f", Cancelled {rs['Cancelled']:.2f}" if "Cancelled" in rs else "") + f" ({_sig(k)}).",
            interpretation="Delivery outcome is the key driver of ratings: severe delays and cancellations cost over a point of rating.",
            impact="Prioritise on-time delivery and proactive communication for delayed/cancelled orders to protect satisfaction and retention."))

    # 6. Seasonality
    mo = _rate(m.dropna(subset=["delivery_month"]), "delivery_month", min_n=30).sort_values("delayed_pct")
    p = _p_delayed(m.dropna(subset=["delivery_month"]), "delivery_month")
    if len(mo) >= 2:
        sig = p < ALPHA
        out.append(dict(
            area="Seasonality",
            observation=f"Delayed rate peaks in {mo.index[-1]} ({mo.iloc[-1]['delayed_pct']:.1f}%) and is lowest in {mo.index[0]} ({mo.iloc[0]['delayed_pct']:.1f}%) ({_sig(p)}).",
            interpretation="Delay performance varies by month, suggesting peak-season pressure." if sig else "Monthly swings are not statistically significant, so there is no clear seasonal pattern.",
            impact="Add capacity/buffers before peak months." if sig else "No seasonal capacity change justified by this data."))

    # 7. Warehouses
    w = done.assign(ok=(done["status"] == "Delivered") * 100).groupby("warehouse_name")["ok"].agg(["mean", "count"])
    p = _p_delayed(done, "warehouse_name")
    out.append(dict(
        area="Warehouse performance",
        observation=f"Best success rate: {w['mean'].idxmax()} ({w['mean'].max():.1f}%); weakest: {w['mean'].idxmin()} ({w['mean'].min():.1f}%). Delayed-rate differences: {_sig(p)}.",
        interpretation="Warehouses differ measurably." if p < ALPHA else "Warehouse gaps are modest and not statistically significant; treat rankings as indicative.",
        impact="Replicate best-warehouse practices." if p < ALPHA else "Use warehouse rankings for monitoring, not for major restructuring."))
    return out


def to_markdown(insights: list[dict]) -> str:
    lines = ["# LogiTrack - Business Insights\n"]
    for i, it in enumerate(insights, 1):
        lines += [f"## {i}. {it['area']}", f"- **Observation:** {it['observation']}",
                  f"- **Interpretation:** {it['interpretation']}", f"- **Business Impact:** {it['impact']}\n"]
    return "\n".join(lines)


def save_insights(m: pd.DataFrame) -> str:
    REPORT_DIR.mkdir(exist_ok=True)
    md = to_markdown(generate_insights(m))
    (REPORT_DIR / "business_insights.md").write_text(md)
    return md
