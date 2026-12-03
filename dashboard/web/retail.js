const numberFormat = new Intl.NumberFormat("tr-TR");
const gbpFormat = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
  maximumFractionDigits: 2,
});
const page = document.body.dataset.page;
const errorBox = document.querySelector("#page-error");

async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Sunucu ${response.status} yanıtı verdi.`);
  }
  return response.json();
}

function setText(selector, value) {
  const element = document.querySelector(selector);
  if (element) element.textContent = value ?? "—";
}

function appendCell(row, value, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = value === null || value === undefined || value === "" ? "—" : String(value);
  row.append(cell);
}

function renderTable(selector, rows, columns, emptyMessage = "Kayıt bulunamadı") {
  const body = document.querySelector(selector);
  if (!body) return;
  body.replaceChildren();
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = columns.length;
    cell.className = "table-empty";
    cell.textContent = emptyMessage;
    row.append(cell);
    body.append(row);
    return;
  }
  for (const item of rows) {
    const row = document.createElement("tr");
    for (const column of columns) {
      const raw = item[column.key];
      let value = column.format ? column.format(raw, item) : raw;
      appendCell(row, value, column.numeric ? "numeric-cell" : "");
    }
    if (body.id === "customer-rows") {
      row.tabIndex = 0;
      row.classList.add("retail-selectable-row");
      row.addEventListener("click", () => loadCustomerProfile(item.customer_id));
      row.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          loadCustomerProfile(item.customer_id);
        }
      });
    }
    body.append(row);
  }
}

function renderChart(selector, rows, { label = "month", value = "net_sales_gbp", unit = gbpFormat } = {}) {
  const chart = document.querySelector(selector);
  if (!chart) return;
  chart.replaceChildren();
  if (!rows.length) {
    chart.textContent = "Grafik için yeterli kayıt yok.";
    return;
  }
  const max = Math.max(...rows.map((row) => Math.abs(Number(row[value]) || 0)), 1);
  for (const item of rows) {
    const line = document.createElement("div");
    line.className = "retail-bar-row";
    const title = document.createElement("span");
    title.className = "retail-bar-label";
    title.textContent = item[label] ?? "—";
    const track = document.createElement("span");
    track.className = "retail-bar-track";
    const fill = document.createElement("span");
    fill.className = "retail-bar-fill";
    fill.style.width = `${Math.max(1, Math.abs(Number(item[value]) || 0) / max * 100)}%`;
    track.append(fill);
    const amount = document.createElement("span");
    amount.className = "retail-bar-value";
    amount.textContent = unit === numberFormat
      ? numberFormat.format(Number(item[value]) || 0)
      : unit.format(Number(item[value]) || 0);
    line.append(title, track, amount);
    chart.append(line);
  }
}

function renderList(selector, rows, formatter) {
  const container = document.querySelector(selector);
  if (!container) return;
  container.replaceChildren();
  if (!rows.length) {
    container.textContent = "Gösterilecek kayıt yok.";
    return;
  }
  const list = document.createElement("div");
  list.className = "retail-list";
  rows.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "retail-list-row";
    const rank = document.createElement("span");
    rank.className = "retail-rank";
    rank.textContent = String(index + 1).padStart(2, "0");
    const details = document.createElement("span");
    details.className = "retail-list-details";
    const title = document.createElement("strong");
    title.textContent = formatter.title(item);
    const subtitle = document.createElement("small");
    subtitle.textContent = formatter.subtitle(item);
    details.append(title, subtitle);
    row.append(rank, details);
    list.append(row);
  });
  container.append(list);
}

function formatCurrency(value) {
  return value === null || value === undefined ? "—" : gbpFormat.format(Number(value) || 0);
}

async function loadOverview() {
  const [kpis, monthly, products, countries] = await Promise.all([
    apiFetch("/api/analytics/kpis"),
    apiFetch("/api/analytics/sales/monthly"),
    apiFetch("/api/analytics/products/top?limit=6"),
    apiFetch("/api/analytics/sales/by-country?limit=6"),
  ]);
  setText("#kpi-customers", numberFormat.format(kpis.customer_count));
  setText("#kpi-products", numberFormat.format(kpis.product_count));
  setText("#kpi-orders", numberFormat.format(kpis.order_count));
  setText("#kpi-net-sales", formatCurrency(kpis.net_sales_gbp));
  setText("#kpi-return-sales", formatCurrency(kpis.returned_sales_gbp));
  const loadedDate = kpis.warehouse_loaded_at_utc?.slice(0, 10) || "bilinmiyor";
  setText(
    "#last-updated",
    `Veri dönemi ${kpis.first_invoice_date} – ${kpis.last_invoice_date} · Ambar aktarımı ${loadedDate}`,
  );
  renderChart("#overview-sales-chart", monthly);
  renderList("#overview-products", products, {
    title: (item) => item.description || `Ürün ${item.product_id}`,
    subtitle: (item) => `${item.product_id} · ${formatCurrency(item.net_sales_gbp)} net satış`,
  });
  renderList("#overview-countries", countries, {
    title: (item) => item.country,
    subtitle: (item) => `${numberFormat.format(item.order_count)} sipariş · ${formatCurrency(item.net_sales_gbp)}`,
  });
}

async function loadSales() {
  const [monthly, invoices] = await Promise.all([
    apiFetch("/api/analytics/sales/monthly"),
    apiFetch("/api/analytics/invoices/recent?limit=100"),
  ]);
  renderChart("#sales-monthly-chart", monthly);
  renderChart("#sales-return-chart", monthly, {
    value: "returned_sales_gbp",
    unit: gbpFormat,
  });
  renderTable("#invoice-rows", invoices, [
    { key: "invoice_no" },
    { key: "invoice_date" },
    { key: "customer_id" },
    { key: "country" },
    { key: "line_count", numeric: true, format: numberFormat.format },
    { key: "invoice_total_gbp", numeric: true, format: formatCurrency },
    { key: "is_cancellation", format: (value) => value ? "İptal" : "Tamamlandı" },
  ]);
}

async function loadCustomers() {
  const search = document.querySelector("#customer-search-input")?.value.trim() || "";
  const result = await apiFetch(
    `/api/customers?limit=100&offset=0&search=${encodeURIComponent(search)}`,
  );
  setText("#customer-result-count", `${numberFormat.format(result.total)} müşteri · dönem sonu ${result.as_of_date}`);
  renderTable("#customer-rows", result.items, [
    { key: "customer_id" },
    { key: "country" },
    { key: "order_count", numeric: true, format: numberFormat.format },
    { key: "net_sales_gbp", numeric: true, format: formatCurrency },
    { key: "last_purchase_date" },
    { key: "recency_days", numeric: true, format: (value) => value === null ? "—" : numberFormat.format(value) },
  ]);
}

async function loadCustomerProfile(customerId) {
  const profile = await apiFetch(`/api/customers/${encodeURIComponent(customerId)}`);
  const panel = document.querySelector("#customer-profile");
  panel.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = `Customer #${profile.customer.customer_id}`;
  const facts = document.createElement("p");
  facts.className = "data-note";
  facts.textContent = [
    profile.customer.country || "Ülke yok",
    `${profile.customer.order_count} sipariş`,
    `${formatCurrency(profile.customer.net_sales_gbp)} net satış`,
    profile.customer.last_purchase_date
      ? `Son alışveriş ${profile.customer.last_purchase_date} (${profile.customer.recency_days} gün önce)`
      : "Alışveriş geçmişi yok",
  ].join(" · ");
  const invoices = document.createElement("div");
  invoices.className = "retail-list";
  profile.recent_invoices.forEach((item) => {
    const row = document.createElement("div");
    row.className = "retail-list-row";
    row.textContent = `${item.invoice_no} · ${item.invoice_date} · ${formatCurrency(item.net_total_gbp)}${item.is_cancellation ? " · İptal" : ""}`;
    invoices.append(row);
  });
  panel.append(heading, facts, invoices);
}

