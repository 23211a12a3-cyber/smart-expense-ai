"""ML helpers: expense prediction, anomaly detection, insights."""
from collections import defaultdict
from datetime import date
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression


def monthly_totals(expenses):
    totals = defaultdict(float)
    for e in expenses:
        totals[e["date"][:7]] += e["amount"]
    return dict(sorted(totals.items()))


def next_month_key(key):
    y, m = map(int, key.split("-"))
    return f"{y + (m == 12)}-{1 if m == 12 else m + 1:02d}"


def predict_next_month(expenses):
    """Linear regression on monthly totals (mean if fewer than 3 months)."""
    totals = monthly_totals(expenses)
    if not totals:
        return None
    keys, vals = list(totals), np.array(list(totals.values()))
    nxt = next_month_key(keys[-1])
    if len(vals) < 3:
        return {"month": nxt, "amount": round(float(vals.mean()), 2)}
    X = np.arange(len(vals)).reshape(-1, 1)
    pred = LinearRegression().fit(X, vals).predict([[len(vals)]])[0]
    return {"month": nxt, "amount": round(max(float(pred), 0), 2)}


def predict_by_category(expenses):
    """Average monthly spend per category over the last 3 months."""
    months = sorted({e["date"][:7] for e in expenses})[-3:]
    sums = defaultdict(float)
    for e in expenses:
        if e["date"][:7] in months:
            sums[e["category"]] += e["amount"]
    n = max(len(months), 1)
    return {c: round(v / n, 2) for c, v in sorted(sums.items(), key=lambda x: -x[1])}


def detect_anomalies(expenses):
    """Flag unusual expenses per category using Isolation Forest.
    Categories with too little data fall back to a z-score rule."""
    flagged = []
    by_cat = defaultdict(list)
    for e in expenses:
        by_cat[e["category"]].append(e)
    for cat, items in by_cat.items():
        amounts = np.array([i["amount"] for i in items])
        if len(items) >= 10:
            model = IsolationForest(contamination=0.08, random_state=42)
            labels = model.fit_predict(np.log1p(amounts).reshape(-1, 1))
            # only flag unusually HIGH spends
            mask = (labels == -1) & (amounts > np.median(amounts))
        elif len(items) >= 4 and amounts.std() > 0:
            mask = (amounts - amounts.mean()) / amounts.std() > 1.8
        else:
            continue
        typical = float(np.median(amounts))
        for item, is_out in zip(items, mask):
            if is_out:
                flagged.append({**item, "typical": round(typical, 2),
                                "times_typical": round(item["amount"] / typical, 1) if typical else 0})
    return sorted(flagged, key=lambda x: x["date"], reverse=True)


def build_insights(expenses, budget):
    out = []
    if not expenses:
        return out
    totals = monthly_totals(expenses)
    keys = list(totals)
    this = keys[-1]
    out.append(f"You spent {totals[this]:,.0f} in {this}.")
    if len(keys) > 1 and totals[keys[-2]] > 0:
        change = (totals[this] - totals[keys[-2]]) / totals[keys[-2]] * 100
        word = "more" if change > 0 else "less"
        out.append(f"That is {abs(change):.0f}% {word} than {keys[-2]}.")
    cats = defaultdict(float)
    for e in expenses:
        if e["date"].startswith(this):
            cats[e["category"]] += e["amount"]
    if cats:
        top = max(cats, key=cats.get)
        share = cats[top] / sum(cats.values()) * 100
        out.append(f"{top} is your biggest category this month at {share:.0f}% of spending.")
    if budget:
        used = totals[this] / budget * 100
        if used >= 100:
            out.append(f"You are over your monthly budget by {totals[this] - budget:,.0f}.")
        elif used >= 80:
            out.append(f"You have used {used:.0f}% of your monthly budget.")
        else:
            out.append(f"You have {budget - totals[this]:,.0f} left in this month's budget.")
    return out
