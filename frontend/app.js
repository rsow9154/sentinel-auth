const API = "http://localhost:8000";

// ── Geo slider ────────────────────────────────────────────────────────────────
const geoSlider = document.getElementById("f-geo");
const geoVal    = document.getElementById("f-geo-val");
geoSlider.addEventListener("input", () => {
  geoVal.textContent = parseFloat(geoSlider.value).toFixed(2);
});

// ── Health check ──────────────────────────────────────────────────────────────
async function checkHealth() {
  try {
    const res = await fetch(`${API}/health`);
    const data = await res.json();
    if (data.status === "ok") {
      document.getElementById("live-badge").textContent = "● LIVE";
      document.getElementById("docker-status").textContent = "running";
      loadStats();
    }
  } catch {
    document.getElementById("live-badge").textContent = "● OFFLINE";
    document.getElementById("live-badge").style.borderColor = "var(--warn)";
    document.getElementById("live-badge").style.color = "var(--warn)";
    document.getElementById("live-badge").style.background = "#1f1208";
  }
}

// ── Load stats ────────────────────────────────────────────────────────────────
async function loadStats() {
  try {
    const res  = await fetch(`${API}/stats`);
    const data = await res.json();
    const total = data.total_requests || 0;
    const blocked = data.blocked || 0;
    const ok = data.ok || 0;
    const pct = total > 0 ? Math.round((ok / total) * 100) : 100;

    document.getElementById("rpm").textContent = total;
    document.getElementById("blocked").textContent = blocked;
    document.getElementById("sec-score").textContent = pct + "%";
  } catch {}
}

// ── Analyze ───────────────────────────────────────────────────────────────────
async function analyze() {
  const btn = document.getElementById("btn-analyze");
  btn.disabled = true;
  btn.textContent = "Analyse en cours...";

  const payload = {
    ip:                document.getElementById("f-ip").value   || null,
    username:          document.getElementById("f-user").value || null,
    hour:              parseInt(document.getElementById("f-hour").value) || null,
    day_of_week:       parseInt(document.getElementById("f-day").value)  || null,
    geo_anomaly_score: parseFloat(geoSlider.value),
  };

  try {
    const res  = await fetch(`${API}/analyze`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(payload),
    });
    const data = await res.json();
    renderResult(data);
    addLog(data);
    updateChart(data.global_risk);
    loadStats();
  } catch (err) {
    alert("Erreur : backend inaccessible. Lance `docker compose up` d'abord.");
  } finally {
    btn.disabled = false;
    btn.textContent = "⚡ Analyser";
  }
}

// ── Render result ─────────────────────────────────────────────────────────────
function renderResult(data) {
  const box = document.getElementById("result-box");
  box.classList.remove("hidden");

  const decEl = document.getElementById("result-decision");
  decEl.textContent = data.decision;
  decEl.className = "result-decision " + {
    OK:      "decision-ok",
    ALERT:   "decision-alert",
    BLOCKED: "decision-blocked",
  }[data.decision];

  const riskColor = data.global_risk > 0.7
    ? "var(--warn)"
    : data.global_risk > 0.45
    ? "#f59e0b"
    : "var(--accent)";

  document.getElementById("result-risk").textContent  = (data.global_risk * 100).toFixed(0) + "% risque";
  document.getElementById("result-risk").style.color  = riskColor;
  document.getElementById("result-reason").textContent = data.reason;

  const detailsEl = document.getElementById("result-details");
  detailsEl.innerHTML = data.details.map(d => `
    <div class="detail-row">
      <span class="detail-name">${d.model}</span>
      <span class="detail-score">${(d.risk_score * 100).toFixed(0)}%</span>
      <span class="detail-tag ${d.is_anomaly ? "tag-block" : "tag-ok"}">${d.is_anomaly ? "ANOMALIE" : "OK"}</span>
    </div>
  `).join("");
}

// ── Log ───────────────────────────────────────────────────────────────────────
function addLog(data) {
  const logs = document.getElementById("logs");
  const empty = logs.querySelector(".log-empty");
  if (empty) empty.remove();

  const now = new Date();
  const t = [now.getHours(), now.getMinutes(), now.getSeconds()]
    .map(n => String(n).padStart(2, "0")).join(":");

  const tagClass = { OK: "tag-ok", ALERT: "tag-warn", BLOCKED: "tag-block" }[data.decision];
  const tagText  = { OK: "OK", ALERT: "ALERTE", BLOCKED: "BLOQUÉ" }[data.decision];

  const el = document.createElement("div");
  el.className = "log-entry";
  el.innerHTML = `
    <span class="log-time">${t}</span>
    <span class="log-msg">${data.username} @ ${data.ip}</span>
    <span class="log-tag ${tagClass}">${tagText}</span>
  `;
  logs.insertBefore(el, logs.firstChild);
  if (logs.children.length > 8) logs.removeChild(logs.lastChild);
}

// ── Chart ─────────────────────────────────────────────────────────────────────
const chartData = Array.from({ length: 60 }, () => Math.random() * 0.3);

const chart = new Chart(document.getElementById("chart").getContext("2d"), {
  type: "line",
  data: {
    labels: Array.from({ length: 60 }, (_, i) => i === 59 ? "now" : `-${59 - i}s`),
    datasets: [
      {
        data: [...chartData],
        borderColor: "#00e5a0",
        borderWidth: 1.5,
        pointRadius: 0,
        fill: true,
        backgroundColor: (ctx) => {
          const g = ctx.chart.ctx.createLinearGradient(0, 0, 0, 90);
          g.addColorStop(0, "rgba(0,229,160,0.2)");
          g.addColorStop(1, "rgba(0,229,160,0)");
          return g;
        },
        tension: 0.4,
      },
      {
        data: chartData.map(v => v > 0.6 ? v : null),
        borderColor: "#ff6b35",
        borderWidth: 0,
        pointRadius: 4,
        pointBackgroundColor: "#ff6b35",
        showLine: false,
      },
    ],
  },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, tooltip: { enabled: false } },
    scales: {
      x: { display: false },
      y: { display: false, min: 0, max: 1 },
    },
    animation: { duration: 400 },
  },
});

function updateChart(risk) {
  chartData.shift();
  chartData.push(risk);
  chart.data.datasets[0].data = [...chartData];
  chart.data.datasets[1].data = chartData.map(v => v > 0.6 ? v : null);
  chart.update();
}

// ── Animate bars ──────────────────────────────────────────────────────────────
setTimeout(() => {
  document.getElementById("b1").style.width = "94%";
  document.getElementById("b2").style.width = "87%";
  document.getElementById("b3").style.width = "91%";
  document.getElementById("b4").style.width = "79%";
}, 300);

// ── Init ──────────────────────────────────────────────────────────────────────
checkHealth();
setInterval(loadStats, 5000);