async function loadProducts() {
  const search = document.querySelector("#product-search-input")?.value.trim() || "";
  const result = await apiFetch(
    `/api/products?limit=100&offset=0&search=${encodeURIComponent(search)}`,
  );
  setText("#product-result-count", `${numberFormat.format(result.total)} ürün`);
  renderTable("#product-rows", result.items, [
    { key: "product_id" },
    { key: "description" },
    { key: "order_count", numeric: true, format: numberFormat.format },
    { key: "units_sold", numeric: true, format: numberFormat.format },
    { key: "net_sales_gbp", numeric: true, format: formatCurrency },
  ]);
}

async function loadActivity() {
  const report = await apiFetch("/api/ml/customer-inactivity?limit=500");
  setText("#activity-as-of", `Dönem sonu ${report.as_of_date} · ${report.assessed_customers} değerlendirilebilir müşteri`);
  setText("#activity-high-count", `${numberFormat.format(report.high_priority_count)} öncelik`);
  setText("#activity-caveat", report.caveat);
  renderTable("#activity-rows", report.customers, [
    { key: "customer_id" },
    { key: "country" },
    { key: "activity_status" },
    { key: "order_count", numeric: true, format: numberFormat.format },
    { key: "recency_days", numeric: true, format: numberFormat.format },
    { key: "priority_score", numeric: true, format: (value) => Number(value).toFixed(3) },
  ]);
}

