from __future__ import annotations


def dashboard_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CognEye Observability</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f7f8f6;
      --panel: #ffffff;
      --ink: #18201c;
      --muted: #61706a;
      --line: #d8dfda;
      --green: #087f5b;
      --violet: #4f46e5;
      --amber: #b7791f;
      --red: #b42318;
      --shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 14px;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 24px;
      border-bottom: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.92);
      position: sticky;
      top: 0;
      z-index: 2;
    }
    h1 { font-size: 18px; margin: 0; letter-spacing: 0; }
    main { max-width: 1280px; margin: 0 auto; padding: 20px 24px 40px; }
    .actions { display: flex; gap: 8px; align-items: center; }
    button, input {
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      min-height: 36px;
      border-radius: 8px;
      padding: 0 12px;
      font: inherit;
    }
    button { cursor: pointer; }
    button.primary { background: var(--ink); color: white; border-color: var(--ink); }
    .grid { display: grid; gap: 12px; }
    .kpis { grid-template-columns: repeat(6, minmax(130px, 1fr)); }
    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }
    .kpi { padding: 14px; min-height: 88px; }
    .label { color: var(--muted); font-size: 12px; }
    .value { font-size: 24px; font-weight: 700; margin-top: 8px; }
    .value.good { color: var(--green); }
    .value.warn { color: var(--amber); }
    .value.bad { color: var(--red); }
    .section { margin-top: 18px; }
    .section h2 { font-size: 15px; margin: 0 0 10px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
    th { color: var(--muted); font-size: 12px; font-weight: 600; }
    tbody tr:hover { background: #f4f7f5; }
    code { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; }
    .pill {
      display: inline-flex;
      align-items: center;
      min-height: 22px;
      padding: 0 8px;
      border-radius: 999px;
      background: #eef2f0;
      color: var(--ink);
      font-size: 12px;
      white-space: nowrap;
    }
    .pill.high { color: white; background: var(--red); }
    .pill.medium { color: #3d2b05; background: #f6d98d; }
    .pill.low { color: white; background: var(--violet); }
    .split { grid-template-columns: 1.25fr 0.75fr; align-items: start; }
    .empty { color: var(--muted); padding: 18px; }
    @media (max-width: 980px) {
      .kpis, .split { grid-template-columns: 1fr 1fr; }
    }
    @media (max-width: 640px) {
      header { align-items: stretch; flex-direction: column; }
      main { padding: 14px; }
      .kpis, .split { grid-template-columns: 1fr; }
      th:nth-child(3), td:nth-child(3) { display: none; }
      .actions { flex-wrap: wrap; }
      input { width: 100%; }
    }
  </style>
</head>
<body>
  <header>
    <h1>CognEye Observability</h1>
    <div class="actions">
      <input id="apiKey" type="password" placeholder="API key" aria-label="API key">
      <button id="saveKey">Save</button>
      <button class="primary" id="refresh">Refresh</button>
    </div>
  </header>
  <main>
    <section class="grid kpis" id="kpis"></section>
    <section class="grid split section">
      <div>
        <h2>Recent Traces</h2>
        <div class="panel"><table>
          <thead><tr><th>Trace</th><th>Status</th><th>Session</th><th>Spans</th><th>Alerts</th><th>Started</th></tr></thead>
          <tbody id="traces"></tbody>
        </table></div>
      </div>
      <div>
        <h2>Security Alerts</h2>
        <div class="panel"><table>
          <thead><tr><th>Severity</th><th>Rule</th><th>Trace</th></tr></thead>
          <tbody id="alerts"></tbody>
        </table></div>
      </div>
    </section>
  </main>
  <script>
    const keyInput = document.getElementById("apiKey");
    keyInput.value = localStorage.getItem("cogneye.apiKey") || "dev-key";
    document.getElementById("saveKey").onclick = () => {
      localStorage.setItem("cogneye.apiKey", keyInput.value);
      load();
    };
    document.getElementById("refresh").onclick = load;

    function headers() {
      return { "Authorization": "Bearer " + keyInput.value };
    }
    async function getJson(path) {
      const res = await fetch(path, { headers: headers() });
      if (!res.ok) throw new Error(await res.text());
      return await res.json();
    }
    function fmt(value, digits = 0) {
      if (value === null || value === undefined) return "-";
      if (typeof value === "number") return value.toLocaleString(undefined, { maximumFractionDigits: digits });
      return String(value);
    }
    function kpi(label, value, cls = "") {
      return `<div class="panel kpi"><div class="label">${label}</div><div class="value ${cls}">${value}</div></div>`;
    }
    async function load() {
      try {
        const [summary, traces, alerts] = await Promise.all([
          getJson("/v1/metrics/summary"),
          getJson("/v1/traces?limit=25"),
          getJson("/v1/security/alerts?limit=25"),
        ]);
        document.getElementById("kpis").innerHTML = [
          kpi("Traces", fmt(summary.trace_count)),
          kpi("Spans", fmt(summary.span_count)),
          kpi("P95 latency", fmt(summary.p95_latency_ms, 1) + " ms"),
          kpi("Errors", fmt(summary.error_count), summary.error_count ? "bad" : "good"),
          kpi("Tokens", fmt(summary.total_tokens)),
          kpi("Security alerts", fmt(summary.security_alert_count), summary.security_alert_count ? "warn" : "good"),
        ].join("");
        document.getElementById("traces").innerHTML = traces.length ? traces.map(t => `
          <tr>
            <td><code>${t.trace_id}</code><br>${escapeHtml(t.name)}</td>
            <td><span class="pill">${escapeHtml(t.status)}</span></td>
            <td>${escapeHtml(t.session_id || "-")}</td>
            <td>${fmt(t.span_count)}</td>
            <td>${fmt(t.alert_count)}</td>
            <td>${escapeHtml(t.started_at)}</td>
          </tr>`).join("") : `<tr><td colspan="6" class="empty">No traces yet.</td></tr>`;
        document.getElementById("alerts").innerHTML = alerts.length ? alerts.map(a => `
          <tr>
            <td><span class="pill ${escapeHtml(a.severity)}">${escapeHtml(a.severity)}</span></td>
            <td>${escapeHtml(a.rule_id)}<br><span class="label">${escapeHtml(a.title)}</span></td>
            <td><code>${escapeHtml(a.trace_id || "-")}</code></td>
          </tr>`).join("") : `<tr><td colspan="3" class="empty">No alerts.</td></tr>`;
      } catch (err) {
        document.getElementById("kpis").innerHTML = `<div class="panel empty">Failed to load data: ${escapeHtml(String(err.message || err))}</div>`;
      }
    }
    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }
    load();
  </script>
</body>
</html>"""

