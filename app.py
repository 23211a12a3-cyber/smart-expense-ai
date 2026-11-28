import os, random
from datetime import date, timedelta
from flask import Flask, jsonify, render_template, request
import ml

app = Flask(__name__)
CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Health", "Entertainment", "Other"]


class Store:
    """MongoDB when reachable, otherwise in-memory so the app always runs."""
    def __init__(self):
        self.mem, self.budget, self.col, self.meta = [], 0, None, None
        try:
            from pymongo import MongoClient
            client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"),
                                 serverSelectionTimeoutMS=1500)
            client.admin.command("ping")
            db = client[os.getenv("MONGO_DB", "smart_expense")]
            self.col, self.meta = db.expenses, db.meta
            print("Using MongoDB")
        except Exception:
            print("MongoDB not reachable, using in-memory storage")

    def all(self):
        if self.col is None:
            return sorted(self.mem, key=lambda e: e["date"], reverse=True)
        rows = [{**d, "id": str(d.pop("_id"))} for d in self.col.find()]
        return sorted(rows, key=lambda e: e["date"], reverse=True)

    def add(self, doc):
        if self.col is None:
            doc["id"] = str(len(self.mem) + 1) + str(random.randint(100, 999))
            self.mem.append(doc)
        else:
            self.col.insert_one(dict(doc))

    def add_many(self, docs):
        for d in docs:
            self.add(d)

    def delete(self, eid):
        if self.col is None:
            self.mem = [e for e in self.mem if e["id"] != eid]
        else:
            from bson import ObjectId
            self.col.delete_one({"_id": ObjectId(eid)})

    def get_budget(self):
        if self.meta is None:
            return self.budget
        d = self.meta.find_one({"_id": "budget"})
        return d["value"] if d else 0

    def set_budget(self, v):
        if self.meta is None:
            self.budget = v
        else:
            self.meta.update_one({"_id": "budget"}, {"$set": {"value": v}}, upsert=True)


store = Store()


@app.get("/")
def index():
    return render_template("index.html", categories=CATEGORIES)


@app.get("/api/expenses")
def list_expenses():
    return jsonify(store.all())


@app.post("/api/expenses")
def add_expense():
    d = request.get_json(force=True)
    try:
        amount = float(d["amount"])
        day = date.fromisoformat(d["date"]).isoformat()
    except (KeyError, ValueError):
        return jsonify(error="Enter a valid amount and date."), 400
    if amount <= 0 or d.get("category") not in CATEGORIES:
        return jsonify(error="Amount must be positive and category valid."), 400
    store.add({"amount": amount, "category": d["category"], "date": day,
               "note": str(d.get("note", ""))[:80]})
    return jsonify(ok=True), 201


@app.delete("/api/expenses/<eid>")
def delete_expense(eid):
    store.delete(eid)
    return jsonify(ok=True)


@app.route("/api/budget", methods=["GET", "POST"])
def budget():
    if request.method == "POST":
        store.set_budget(max(float(request.get_json(force=True).get("budget", 0)), 0))
    return jsonify(budget=store.get_budget())


@app.get("/api/insights")
def insights():
    ex, b = store.all(), store.get_budget()
    return jsonify(
        monthly=ml.monthly_totals(ex),
        forecast=ml.predict_next_month(ex),
        category_forecast=ml.predict_by_category(ex),
        anomalies=ml.detect_anomalies(ex),
        tips=ml.build_insights(ex, b),
        budget=b,
    )


@app.post("/api/seed")
def seed():
    """Add 5 months of sample data, including a few unusual spends."""
    rng, today, docs = random.Random(7), date.today(), []
    base = {"Food": (80, 450), "Transport": (30, 200), "Shopping": (200, 1500),
            "Bills": (800, 1200), "Health": (100, 600), "Entertainment": (150, 800)}
    for i in range(150):
        cat = rng.choice(list(base))
        lo, hi = base[cat]
        docs.append({"amount": round(rng.uniform(lo, hi), 2), "category": cat,
                     "date": (today - timedelta(days=rng.randint(0, 150))).isoformat(),
                     "note": "Sample"})
    for cat, amt in [("Food", 6200), ("Shopping", 14800), ("Transport", 3900)]:
        docs.append({"amount": amt, "category": cat,
                     "date": (today - timedelta(days=rng.randint(1, 40))).isoformat(),
                     "note": "Sample (unusual)"})
    store.add_many(docs)
    return jsonify(ok=True, added=len(docs))


if __name__ == "__main__":
    app.run(debug=True)
