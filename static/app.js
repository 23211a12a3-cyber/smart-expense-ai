const $ = (id) => document.getElementById(id);
const money = (n) => Number(n).toLocaleString(undefined, { maximumFractionDigits: 0 });
let trendChart, catChart;

$("date").value = new Date().toISOString().slice(0, 10);

async function api(url, opts) {
  const r = await fetch(url, opts && { headers: { "Content-Type": "application/json" }, ...opts });
  return r.json();
}

function row(cells) {
  const tr = document.createElement("tr");
  cells.forEach((c) => {
    const td = document.createElement("td");
    if (c instanceof Node) td.appendChild(c); else td.textContent = c;
    tr.appendChild(td);
  });
  return tr;
}

async function refresh() {
  const [expenses, ins] = await Promise.all([api("/api/expenses"), api("/api/insights")]);
  $("budget").value = ins.budget || "";

  if (ins.forecast) {
    $("fc-amount").textContent = money(ins.forecast.amount);
    $("fc-month").textContent = "Forecast for " + ins.forecast.month;
  } else {
    $("fc-amount").textContent = "–";
    $("fc-month").textContent = "Add expenses to see a prediction.";
  }
  $("tips").replaceChildren(...ins.tips.map((t) => Object.assign(document.createElement("li"), { textContent: t })));

  const labels = Object.keys(ins.monthly), values = Object.values(ins.monthly);
  const fLabels = ins.forecast ? [...labels, ins.forecast.month] : labels;
  const actual = [...values, ...(ins.forecast ? [null] : [])];
  const predicted = ins.forecast ? [...values.map(() => null), ins.forecast.amount] : [];
  if (ins.forecast && values.length) predicted[values.length - 1] = values[values.length - 1];
  trendChart?.destroy();
  trendChart = new Chart($("trend"), {
    type: "line",
    data: { labels: fLabels, datasets: [
      { label: "Actual", data: actual, borderColor: "#0f6b5c", tension: .25 },
      { label: "Predicted", data: predicted, borderColor: "#c4402f", borderDash: [6, 4], tension: .25 },
    ] },
  });

  const latest = labels[labels.length - 1];
  const sums = {};
  expenses.filter((e) => e.date.startsWith(latest)).forEach((e) => (sums[e.category] = (sums[e.category] || 0) + e.amount));
  catChart?.destroy();
  catChart = new Chart($("cats"), {
    type: "bar",
    data: { labels: Object.keys(sums), datasets: [
      { label: "Spent", data: Object.values(sums), backgroundColor: "#0f6b5c" },
      { label: "Usual monthly", data: Object.keys(sums).map((c) => ins.category_forecast[c] || 0), backgroundColor: "#9bb8b0" },
    ] },
  });

  $("anom").tBodies[0].replaceChildren(...(ins.anomalies.length
    ? ins.anomalies.map((a) => row([a.date, a.category, Object.assign(document.createElement("span"), { className: "flag", textContent: money(a.amount) + " (" + a.times_typical + "x usual)" }), money(a.typical), a.note]))
    : [row(["No unusual expenses found."])]));

  $("list").tBodies[0].replaceChildren(...(expenses.length
    ? expenses.slice(0, 25).map((e) => {
        const b = Object.assign(document.createElement("button"), { className: "del", type: "button", textContent: "Delete" });
        b.onclick = async () => { await api("/api/expenses/" + e.id, { method: "DELETE" }); refresh(); };
        return row([e.date, e.category, money(e.amount), e.note, b]);
      })
    : [row(["No expenses yet. Add one above or load sample data."])]));
}

$("form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const res = await api("/api/expenses", { method: "POST", body: JSON.stringify({
    amount: $("amount").value, category: $("category").value, date: $("date").value, note: $("note").value }) });
  $("msg").textContent = res.error || "Expense saved.";
  if (!res.error) { $("amount").value = ""; $("note").value = ""; refresh(); }
});

$("budget").addEventListener("change", async () => {
  await api("/api/budget", { method: "POST", body: JSON.stringify({ budget: $("budget").value || 0 }) });
  refresh();
});

$("seed").addEventListener("click", async () => { await api("/api/seed", { method: "POST" }); refresh(); });

refresh();
