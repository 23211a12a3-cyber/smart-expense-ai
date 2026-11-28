# AI-Powered Smart Expense & Financial Insight System

![Dashboard](screenshots/dashboard.png)
![Unusual expenses](screenshots/anomalies.png)

Track expenses, get a next-month spending forecast, and see unusual spends flagged automatically.

**Stack:** Flask, MongoDB (pymongo), scikit-learn, HTML/CSS/JavaScript, Chart.js

## Run

```bash
pip install -r requirements.txt
python app.py          # open http://127.0.0.1:5000
```

MongoDB is optional while developing: if it is not running on `localhost:27017`,
the app uses in-memory storage. Set `MONGO_URI` to use Atlas or another host.

Click **Load sample data** to see the charts, forecast and anomalies immediately.

## How the AI part works

- **Expense prediction:** linear regression on monthly totals (average if under 3 months of data).
- **Anomaly detection:** Isolation Forest per category on log-scaled amounts; z-score fallback for categories with little data.
- **Insights:** month-over-month change, top category, budget usage.

## Structure

- `app.py` routes and storage (MongoDB or memory)
- `ml.py` prediction, anomaly detection, insights
- `templates/`, `static/` dashboard UI