function renderSegmentProfiles(segments) {
  const container = document.querySelector("#segment-profiles");
  if (!container) return;
  container.replaceChildren();
  for (const [cluster, profile] of Object.entries(segments)) {
    const card = document.createElement("article");
    card.className = "panel segment-profile";
    const kicker = document.createElement("p");
    kicker.className = "panel-kicker";
    kicker.textContent = cluster;
    const title = document.createElement("h3");
    title.textContent = profile.label;
    const count = document.createElement("strong");
    count.textContent = `${numberFormat.format(profile.customer_count)} müşteri`;
    const details = document.createElement("small");
    details.textContent = [
      `Ort. recency ${numberFormat.format(profile.average_recency_days)} gün`,
      `Ort. ${numberFormat.format(profile.average_orders)} sipariş`,
      `Ort. ${formatCurrency(profile.average_net_sales_gbp)}`,
    ].join(" · ");
    card.append(kicker, title, count, details);
    container.append(card);
  }
}

async function loadSegments() {
  const report = await apiFetch("/api/ml/customer-segments");
  setText("#segment-summary", `${report.cluster_count} küme · silhouette ${report.silhouette_score ?? "—"} · ${report.as_of_date}`);
  setText("#segment-caveat", report.caveat);
  renderSegmentProfiles(report.segments);
  renderTable("#segment-rows", report.customers.slice(0, 500), [
    { key: "customer_id" },
    { key: "country" },
    { key: "segment_label" },
    { key: "recency_days", numeric: true, format: numberFormat.format },
    { key: "order_count", numeric: true, format: numberFormat.format },
    { key: "net_sales_gbp", numeric: true, format: formatCurrency },
  ]);
}

async function loadOutliers() {
  const report = await apiFetch("/api/ml/sales-outliers?limit=100");
  setText("#outlier-caveat", `${report.sample_scope} · ${report.sample_size} satır tarandı; ${report.outlier_count} inceleme adayı. ${report.caveat}`);
  renderTable("#outlier-rows", report.results, [
    { key: "line_id" },
    { key: "invoice_no", format: (value, item) => `${value} · ${item.invoice_date}` },
    { key: "product_id", format: (value, item) => `${value} · ${item.description || ""}` },
    { key: "quantity", numeric: true },
    { key: "unit_price_gbp", numeric: true, format: formatCurrency },
    { key: "line_total_gbp", numeric: true, format: formatCurrency },
    { key: "review_priority", numeric: true, format: (value) => Number(value).toFixed(3) },
    { key: "reasons", format: (value) => value.join(" · ") },
  ]);
}

async function loadForecast() {
  const metric = document.querySelector("#forecast-metric")?.value || "net_sales_gbp";
  const horizon = document.querySelector("#forecast-horizon")?.value || "3";
  const report = await apiFetch(
    `/api/ml/forecast?metric=${encodeURIComponent(metric)}&horizon=${encodeURIComponent(horizon)}`,
  );
  setText("#forecast-summary", `${report.metric_label} · ${report.model} · ${report.training_months} tamamlanmış ay`);
  setText("#forecast-caveat", report.caveat);
  renderChart("#forecast-chart", [...report.actuals, ...report.forecast], {
    value: "value",
    unit: metric === "net_sales_gbp" ? gbpFormat : numberFormat,
  });
  renderTable("#forecast-evaluation", report.evaluation, [
    { key: "model" },
    { key: "mae", numeric: true, format: numberFormat.format },
    { key: "rmse", numeric: true, format: numberFormat.format },
    { key: "backtest_points", numeric: true, format: numberFormat.format },
  ]);
}

