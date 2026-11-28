"""Step 9: five hypothesis tests / statistical analyses (alpha = 0.05)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

ALPHA = 0.05
COMPLETED = ["Delivered", "Delayed"]      # delivery finished -> delay is meaningful


def _result(test, question, h0, h1, stat_name, stat, p, n, effect=None, note=""):
    reject = bool(p < ALPHA) if pd.notna(p) else False
    return {
        "test": test, "business_question": question, "H0": h0, "H1": h1,
        "statistic": stat, "p_value": p, "n": n, "effect": effect,
        "decision": f"Reject H0 (p={p:.4g} < {ALPHA})" if reject else f"Fail to reject H0 (p={p:.4g} >= {ALPHA})",
        "note": note,
    }


def paired_ttest_q1_q2(m: pd.DataFrame) -> dict:
    """Test 1: same drivers' mean delivery time in Q1 vs Q2."""
    d = m[m["status"].isin(COMPLETED) & m["delivery_hours"].notna() & m["delivery_quarter"].isin(["Q1", "Q2"])]
    piv = d.pivot_table(index="driver_id", columns="delivery_quarter", values="delivery_hours", aggfunc="mean").dropna()
    if len(piv) < 3:
        return {"test": "Paired t-test", "decision": "Not enough drivers with data in both Q1 and Q2"}
    t, p = stats.ttest_rel(piv["Q1"], piv["Q2"])
    diff = piv["Q1"] - piv["Q2"]
    return _result("Paired t-test (Q1 vs Q2)", "Did delivery time change between Q1 and Q2 for the same drivers?",
                   "mu_diff = 0", "mu_diff != 0", "t", t, p, len(piv),
                   effect=f"mean Q1-Q2 = {diff.mean():.2f} h",
                   note="Delivery hours = actual_dt - shipment_dt, averaged per driver per quarter.")


def one_sample_ttest_rating(m: pd.DataFrame, target: float = 4.0) -> dict:
    """Test 2: is mean customer rating different from the target?"""
    r = m["rating"].dropna().astype(float)
    t, p = stats.ttest_1samp(r, target)
    return _result(f"One-sample t-test (target {target})", f"Is the average rating different from {target}?",
                   f"mu = {target}", f"mu != {target}", "t", t, p, len(r),
                   effect=f"sample mean = {r.mean():.3f}")


def pearson_distance_delay(m: pd.DataFrame) -> dict:
    """Test 3: linear correlation of route distance and delay hours."""
    d = m[m["status"].isin(COMPLETED)][["distance_km", "delay_hours"]].dropna()
    r, p = stats.pearsonr(d["distance_km"], d["delay_hours"])
    return _result("Pearson correlation", "Is there a linear relationship between distance and delay hours?",
                   "rho = 0", "rho != 0", "r", r, p, len(d), effect=f"r = {r:.3f}")


def spearman_experience_rating(m: pd.DataFrame) -> dict:
    """Test 4: monotonic correlation of driver experience and customer rating."""
    d = m[["experience", "rating"]].dropna().astype(float)
    rho, p = stats.spearmanr(d["experience"], d["rating"])
    return _result("Spearman correlation", "Do more experienced drivers receive better ratings?",
                   "rho_s = 0", "rho_s != 0", "rho", rho, p, len(d), effect=f"rho = {rho:.3f}")


def zscore_outliers(m: pd.DataFrame, threshold: float = 3.0) -> tuple[dict, pd.DataFrame]:
    """Test 5: Z = (X - mu) / sigma on delay hours; |Z| > 3 flagged."""
    d = m[m["status"].isin(COMPLETED) & m["delay_hours"].notna()].copy()
    d["z_score"] = (d["delay_hours"] - d["delay_hours"].mean()) / d["delay_hours"].std(ddof=0)
    out = d[d["z_score"].abs() > threshold].sort_values("z_score", ascending=False)
    summary = {"test": "Z-score analysis", "business_question": "Which shipments have unusually high delays?",
               "n": len(d), "outliers": len(out), "decision": f"{len(out)} shipments with |Z| > {threshold}",
               "p_value": np.nan, "statistic": np.nan, "effect": f"mean={d['delay_hours'].mean():.2f}h, sd={d['delay_hours'].std(ddof=0):.2f}h"}
    cols = ["delivery_id", "shipment_id", "route_id", "driver_name", "route_type", "delay_hours", "z_score"]
    return summary, out[cols]


def run_all(m: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    z_summary, outliers = zscore_outliers(m)
    results = [paired_ttest_q1_q2(m), one_sample_ttest_rating(m), pearson_distance_delay(m),
               spearman_experience_rating(m), z_summary]
    cols = ["test", "business_question", "n", "statistic", "p_value", "effect", "decision"]
    return pd.DataFrame(results).reindex(columns=cols), outliers