async function loadQuality() {
  const report = await apiFetch("/api/data-quality");
  setText("#quality-summary", `${report.quality_score}% · ${numberFormat.format(report.total_records)} kayıt · ${report.quality_issues} kalite sorunu`);
  setText("#quality-integrity", `SQLite: ${report.sqlite_integrity}`);
  renderTable("#quality-rows", report.tables, [
    { key: "table" },
    { key: "description" },
    { key: "total_records", numeric: true, format: numberFormat.format },
    { key: "invalid_records", numeric: true, format: numberFormat.format },
    { key: "duplicates", numeric: true, format: numberFormat.format },
    { key: "quality_score", numeric: true, format: (value) => `${value}%` },
  ]);
}

async function loadGeneric() {
  const paths = {
    catalog: "/api/catalog",
    lineage: "/api/lineage",
    sources: "/api/data-sources",
    warehouse: "/api/data-warehouse",
    system: "/api/system/health",
    logs: "/api/logs?limit=100",
  };
  const report = await apiFetch(paths[page]);
  const output = document.querySelector("#generic-report");
  if (output) output.textContent = JSON.stringify(report, null, 2);
}

async function loadPage() {
  const dot = document.querySelector("#top-status-dot");
  const status = document.querySelector("#top-status");
  const sideStatus = document.querySelector("#sidebar-status");
  if (dot) dot.classList.remove("is-error");
  if (status) status.textContent = "Yükleniyor";
  if (sideStatus) sideStatus.textContent = "Veri okunuyor";
  if (errorBox) errorBox.textContent = "";
  try {
    if (page === "overview") await loadOverview();
    else if (page === "sales") await loadSales();
    else if (page === "customers") await loadCustomers();
    else if (page === "products") await loadProducts();
    else if (page === "activity") await loadActivity();
    else if (page === "segments") await loadSegments();
    else if (page === "anomalies") await loadOutliers();
    else if (page === "forecast") await loadForecast();
    else if (page === "quality") await loadQuality();
    else if (page !== "analyst") await loadGeneric();
    if (status) status.textContent = "Veri hazır";
    if (sideStatus) sideStatus.textContent = "UCI Retail ambarı bağlı";
    document.querySelectorAll(".status-dot").forEach((item) => item.classList.add("is-ready"));
    if (page !== "overview") setText("#last-updated", "Kaynak: UCI Online Retail · 2010–2011");
  } catch (error) {
    if (status) status.textContent = "Veri yüklenemedi";
    if (sideStatus) sideStatus.textContent = "Bağlantı veya ambarı kontrol edin";
    document.querySelectorAll(".status-dot").forEach((item) => {
      item.classList.remove("is-ready");
      item.classList.add("is-error");
    });
    if (errorBox) errorBox.textContent = error.message;
  }
}

function addMessage(role, text) {
  const messages = document.querySelector("#chat-messages");
  const message = document.createElement("div");
  message.className = role === "user" ? "user-message" : "assistant-message";
  const content = document.createElement("p");
  content.textContent = text;
  message.append(content);
  messages.append(message);
  messages.scrollTop = messages.scrollHeight;
}

async function askAnalyst(question) {
  addMessage("user", question);
  const send = document.querySelector("#send-button");
  if (send) send.disabled = true;
  try {
    const result = await apiFetch("/api/ai/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const sources = result.data_source ? `\nKaynak: ${result.data_source}` : "";
    addMessage("assistant", `${result.cevap}${sources}`);
  } catch (error) {
    addMessage("assistant", `İstek tamamlanamadı: ${error.message}`);
  } finally {
    if (send) send.disabled = false;
  }
}

document.querySelector("#refresh-button")?.addEventListener("click", loadPage);
document.querySelector("#nav-toggle")?.addEventListener("click", (event) => {
  const button = event.currentTarget;
  const open = button.getAttribute("aria-expanded") !== "true";
  button.setAttribute("aria-expanded", String(open));
  document.querySelector("#primary-nav")?.classList.toggle("is-open", open);
});
document.querySelector("#customer-search-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  loadCustomers();
});
document.querySelector("#product-search-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  loadProducts();
});
document.querySelector("#outlier-refresh")?.addEventListener("click", loadOutliers);
document.querySelector("#forecast-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  loadForecast();
});
document.querySelector("#question-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  const input = document.querySelector("#question-input");
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  askAnalyst(question);
});
document.querySelectorAll("[data-question]").forEach((button) => {
  button.addEventListener("click", () => askAnalyst(button.dataset.question));
});

loadPage();
