const numberFormat = new Intl.NumberFormat("tr-TR");
const currencyFormat = new Intl.NumberFormat("tr-TR", {
  style: "currency",
  currency: "TRY",
  maximumFractionDigits: 0,
});
const compactCurrencyFormat = new Intl.NumberFormat("tr-TR", {
  style: "currency",
  currency: "TRY",
  notation: "compact",
  maximumFractionDigits: 1,
});
const pageName = document.body.dataset.page;

const elements = {
  customers: document.querySelector("#kpi-customers"),
  accounts: document.querySelector("#kpi-accounts"),
  transactions: document.querySelector("#kpi-transactions"),
  volume: document.querySelector("#kpi-volume"),
  volumeCaption: document.querySelector("#kpi-volume-caption"),
  monthlyChart: document.querySelector("#monthly-chart"),
  channelChart: document.querySelector("#channel-chart"),
  expenseChart: document.querySelector("#expense-chart"),
  channelTotal: document.querySelector("#channel-total"),
  expenseTotal: document.querySelector("#expense-total"),
  lastUpdated: document.querySelector("#last-updated"),
  topStatus: document.querySelector("#top-status"),
  sidebarStatus: document.querySelector("#sidebar-status"),
  period: document.querySelector("#period-select"),
  refreshButton: document.querySelector("#refresh-button"),
  questionForm: document.querySelector("#question-form"),
  questionInput: document.querySelector("#question-input"),
  sendButton: document.querySelector("#send-button"),
  messages: document.querySelector("#chat-messages"),
  suggestions: document.querySelector("#suggestion-list"),
  chatContext: document.querySelector("#chat-context"),
  anomalyButton: document.querySelector("#anomaly-scan-button"),
  anomalySummary: document.querySelector("#anomaly-summary"),
  anomalyResults: document.querySelector("#anomaly-results"),
  channelDonut: document.querySelector("#channel-donut"),
  segmentDonut: document.querySelector("#segment-donut"),
  accountStatusDonut: document.querySelector("#account-status-donut"),
  segmentChart: document.querySelector("#segment-chart"),
  cityChart: document.querySelector("#city-chart"),
  accountTypeChart: document.querySelector("#account-type-chart"),
  accountStatusChart: document.querySelector("#account-status-chart"),
  transactionTypeChart: document.querySelector("#transaction-type-chart"),
  expenseCategoryChart: document.querySelector("#expense-category-chart"),
  segmentTotal: document.querySelector("#segment-total"),
  cityTotal: document.querySelector("#city-total"),
  accountTypeTotal: document.querySelector("#account-type-total"),
  accountStatusTotal: document.querySelector("#account-status-total"),
  transactionTypeTotal: document.querySelector("#transaction-type-total"),
  expenseCategoryTotal: document.querySelector("#expense-category-total"),
  recentTransactions: document.querySelector("#recent-transactions"),
  qualityScore: document.querySelector("#quality-score"),
  qualityInvalid: document.querySelector("#quality-invalid"),
  qualityRecords: document.querySelector("#quality-records"),
  qualityCheckedAt: document.querySelector("#quality-checked-at"),
  qualityTableBody: document.querySelector("#quality-table-body"),
  qualityIssues: document.querySelector("#quality-issues"),
  etlLastStatus: document.querySelector("#etl-last-status"),
  etlLastRun: document.querySelector("#etl-last-run"),
  etlLastProcessed: document.querySelector("#etl-last-processed"),
  etlLastDuration: document.querySelector("#etl-last-duration"),
  etlRunsBody: document.querySelector("#etl-runs-body"),
  lineageUpdated: document.querySelector("#lineage-updated"),
  lineageList: document.querySelector("#lineage-list"),
  catalogUpdated: document.querySelector("#catalog-updated"),
  catalogTableCount: document.querySelector("#catalog-table-count"),
  catalogGrid: document.querySelector("#catalog-grid"),
  customerSearchForm: document.querySelector("#customer-search-form"),
  customerSearchInput: document.querySelector("#customer-search-input"),
  customerResultCount: document.querySelector("#customer-result-count"),
  customerListBody: document.querySelector("#customer-list-body"),
  customerPageLabel: document.querySelector("#customer-page-label"),
  customerPrevious: document.querySelector("#customer-prev"),
  customerNext: document.querySelector("#customer-next"),
  customer360: document.querySelector("#customer-360"),
  segmentModelFeatures: document.querySelector("#segment-model-features"),
  segmentCustomerTotal: document.querySelector("#segment-customer-total"),
  segmentClusterTotal: document.querySelector("#segment-cluster-total"),
  segmentSummaryGrid: document.querySelector("#customer-segments-grid"),
  segmentCustomerRows: document.querySelector("#segment-customer-rows"),
  churnModelName: document.querySelector("#churn-model-name"),
  churnCutoff: document.querySelector("#churn-cutoff"),
  churnHighCount: document.querySelector("#churn-high-count"),
  churnAuc: document.querySelector("#churn-auc"),
  churnEvaluationNote: document.querySelector("#churn-evaluation-note"),
  churnCaveat: document.querySelector("#churn-caveat"),
  churnCustomerRows: document.querySelector("#churn-customer-rows"),
  churnFeatureImpact: document.querySelector("#churn-feature-impact-list"),
  forecastGrid: document.querySelector("#forecast-grid"),
  forecastHorizon: document.querySelector("#forecast-horizon"),
  sourceGrid: document.querySelector("#source-grid"),
  warehouseTableCount: document.querySelector("#warehouse-table-count"),
  warehouseRecordCount: document.querySelector("#warehouse-record-count"),
  warehouseSize: document.querySelector("#warehouse-size"),
  warehouseTables: document.querySelector("#warehouse-tables"),
  accountSearchForm: document.querySelector("#account-search-form"),
  accountSearchInput: document.querySelector("#account-search-input"),
  accountResultCount: document.querySelector("#account-result-count"),
  accountListBody: document.querySelector("#account-list-body"),
  accountPageLabel: document.querySelector("#account-page-label"),
  accountPrevious: document.querySelector("#account-prev"),
  accountNext: document.querySelector("#account-next"),
  revenueChart: document.querySelector("#revenue-chart"),
  systemTitle: document.querySelector("#system-status-title"),
  systemBadge: document.querySelector("#system-status-badge"),
  systemGrid: document.querySelector("#system-health-grid"),
  logsRows: document.querySelector("#logs-rows"),
  logsCount: document.querySelector("#logs-count"),
  logsStatusFilter: document.querySelector("#logs-status-filter"),
  customerGrowthChart: document.querySelector("#customer-growth-chart"),
  customerCohortRows: document.querySelector("#customer-cohort-rows"),
  customerActivityRows: document.querySelector("#customer-activity-rows"),
  clvCaveat: document.querySelector("#clv-caveat"),
  clvChart: document.querySelector("#clv-chart"),
};

let monthlyRows = [];
let anomalySummaryState = null;
let currentMode = "sql";
let currentChartMode = "line";
let isLoading = false;
let customerOffset = 0;
let customerTotal = 0;
let customerSearch = "";
let selectedCustomerId = null;
const customerPageSize = 25;
let accountOffset = 0;
let accountTotal = 0;
let accountSearch = "";
const accountPageSize = 25;

function getPageRequests() {
  const logStatus = elements.logsStatusFilter?.value;
  const logStatusQuery = logStatus ? `&status_code=${encodeURIComponent(logStatus)}` : "";
  const portfolioRequests = {
    segments: "/api/analytics/customers/by-segment", cities: "/api/analytics/customers/by-city",
    accountTypes: "/api/analytics/accounts/by-type", accountStatuses: "/api/analytics/accounts/by-status",
    growth: "/api/analytics/customers/growth", cohorts: "/api/analytics/customers/cohorts?max_age_months=12&cohort_months=6",
    customerActivity: "/api/analytics/customers/activity", clv: "/api/analytics/customers/clv",
  };
  return {
    overview: {
      kpis: "/api/analytics/kpis", monthly: "/api/analytics/transactions/monthly",
      channels: "/api/analytics/transactions/by-channel", types: "/api/analytics/transactions/by-type",
      departments: "/api/analytics/expenses/by-department", categories: "/api/analytics/expenses/by-category",
      revenue: "/api/revenue", ...portfolioRequests,
    },
    transactions: {
      monthly: "/api/analytics/transactions/monthly",
      channels: "/api/analytics/transactions/by-channel",
      types: "/api/analytics/transactions/by-type",
    },
    expenses: { departments: "/api/analytics/expenses/by-department", categories: "/api/analytics/expenses/by-category" },
    portfolio: portfolioRequests,
    activity: {
      channels: "/api/analytics/transactions/by-channel", types: "/api/analytics/transactions/by-type",
      categories: "/api/analytics/expenses/by-category",
    },
    records: { recentTransactions: "/api/analytics/transactions/recent?limit=100" },
    quality: { quality: "/api/data-quality" },
    etl: { etlRuns: "/api/etl/runs?limit=25" },
    lineage: { lineage: "/api/lineage" },
    catalog: { catalog: "/api/catalog" },
    customers: { customers: `/api/customers?limit=${customerPageSize}&offset=${customerOffset}&search=${encodeURIComponent(customerSearch)}` },
    accounts: { accounts: `/api/accounts?limit=${accountPageSize}&offset=${accountOffset}&search=${encodeURIComponent(accountSearch)}` },
    data_sources: { sources: "/api/data-sources" },
    warehouse: { warehouse: "/api/data-warehouse" },
    revenue: { revenue: "/api/revenue" },
    system: { system: "/api/system/health" },
    logs: { logs: `/api/logs?limit=100${logStatusQuery}` },
    segments: { segments: "/api/ml/segments?clusters=4" },
    churn: { churn: "/api/ml/churn?limit=2000" },
    forecast: {
      transactionForecast: `/api/ml/forecast?metric=transaction_volume&horizon=${elements.forecastHorizon?.value || 3}`,
      revenueForecast: `/api/ml/forecast?metric=revenue_proxy&horizon=${elements.forecastHorizon?.value || 3}`,
      expenseForecast: `/api/ml/forecast?metric=expenses&horizon=${elements.forecastHorizon?.value || 3}`,
    },
  }[pageName] || {};
}

function setWarehouseStatus(state, message) {
  elements.topStatus.textContent = message;
  elements.sidebarStatus.textContent = message;
  for (const dot of document.querySelectorAll("#top-status-dot, #sidebar-status-dot")) {
    dot.classList.toggle("is-ready", state === "ready");
    dot.classList.toggle("is-error", state === "error");
  }
}

async function getJson(path) {
  const response = await apiFetch(path, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Sunucu ${response.status} yanıtı verdi.`);
  return response.json();
}

async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = sessionStorage.getItem("vega_access_token");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && location.pathname !== "/login") {
    sessionStorage.removeItem("vega_access_token");
    const next = `${location.pathname}${location.search}`;
    location.assign(`/login?next=${encodeURIComponent(next)}`);
    throw new Error("Oturum gerekli; giriş sayfasına yönlendiriliyorsunuz.");
  }
  return response;
}

function setText(element, value) {
  element.textContent = value;
}

function renderKpis(data) {
  setText(elements.customers, numberFormat.format(data.customer_count ?? 0));
  setText(elements.accounts, numberFormat.format(data.account_count ?? 0));
  setText(elements.transactions, numberFormat.format(data.transaction_count ?? 0));
  setText(elements.volume, compactCurrencyFormat.format(data.gross_transaction_volume ?? 0));
  setText(elements.volumeCaption, `Net hareket ${currencyFormat.format(data.transaction_volume ?? 0)}`);
}

function formatMonth(month) {
  const [year, index] = month.split("-").map(Number);
  return new Intl.DateTimeFormat("tr-TR", { month: "short" })
    .format(new Date(Date.UTC(year, index - 1, 1)))
    .replace(".", "");
}

function renderMonthlyChart() {
  const limit = elements.period.value === "all" ? monthlyRows.length : Number(elements.period.value);
  const rows = monthlyRows.slice(-limit);
  elements.monthlyChart.replaceChildren();

  if (!rows.length) {
    elements.monthlyChart.textContent = "Gösterilecek işlem verisi bulunamadı.";
    elements.monthlyChart.classList.add("chart-empty");
    return;
  }
  elements.monthlyChart.classList.remove("chart-empty");

  const values = rows.map((row) => Number(row.total_amount) || 0);
  const positiveMax = Math.max(...values, 0);
  const negativeMax = Math.abs(Math.min(...values, 0));
  const hasNegative = negativeMax > 0;
  const plotMax = Math.max(positiveMax, negativeMax, 1);
  const negativeSpace = hasNegative ? (negativeMax / (positiveMax + negativeMax)) * 100 : 0;
  const axisValues = hasNegative
    ? [positiveMax, positiveMax / 2, 0, -negativeMax / 2, -negativeMax]
    : [plotMax, plotMax * 0.66, plotMax * 0.33, 0];
  const axis = axisValues.map((value) => compactCurrencyFormat.format(value).replace("₺", ""));
  elements.monthlyChart.style.setProperty("--zero-position", `${negativeSpace}%`);
  elements.monthlyChart.dataset.axis = axis.join("\n");
  elements.monthlyChart.classList.toggle("has-negative", hasNegative);
  elements.monthlyChart.classList.toggle("is-line-chart", currentChartMode === "line");

  if (currentChartMode === "line") {
    renderMonthlyLineChart(rows, values);
    return;
  }

  rows.forEach((row, index) => {
    const value = Number(row.total_amount) || 0;
    let barHeight = 0;
    if (value < 0) {
      barHeight = (Math.abs(value) / negativeMax) * negativeSpace;
    } else if (positiveMax > 0) {
      barHeight = (value / positiveMax) * (100 - negativeSpace);
    }
    const column = document.createElement("div");
    column.className = "chart-column";

    const barWrap = document.createElement("div");
    barWrap.className = "chart-bar-wrap";
    barWrap.classList.toggle("has-negative", hasNegative);
    const bar = document.createElement("div");
    bar.className = "chart-bar";
    if (value < 0) bar.classList.add("is-negative");
    bar.style.setProperty("--bar-height", `${Math.max(barHeight, 1)}%`);
    bar.style.setProperty("--bar-bottom", value < 0
      ? `calc(${negativeSpace}% - ${Math.max(barHeight, 1)}%)`
      : `${negativeSpace}%`);
    bar.title = `${row.month}: ${currencyFormat.format(value)} · ${numberFormat.format(row.transaction_count)} işlem`;
    bar.setAttribute("aria-label", bar.title);
    barWrap.append(bar);

    const label = document.createElement("span");
    label.className = "chart-label";
    const showYear = index === 0 || index === rows.length - 1 || rows.length <= 6;
    label.textContent = showYear ? `${formatMonth(row.month)} '${row.month.slice(2, 4)}` : formatMonth(row.month);
    column.append(barWrap, label);
    elements.monthlyChart.append(column);
  });
}

function renderMonthlyLineChart(rows, values) {
  const width = 1000;
  const height = 176;
  const inset = 10;
  const minimum = Math.min(...values, 0);
  const maximum = Math.max(...values, 0);
  const span = maximum - minimum || 1;
  const points = rows.map((row, index) => ({
    row,
    value: Number(row.total_amount) || 0,
    x: rows.length === 1 ? width / 2 : inset + (index / (rows.length - 1)) * (width - inset * 2),
    y: inset + ((maximum - (Number(row.total_amount) || 0)) / span) * (height - inset * 2),
  }));
  const zeroY = inset + ((maximum - 0) / span) * (height - inset * 2);
  const svgNamespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNamespace, "svg");
  svg.classList.add("trend-svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Aylık işlem tutarlarının çizgi grafiği");

  const title = document.createElementNS(svgNamespace, "title");
  title.textContent = "Aylara göre net işlem tutarı";
  svg.append(title);

  if (minimum < 0 && maximum > 0) {
    const zeroLine = document.createElementNS(svgNamespace, "line");
    zeroLine.classList.add("trend-zero-line");
    zeroLine.setAttribute("x1", "0");
    zeroLine.setAttribute("x2", String(width));
    zeroLine.setAttribute("y1", String(zeroY));
    zeroLine.setAttribute("y2", String(zeroY));
    svg.append(zeroLine);
  }

  const pathData = points.map((point, index) => `${index ? "L" : "M"}${point.x},${point.y}`).join(" ");
  if (points.length > 1) {
    const area = document.createElementNS(svgNamespace, "path");
    area.classList.add("trend-area");
    area.setAttribute("d", `${pathData} L${points.at(-1).x},${zeroY} L${points[0].x},${zeroY} Z`);
    svg.append(area);
  }

  const line = document.createElementNS(svgNamespace, "path");
  line.classList.add("trend-path");
  line.setAttribute("d", pathData);
  svg.append(line);

  points.forEach((point) => {
    const marker = document.createElementNS(svgNamespace, "circle");
    marker.classList.add("trend-point", point.value < 0 ? "is-negative" : "is-positive");
    marker.setAttribute("cx", String(point.x));
    marker.setAttribute("cy", String(point.y));
    marker.setAttribute("r", "5");
    const markerTitle = document.createElementNS(svgNamespace, "title");
    markerTitle.textContent = `${point.row.month}: ${currencyFormat.format(point.value)} · ${numberFormat.format(point.row.transaction_count)} işlem`;
    marker.append(markerTitle);
    svg.append(marker);
  });

  const labels = document.createElement("div");
  labels.className = "trend-labels";
  labels.style.setProperty("--point-count", String(rows.length));
  points.forEach((point, index) => {
    const label = document.createElement("span");
    label.className = "trend-label";
    const showYear = index === 0 || index === points.length - 1 || points.length <= 6;
    label.textContent = showYear
      ? `${formatMonth(point.row.month)} '${point.row.month.slice(2, 4)}`
      : formatMonth(point.row.month);
    labels.append(label);
  });

  elements.monthlyChart.append(svg, labels);
}

function renderHorizontalChart(target, rows, labelKey, totalElement, showCount = false) {
  target.replaceChildren();
  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "chart-column-empty";
    empty.textContent = "Gösterilecek kayıt yok.";
    target.append(empty);
    setText(totalElement, currencyFormat.format(0));
    return;
  }

  const maxValue = Math.max(...rows.map((row) => Number(row.total_amount) || 0), 1);
  const total = rows.reduce((sum, row) => sum + (Number(row.total_amount) || 0), 0);
  setText(totalElement, compactCurrencyFormat.format(total));

  rows.forEach((row) => {
    const value = Number(row.total_amount) || 0;
    const line = document.createElement("div");
    line.className = "horizontal-row";

    const label = document.createElement("span");
    label.className = "horizontal-label";
    label.textContent = row[labelKey] || "Belirtilmemiş";
    label.title = label.textContent;

    const track = document.createElement("div");
    track.className = "horizontal-track";
    const fill = document.createElement("div");
    fill.className = "horizontal-fill";
    fill.style.setProperty("--bar-width", `${Math.max((value / maxValue) * 100, 1)}%`);
    track.append(fill);

    const detail = document.createElement("span");
    detail.className = "horizontal-value";
    detail.textContent = showCount
      ? `${numberFormat.format(row.transaction_count)} · ${compactCurrencyFormat.format(value)}`
      : compactCurrencyFormat.format(value);
    detail.title = currencyFormat.format(value);

    line.append(label, track, detail);
    target.append(line);
  });
}

function renderDonutChart(target, legend, rows, options = {}) {
  const {
    labelKey = "category",
    valueKey = "item_count",
    centerLabel = "kayıt",
    valueFormat = (value) => numberFormat.format(value),
    colors = ["#23815f", "#477fb5", "#d77b4a", "#61a7a1", "#a1b966", "#8391bf", "#d1a64f", "#7f9b8b"],
  } = options;
  target.replaceChildren();
  legend.replaceChildren();
  const total = rows.reduce((sum, row) => sum + (Number(row[valueKey]) || 0), 0);

  if (!rows.length || total <= 0) {
    target.style.setProperty("--donut-gradient", "conic-gradient(#e7ede9 0 100%)");
    const center = document.createElement("div");
    center.className = "donut-center";
    center.innerHTML = "<strong>0</strong><small>kayıt</small>";
    target.append(center);
    const empty = document.createElement("div");
    empty.className = "chart-column-empty";
    empty.textContent = "Gösterilecek kayıt yok.";
    legend.append(empty);
    return;
  }

  let cursor = 0;
  const gradientParts = [];
  rows.forEach((row, index) => {
    const value = Number(row[valueKey]) || 0;
    const start = cursor;
    cursor += (value / total) * 100;
    const color = colors[index % colors.length];
    gradientParts.push(`${color} ${start}% ${cursor}%`);

    const item = document.createElement("div");
    item.className = "donut-legend-row";
    const swatch = document.createElement("span");
    swatch.className = "donut-swatch";
    swatch.style.setProperty("--donut-color", color);
    const label = document.createElement("span");
    label.className = "donut-label";
    label.textContent = row[labelKey] || "Eksik / bilinmiyor";
    label.title = label.textContent;
    const valueLabel = document.createElement("span");
    valueLabel.className = "donut-value";
    valueLabel.textContent = valueFormat(value);
    valueLabel.title = `${valueFormat(value)} · ${(value / total * 100).toFixed(1)}%`;
    item.append(swatch, label, valueLabel);
    legend.append(item);
  });

  target.style.setProperty("--donut-gradient", `conic-gradient(${gradientParts.join(", ")})`);
  target.setAttribute("aria-label", rows.map((row) => `${row[labelKey]}: ${valueFormat(row[valueKey])}`).join(", "));
  const center = document.createElement("div");
  center.className = "donut-center";
  const totalValue = document.createElement("strong");
  totalValue.textContent = numberFormat.format(total);
  const caption = document.createElement("small");
  caption.textContent = centerLabel;
  center.append(totalValue, caption);
  target.append(center);
}

function renderBreakdownChart(target, rows, totalElement, options = {}) {
  const {
    labelKey = "category",
    valueKey = "item_count",
    detailKey = null,
    valueFormat = (value) => numberFormat.format(value),
    totalFormat = (value) => numberFormat.format(value),
    detailFormat = (value) => numberFormat.format(value),
    detailSuffix = "kayıt",
    color = "#4b9871",
  } = options;
  target.replaceChildren();

  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "chart-column-empty";
    empty.textContent = "Gösterilecek kayıt yok.";
    target.append(empty);
    setText(totalElement, totalFormat(0));
    return;
  }

  const values = rows.map((row) => Number(row[valueKey]) || 0);
  const maximum = Math.max(...values, 1);
  setText(totalElement, totalFormat(values.reduce((sum, value) => sum + value, 0)));

  rows.forEach((row) => {
    const value = Number(row[valueKey]) || 0;
    const line = document.createElement("div");
    line.className = "breakdown-row";

    const label = document.createElement("span");
    label.className = "breakdown-label";
    label.textContent = row[labelKey] || "Eksik / bilinmiyor";
    label.title = label.textContent;

    const track = document.createElement("div");
    track.className = "breakdown-track";
    const bar = document.createElement("div");
    bar.className = "breakdown-fill";
    bar.style.setProperty("--bar-width", `${Math.max((value / maximum) * 100, 1)}%`);
    bar.style.setProperty("--bar-color", color);
    track.append(bar);

    const output = document.createElement("span");
    output.className = "breakdown-value";
    output.textContent = detailKey && row[detailKey] != null
      ? `${valueFormat(value)} · ${detailFormat(Number(row[detailKey]) || 0)} ${detailSuffix}`
      : valueFormat(value);
    output.title = output.textContent;
    line.append(label, track, output);
    target.append(line);
  });
}

function renderRecentTransactions(rows) {
  elements.recentTransactions.replaceChildren();
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "table-empty";
    cell.textContent = "Gösterilecek işlem bulunamadı.";
    row.append(cell);
    elements.recentTransactions.append(row);
    return;
  }

  rows.forEach((item) => {
    const row = document.createElement("tr");
    const fields = [
      `#${numberFormat.format(item.transaction_id)}`,
      item.transaction_date || "Tarih yok",
      item.customer_name || "Bilinmeyen müşteri",
      item.transaction_type || "Eksik / bilinmiyor",
      item.channel || "Eksik / bilinmiyor",
    ];
    fields.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });

    const amountCell = document.createElement("td");
    amountCell.className = "amount-cell";
    const amount = Number(item.amount);
    if (item.amount == null || !Number.isFinite(amount)) {
      amountCell.textContent = "Bozuk tutar";
    } else {
      amountCell.textContent = currencyFormat.format(amount);
      if (amount < 0) amountCell.classList.add("is-negative");
    }
    row.append(amountCell);
    elements.recentTransactions.append(row);
  });
}

function renderAnomalyResults(result) {
  if (!elements.anomalyResults) return;
  elements.anomalyResults.replaceChildren();
  const highRiskResults = (result?.results || []).filter((item) => item.risk_level === "high");
  if (!highRiskResults.length) {
    const empty = document.createElement("div");
    empty.className = "anomaly-empty";
    empty.textContent = "Yüksek riskli işlem bulunamadı.";
    elements.anomalyResults.append(empty);
    return;
  }

  const highRisk = result.risk_level_counts?.high || 0;
  const mediumRisk = result.risk_level_counts?.medium || 0;
  const lowRisk = result.risk_level_counts?.low || 0;
  if (elements.anomalySummary) {
    elements.anomalySummary.textContent = `${numberFormat.format(result.sample_size)} işlem tarandı · ${numberFormat.format(result.anomaly_count)} şüpheli işlem · ${highRisk} yüksek risk / ${mediumRisk} inceleme / ${lowRisk} takip`;
  }

  highRiskResults.forEach((item) => {
    const row = document.createElement("div");
    row.className = "anomaly-row";
    const identity = document.createElement("div");
    identity.className = "anomaly-identity";
    const type = document.createElement("strong");
    const customerLabel = item.customer_name || `Müşteri #${item.customer_id ?? "-"}`;
    type.textContent = `${item.transaction_type || "İşlem"} · ${customerLabel}`;
    const details = document.createElement("small");
    const segment = item.customer_segment ? ` · ${item.customer_segment}` : "";
    details.textContent = `${item.date || "Tarih yok"} · ${item.channel || "Kanal belirtilmemiş"} · Hesap ${item.account_id}${segment} · ${item.account_type || "Hesap türü yok"}`;
    identity.append(type, details);

    const amount = document.createElement("span");
    amount.className = "anomaly-amount";
    amount.textContent = currencyFormat.format(item.amount);

    const score = document.createElement("span");
    score.className = "anomaly-score";
    const riskLabels = { high: "Yüksek", medium: "Orta", low: "Düşük" };
    score.textContent = `${riskLabels[item.risk_level] || "İnceleme"} · ${Math.round(Number(item.risk_score) * 100)}% risk`;

    const reasons = document.createElement("span");
    reasons.className = "anomaly-reasons";
    const actor = item.customer_name ? `Müşteri: ${item.customer_name}` : `Müşteri: #${item.customer_id ?? "-"}`;
    const accountInfo = item.account_type ? ` · Hesap: ${item.account_type}` : "";
    const segmentInfo = item.customer_segment ? ` · Segment: ${item.customer_segment}` : "";
    reasons.textContent = `${actor}${segmentInfo}${accountInfo} · ${(item.anomaly_reasons || []).join(" · ") || "İstatistiksel sapma"}`;
    row.append(identity, amount, score, reasons);
    elements.anomalyResults.append(row);
  });
}

function renderPortfolioPage(data) {
  renderDonutChart(elements.segmentDonut, elements.segmentChart, data.segments, {
    centerLabel: "müşteri",
    colors: ["#23815f", "#427bb4", "#d77b4a", "#61a7a1", "#a1b966", "#8391bf", "#d1a64f", "#9b718e"],
  });
  setText(elements.segmentTotal, numberFormat.format(data.segments.reduce((sum, row) => sum + (Number(row.item_count) || 0), 0)));
  renderBreakdownChart(elements.cityChart, data.cities, elements.cityTotal);
  renderBreakdownChart(elements.accountTypeChart, data.accountTypes, elements.accountTypeTotal, {
    detailKey: "balance_total",
    detailFormat: (value) => compactCurrencyFormat.format(value),
    detailSuffix: "bakiye",
  });
  renderDonutChart(elements.accountStatusDonut, elements.accountStatusChart, data.accountStatuses, {
    centerLabel: "hesap",
    colors: ["#23815f", "#d77b4a", "#427bb4", "#a1b966"],
  });
  setText(elements.accountStatusTotal, numberFormat.format(data.accountStatuses.reduce((sum, row) => sum + (Number(row.item_count) || 0), 0)));
  renderCustomerGrowth(data.growth);
  renderCustomerCohorts(data.cohorts);
  renderCustomerActivity(data.customerActivity);
  renderCustomerClv(data.clv);
}

function renderPageData(data) {
  const renderers = {
    overview: () => {
      renderKpis(data.kpis);
      monthlyRows = data.monthly;
      renderMonthlyChart();
      renderChannels(data.channels);
      renderTransactionTypes(data.types);
      renderHorizontalChart(elements.expenseChart, data.departments, "department", elements.expenseTotal);
      renderExpenseCategories(data.categories);
      renderRevenue(data.revenue);
      renderPortfolioPage(data);
    },
    transactions: () => {
      monthlyRows = data.monthly;
      renderMonthlyChart();
      renderChannels(data.channels);
      renderTransactionTypes(data.types);
    },
    activity: () => {
      renderChannels(data.channels);
      renderTransactionTypeColumns(data.types);
      renderExpenseCategories(data.categories);
    },
    expenses: () => {
      renderHorizontalChart(elements.expenseChart, data.departments, "department", elements.expenseTotal);
      renderExpenseCategories(data.categories);
    },
    portfolio: () => renderPortfolioPage(data),
    records: () => renderRecentTransactions(data.recentTransactions),
    quality: () => renderDataQuality(data.quality),
    etl: () => renderEtlRuns(data.etlRuns.runs),
    lineage: () => renderLineage(data.lineage),
    catalog: () => renderCatalog(data.catalog),
    customers: () => renderCustomerList(data.customers),
    accounts: () => renderAccountList(data.accounts),
    data_sources: () => renderDataSources(data.sources),
    warehouse: () => renderWarehouse(data.warehouse),
    revenue: () => renderRevenue(data.revenue),
    system: () => renderSystemHealth(data.system),
    logs: () => renderLogs(data.logs),
    segments: () => renderSegments(data.segments),
    churn: () => renderChurn(data.churn),
    forecast: () => renderForecasts([data.transactionForecast, data.revenueForecast, data.expenseForecast]),
  };
  renderers[pageName]?.();
}

function renderLogs(report) {
  if (!elements.logsRows) return;
  elements.logsRows.replaceChildren();
  setText(elements.logsCount, `${numberFormat.format(report.total)} kayıt`);
  if (!report.items.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "table-empty";
    cell.textContent = "Bu filtre için request kaydı bulunamadı.";
    row.append(cell);
    elements.logsRows.append(row);
    return;
  }
  report.items.forEach((item) => {
    const row = document.createElement("tr");
    const values = [
      new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "medium" }).format(new Date(item.occurred_at)),
      item.request_id,
      item.method,
      item.path,
      String(item.status_code),
      `${Number(item.duration_ms).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} ms`,
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      if (index === 4) {
        const badge = document.createElement("span");
        let statusClass = "is-success";
        if (item.status_code >= 500) statusClass = "is-error";
        else if (item.status_code >= 400) statusClass = "is-warning";
        badge.className = `log-status ${statusClass}`;
        badge.textContent = value;
        cell.append(badge);
      } else {
        cell.textContent = value;
        if (index === 1 || index === 3) cell.className = "log-mono-cell";
      }
      row.append(cell);
    });
    elements.logsRows.append(row);
  });
}

function showPageLoadError() {
  setWarehouseStatus("error", "Bağlantı kurulamadı");
  if (elements.monthlyChart) {
    elements.monthlyChart.replaceChildren();
    elements.monthlyChart.textContent = "Veriler yüklenemedi. API ve veri ambarı bağlantısını kontrol edin.";
    elements.monthlyChart.classList.add("chart-empty");
  }
  console.error("Dashboard verileri alınamadı.");
}

async function loadDashboard() {
  elements.refreshButton?.classList.add("is-loading");
  if (elements.refreshButton) elements.refreshButton.disabled = true;
  setWarehouseStatus("loading", "Veriler alınıyor");
  try {
    const requests = getPageRequests();
    const [health, ...values] = await Promise.all([getJson("/health"), ...Object.values(requests).map(getJson)]);
    const data = Object.fromEntries(Object.keys(requests).map((key, index) => [key, values[index]]));
    renderPageData(data);
    const recordCount = Object.values(health.tables || {}).reduce((sum, count) => sum + count, 0);
    setWarehouseStatus(health.status === "ok" ? "ready" : "error", `${numberFormat.format(recordCount)} satır hazır`);
    if (elements.lastUpdated) {
      const updated = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit" }).format(new Date());
      setText(elements.lastUpdated, `Güncellendi · ${updated}`);
    }
  } catch (error) {
    showPageLoadError();
  } finally {
    elements.refreshButton?.classList.remove("is-loading");
    if (elements.refreshButton) elements.refreshButton.disabled = false;
  }
}

function renderChannels(rows) {
  if (elements.channelTotal) {
    setText(elements.channelTotal, compactCurrencyFormat.format(
      rows.reduce((sum, row) => sum + (Number(row.total_amount) || 0), 0),
    ));
  }
  renderDonutChart(elements.channelDonut, elements.channelChart, rows, {
    labelKey: "channel",
    valueKey: "transaction_count",
    centerLabel: "işlem",
    colors: ["#23815f", "#427bb4", "#d77b4a", "#61a7a1", "#a1b966", "#8391bf"],
  });
}

function renderTransactionTypes(rows) {
  renderBreakdownChart(elements.transactionTypeChart, rows, elements.transactionTypeTotal, {
    valueKey: "amount_total",
    detailKey: "item_count",
    valueFormat: (value) => compactCurrencyFormat.format(value),
    totalFormat: (value) => compactCurrencyFormat.format(value),
    color: "#427bb4",
  });
}

function renderTransactionTypeColumns(rows) {
  const target = elements.transactionTypeChart;
  target.replaceChildren();
  const orderedRows = [...rows].sort((left, right) => Number(right.item_count) - Number(left.item_count));
  const totalCount = orderedRows.reduce((sum, row) => sum + (Number(row.item_count) || 0), 0);
  const maximum = Math.max(...orderedRows.map((row) => Number(row.item_count) || 0), 1);
  const colors = ["#25815f", "#427bb4", "#d77b4a", "#5a9f9a", "#a1a950", "#827db0", "#c59142", "#54728b"];
  setText(elements.transactionTypeTotal, `${numberFormat.format(totalCount)} kayıt`);

  orderedRows.forEach((row, index) => {
    const itemCount = Number(row.item_count) || 0;
    const amount = Number(row.amount_total) || 0;
    const column = document.createElement("div");
    column.className = "type-column";
    column.title = `${row.category}: ${numberFormat.format(itemCount)} kayıt · ${currencyFormat.format(amount)} brüt hacim`;

    const count = document.createElement("span");
    count.className = "type-column-value";
    count.textContent = numberFormat.format(itemCount);

    const track = document.createElement("div");
    track.className = "type-column-track";
    const bar = document.createElement("div");
    bar.className = "type-column-bar";
    bar.style.setProperty("--bar-height", `${Math.max((itemCount / maximum) * 100, 2)}%`);
    bar.style.setProperty("--column-color", colors[index % colors.length]);
    bar.setAttribute("aria-label", column.title);
    track.append(bar);

    const label = document.createElement("span");
    label.className = "type-column-label";
    label.textContent = row.category || "Eksik / bilinmiyor";
    column.append(count, track, label);
    target.append(column);
  });
}

function renderExpenseCategories(rows) {
  renderBreakdownChart(elements.expenseCategoryChart, rows, elements.expenseCategoryTotal, {
    valueKey: "amount_total",
    detailKey: "item_count",
    valueFormat: (value) => compactCurrencyFormat.format(value),
    totalFormat: (value) => compactCurrencyFormat.format(value),
    color: "#da7446",
  });
}

const qualityIssueLabels = {
  missing_value: "Eksik değer",
  duplicate_record: "Mükerrer anahtar",
  invalid_email: "Geçersiz e-posta biçimi",
  invalid_phone: "Geçersiz telefon biçimi",
  invalid_date: "Geçersiz tarih",
  future_date: "Gelecek tarih",
  invalid_amount: "Sayısal olmayan tutar",
  negative_balance: "Negatif bakiye",
  unknown_domain_value: "Tanımsız kategori değeri",
  orphan_customer: "Müşteri ilişkisi bulunamadı",
  orphan_account: "Hesap ilişkisi bulunamadı",
  orphan_department: "Departman ilişkisi bulunamadı",
  source_validation_failed: "Kaynak doğrulamasından geçmedi",
  statistical_outlier: "IQR istatistiksel uç değer",
  invalid_format: "Geçersiz biçim",
};

function renderDataQuality(report) {
  setText(elements.qualityScore, `${Number(report.quality_score).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}%`);
  setText(elements.qualityInvalid, numberFormat.format(report.invalid_records));
  setText(elements.qualityRecords, numberFormat.format(report.total_records));
  const checkedAt = new Date(report.checked_at);
  setText(elements.qualityCheckedAt, `Kontrol · ${new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" }).format(checkedAt)}`);

  elements.qualityTableBody.replaceChildren();
  report.tables.forEach((table) => {
    const row = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = table.table;
    row.append(name);
    const values = [table.total_records, table.quality_score, table.invalid_records, table.missing_values, table.duplicates, table.validation_errors, table.outliers];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.className = index === 1 ? "quality-score-cell" : "numeric-cell";
      if (index === 1) {
        cell.textContent = `${Number(value).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}%`;
        let scoreClass = "is-poor";
        if (value >= 95) scoreClass = "is-good";
        else if (value >= 80) scoreClass = "is-warning";
        cell.classList.add(scoreClass);
      } else {
        cell.textContent = numberFormat.format(value);
      }
      row.append(cell);
    });
    elements.qualityTableBody.append(row);
  });

  elements.qualityIssues.replaceChildren();
  report.tables.forEach((table) => {
    const card = document.createElement("article");
    card.className = "panel quality-issue-card";
    const heading = document.createElement("div");
    heading.className = "quality-issue-heading";
    const title = document.createElement("h3");
    title.textContent = table.table;
    const invalid = document.createElement("span");
    invalid.className = "quality-issue-total";
    invalid.textContent = `${numberFormat.format(table.invalid_records)} hatalı kayıt`;
    heading.append(title, invalid);
    card.append(heading);

    const issues = Object.entries(table.issue_breakdown || {}).sort((left, right) => right[1] - left[1]);
    if (!issues.length) {
      const empty = document.createElement("p");
      empty.className = "data-note";
      empty.textContent = "Kontrollerde sorun bulunmadı.";
      card.append(empty);
    } else {
      const list = document.createElement("ul");
      list.className = "quality-issue-list";
      issues.forEach(([code, count]) => {
        const item = document.createElement("li");
        item.className = "quality-issue-item";
        const label = document.createElement("span");
        label.textContent = qualityIssueLabels[code] || code;
        const total = document.createElement("strong");
        total.textContent = numberFormat.format(count);
        item.append(label, total);
        list.append(item);
      });
      card.append(list);
      const samples = table.sample_issues || [];
      if (samples.length) {
        const sampleLine = document.createElement("p");
        sampleLine.className = "quality-sample-ids";
        sampleLine.textContent = `Örnek ID: ${samples.map((item) => item.record_id ?? "—").join(", ")}`;
        card.append(sampleLine);
      }
    }
    elements.qualityIssues.append(card);
  });
}

function renderEtlRuns(runs) {
  const latest = runs[0];
  const statusLabels = { succeeded: "Başarılı", failed: "Başarısız", running: "Çalışıyor" };
  if (!latest) {
    setText(elements.etlLastStatus, "Henüz yok");
    setText(elements.etlLastRun, "İlk izlenen çalıştırma bekleniyor");
    setText(elements.etlLastProcessed, "—");
    setText(elements.etlLastDuration, "—");
  } else {
    setText(elements.etlLastStatus, statusLabels[latest.status] || latest.status);
    elements.etlLastStatus.classList.add("etl-status", `is-${latest.status}`);
    setText(elements.etlLastRun, new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" }).format(new Date(latest.started_at)));
    setText(elements.etlLastProcessed, numberFormat.format(latest.records_processed));
    setText(elements.etlLastDuration, numberFormat.format(latest.duration_ms ?? 0));
  }

  elements.etlRunsBody.replaceChildren();
  if (!runs.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 8;
    cell.className = "table-empty";
    cell.textContent = "Henüz izlenen ETL çalıştırması yok. Kaynakları yapılandırıp veri ambarı ETL komutunu çalıştırın.";
    row.append(cell);
    elements.etlRunsBody.append(row);
    return;
  }

  runs.forEach((run) => {
    const row = document.createElement("tr");
    const job = document.createElement("td");
    job.textContent = run.job_name;
    const status = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `etl-status is-${run.status}`;
    badge.textContent = statusLabels[run.status] || run.status;
    status.append(badge);
    const started = document.createElement("td");
    started.textContent = new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" }).format(new Date(run.started_at));
    row.append(job, status, started);
    [run.duration_ms, run.records_read, run.records_processed, run.records_rejected, run.error_count].forEach((value) => {
      const cell = document.createElement("td");
      cell.className = "numeric-cell";
      cell.textContent = numberFormat.format(value ?? 0);
      row.append(cell);
    });
    elements.etlRunsBody.append(row);
  });
}

function renderLineage(report) {
  const updated = report.last_updated
    ? new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" }).format(new Date(report.last_updated))
    : "Henüz güncelleme yok";
  setText(elements.lineageUpdated, `Son güncelleme · ${updated}`);
  elements.lineageList.replaceChildren();

  report.lineage.forEach((item) => {
    const row = document.createElement("article");
    row.className = "lineage-row";
    [["KAYNAK", item.source], ["DÖNÜŞÜM", item.transformation], ["HEDEF", item.destination]].forEach(([label, value], index) => {
      if (index > 0) {
        const arrow = document.createElement("span");
        arrow.className = "lineage-arrow";
        arrow.textContent = "→";
        arrow.setAttribute("aria-hidden", "true");
        row.append(arrow);
      }
      const node = document.createElement("div");
      node.className = "lineage-node";
      const caption = document.createElement("small");
      caption.textContent = label;
      const content = document.createElement("strong");
      content.textContent = value;
      node.append(caption, content);
      row.append(node);
    });
    elements.lineageList.append(row);
  });
}

function renderCatalog(report) {
  const updated = report.last_updated
    ? new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" }).format(new Date(report.last_updated))
    : "Henüz güncelleme yok";
  setText(elements.catalogUpdated, `Son güncelleme · ${updated}`);
  setText(elements.catalogTableCount, `${report.tables.length} tablo`);
  elements.catalogGrid.replaceChildren();

  report.tables.forEach((table) => {
    const card = document.createElement("article");
    card.className = "catalog-table-card";
    const heading = document.createElement("div");
    heading.className = "catalog-table-heading";
    const name = document.createElement("h3");
    name.textContent = table.table;
    const records = document.createElement("span");
    records.textContent = `${numberFormat.format(table.record_count)} kayıt · ${table.columns.length} kolon`;
    heading.append(name, records);
    const source = document.createElement("p");
    source.className = "catalog-source";
    source.textContent = table.source;
    card.append(heading, source);

    table.columns.forEach((column) => {
      const row = document.createElement("div");
      row.className = "catalog-column";
      const code = document.createElement("code");
      code.textContent = column.name;
      const description = document.createElement("span");
      description.textContent = column.description;
      row.append(code, description);
      card.append(row);
    });
    elements.catalogGrid.append(card);
  });
}

function renderCustomerList(result) {
  customerTotal = result.total;
  if (elements.customerResultCount) elements.customerResultCount.textContent = `${numberFormat.format(result.total)} müşteri`;
  const currentPage = Math.floor(customerOffset / customerPageSize) + 1;
  const pageCount = Math.max(1, Math.ceil(result.total / customerPageSize));
  if (elements.customerPageLabel) setText(elements.customerPageLabel, `${numberFormat.format(currentPage)} / ${numberFormat.format(pageCount)}`);
  if (elements.customerPrevious) elements.customerPrevious.disabled = customerOffset <= 0;
  if (elements.customerNext) elements.customerNext.disabled = customerOffset + customerPageSize >= result.total;
  if (elements.customerListBody) elements.customerListBody.replaceChildren();

  if (!result.items.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 4;
    cell.className = "table-empty";
    cell.textContent = "Eşleşen müşteri bulunamadı.";
    row.append(cell);
    if (elements.customerListBody) elements.customerListBody.append(row);
    return;
  }

  result.items.forEach((customer) => {
    const row = document.createElement("tr");
    row.className = "customer-row";
    row.dataset.customerId = customer.musteri_id;
    if (customer.musteri_id === selectedCustomerId) row.classList.add("is-selected");

    const identity = document.createElement("td");
    const identityContent = document.createElement("div");
    identityContent.className = "customer-name-cell";
    const name = document.createElement("strong");
    name.textContent = customer.ad_soyad || "İsimsiz müşteri";
    const customerNumber = document.createElement("small");
    customerNumber.textContent = `Müşteri #${numberFormat.format(customer.musteri_id)}`;
    identityContent.append(name, customerNumber);
    identity.append(identityContent);

    const profile = document.createElement("td");
    profile.textContent = [customer.sehir || "Şehir yok", customer.segment || "Segment yok"].join(" · ");
    const accountCount = document.createElement("td");
    accountCount.className = "numeric-cell";
    accountCount.textContent = numberFormat.format(customer.account_count || 0);
    const balance = document.createElement("td");
    balance.className = "amount-cell";
    balance.textContent = currencyFormat.format(customer.total_balance || 0);

    row.append(identity, profile, accountCount, balance);
    if (elements.customerListBody) elements.customerListBody.append(row);
  });
}

function renderCustomer360(detail) {
  elements.customer360.replaceChildren();
  const heading = document.createElement("div");
  heading.className = "customer-profile-heading";
  const profile = document.createElement("div");
  const name = document.createElement("h2");
  name.textContent = detail.customer.ad_soyad || "İsimsiz müşteri";
  const contact = document.createElement("p");
  contact.textContent = `#${numberFormat.format(detail.customer.musteri_id)} · ${detail.customer.eposta || "E-posta yok"}`;
  profile.append(name, contact);
  heading.append(profile);
  elements.customer360.append(heading);

  const kpis = document.createElement("div");
  kpis.className = "customer-360-kpis";
  const summaryItems = [
    ["Hesap", numberFormat.format(detail.summary.account_count)],
    ["Toplam bakiye", currencyFormat.format(detail.summary.total_balance)],
    ["İşlem sayısı", numberFormat.format(detail.summary.transaction_count)],
    ["Brüt işlem hacmi", compactCurrencyFormat.format(detail.summary.gross_transaction_volume)],
  ];
  summaryItems.forEach(([label, value]) => {
    const item = document.createElement("div");
    item.className = "customer-360-kpi";
    const caption = document.createElement("small");
    caption.textContent = label;
    const metric = document.createElement("strong");
    metric.textContent = value;
    item.append(caption, metric);
    kpis.append(item);
  });
  elements.customer360.append(kpis);

  const accountsSection = document.createElement("section");
  accountsSection.className = "customer-360-section";
  const accountsHeading = document.createElement("h3");
  accountsHeading.textContent = "HESAPLAR";
  accountsSection.append(accountsHeading);
  detail.accounts.forEach((account) => {
    const row = document.createElement("div");
    row.className = "customer-account-row";
    const label = document.createElement("span");
    label.textContent = `${account.hesap_turu || "Tür yok"} · ${account.durum || "Durum yok"}`;
    const balance = document.createElement("strong");
    balance.textContent = currencyFormat.format(Number(account.bakiye) || 0);
    row.append(label, balance);
    accountsSection.append(row);
  });
  if (!detail.accounts.length) {
    const empty = document.createElement("p");
    empty.className = "data-note";
    empty.textContent = "Bu müşteriyle ilişkili hesap yok.";
    accountsSection.append(empty);
  }
  elements.customer360.append(accountsSection);

  const transactionsSection = document.createElement("section");
  transactionsSection.className = "customer-360-section";
  const transactionsHeading = document.createElement("h3");
  transactionsHeading.textContent = "SON İŞLEMLER";
  const transactionList = document.createElement("div");
  transactionList.className = "customer-recent-list";
  detail.recent_transactions.forEach((transaction) => {
    const row = document.createElement("div");
    row.className = "customer-recent-row";
    const label = document.createElement("span");
    label.textContent = `${transaction.islem_tarihi || "Tarih yok"} · ${transaction.islem_turu || "Tür yok"}`;
    const amount = document.createElement("span");
    amount.textContent = transaction.tutar == null || !Number.isFinite(Number(transaction.tutar))
      ? "Geçersiz tutar"
      : currencyFormat.format(Number(transaction.tutar));
    row.append(label, amount);
    transactionList.append(row);
  });
  transactionsSection.append(transactionsHeading, transactionList);
  elements.customer360.append(transactionsSection);
}

function renderDataSources(report) {
  elements.sourceGrid.replaceChildren();
  report.sources.forEach((source) => {
    const card = document.createElement("article");
    card.className = "panel source-status-card";
    const header = document.createElement("header");
    const title = document.createElement("h3");
    title.textContent = source.name;
    const status = document.createElement("span");
    status.className = source.configured ? "source-configured" : "source-unconfigured";
    status.textContent = source.configured ? "YAPILANDIRILDI" : "YAPILANDIRILMADI";
    header.append(title, status);
    const detail = document.createElement("p");
    detail.textContent = source.detail;
    card.append(header, detail);
    elements.sourceGrid.append(card);
  });
}

function renderWarehouse(report) {
  setText(elements.warehouseTableCount, numberFormat.format(report.table_count));
  setText(elements.warehouseRecordCount, numberFormat.format(report.record_count));
  setText(elements.warehouseSize, `${(report.size_bytes / (1024 * 1024)).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} MB`);
  elements.warehouseTables.replaceChildren();
  report.tables.forEach((table) => {
    const card = document.createElement("article");
    card.className = "catalog-table-card";
    const heading = document.createElement("div");
    heading.className = "catalog-table-heading";
    const name = document.createElement("h3");
    name.textContent = table.table;
    const records = document.createElement("span");
    records.textContent = `${numberFormat.format(table.record_count)} kayıt`;
    heading.append(name, records);
    const source = document.createElement("p");
    source.className = "catalog-source";
    source.textContent = `${table.grain} · Kaynak: ${table.source}`;
    card.append(heading, source);
    table.columns.forEach((column) => {
      const row = document.createElement("div");
      row.className = "catalog-column";
      const key = document.createElement("code");
      key.textContent = column.name;
      const description = document.createElement("span");
      description.textContent = column.description;
      row.append(key, description);
      card.append(row);
    });
    elements.warehouseTables.append(card);
  });
}

function renderAccountList(result) {
  accountTotal = result.total;
  if (elements.accountResultCount) setText(elements.accountResultCount, `${numberFormat.format(result.total)} hesap`);
  const currentPage = Math.floor(accountOffset / accountPageSize) + 1;
  const pageCount = Math.max(1, Math.ceil(result.total / accountPageSize));
  if (elements.accountPageLabel) setText(elements.accountPageLabel, `${numberFormat.format(currentPage)} / ${numberFormat.format(pageCount)}`);
  if (elements.accountPrevious) elements.accountPrevious.disabled = accountOffset <= 0;
  if (elements.accountNext) elements.accountNext.disabled = accountOffset + accountPageSize >= result.total;
  if (elements.accountListBody) elements.accountListBody.replaceChildren();

  if (!result.items.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "table-empty";
    cell.textContent = "Eşleşen hesap bulunamadı.";
    row.append(cell);
    if (elements.accountListBody) elements.accountListBody.append(row);
    return;
  }

  result.items.forEach((account) => {
    const row = document.createElement("tr");
    const values = [
      `#${numberFormat.format(account.hesap_id)}`,
      account.customer_name || `Müşteri #${numberFormat.format(account.musteri_id || 0)}`,
      account.hesap_turu || "Tür yok",
      account.durum || "Durum yok",
    ];
    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    const balance = document.createElement("td");
    balance.className = "amount-cell";
    balance.textContent = account.bakiye == null || !Number.isFinite(Number(account.bakiye)) ? "Geçersiz" : currencyFormat.format(Number(account.bakiye));

    const opened = document.createElement("td");
    opened.textContent = account.acilis_tarihi || "Tarih yok";
    row.append(balance, opened);
    if (elements.accountListBody) elements.accountListBody.append(row);
  });
}

function renderRevenue(report) {
  const actuals = report.monthly.map((row) => ({ month: row.month, value: Number(row.revenue_proxy) || 0, future: false }));
  renderCompactTimeSeries(elements.revenueChart, actuals, "Aylık gelir proxy’si");
}

function renderCompactTimeSeries(target, points, label) {
  target.replaceChildren();
  target.classList.remove("chart-empty");
  if (!points.length) {
    target.classList.add("chart-empty");
    target.textContent = "Gösterilecek dönem bulunamadı.";
    return;
  }
  const max = Math.max(...points.map((point) => point.value), 1);
  points.forEach((point) => {
    const column = document.createElement("div");
    column.className = "chart-column";
    const track = document.createElement("div");
    track.className = "chart-bar-wrap";
    const bar = document.createElement("div");
    bar.className = "chart-bar";
    bar.style.setProperty("--bar-height", `${Math.max(point.value / max * 100, 1)}%`);
    bar.title = `${point.month}: ${currencyFormat.format(point.value)}`;
    track.append(bar);
    const month = document.createElement("span");
    month.className = "chart-label";
    month.textContent = point.month;
    column.append(track, month);
    target.append(column);
  });
  target.setAttribute("aria-label", label);
}

function renderSystemHealth(report) {
  setText(elements.systemTitle, report.status === "ok" ? "Servisler çalışıyor" : "Servis durumu sınırlı");
  elements.systemBadge.className = `etl-status ${report.status === "ok" ? "is-success" : "is-failed"}`;
  setText(elements.systemBadge, report.status === "ok" ? "Hazır" : "Kontrol gerekli");
  elements.systemGrid.replaceChildren();
  const checks = [
    ["SQLite veri ambarı", report.warehouse.available],
    ["Gemini API yapılandırması", report.integrations.gemini_configured],
    ["MySQL kaynağı", report.integrations.mysql_configured],
    ["JWT / RBAC", report.integrations.jwt_auth_enabled],
  ];
  checks.forEach(([label, ready]) => {
    const item = document.createElement("div");
    item.className = "health-integration";
    const name = document.createElement("span");
    name.textContent = label;
    const status = document.createElement("strong");
    status.className = `health-flag ${ready ? "is-ready" : "is-missing"}`;
    status.textContent = ready ? "HAZIR" : "YAPILANDIRILMADI";
    item.append(name, status);
    elements.systemGrid.append(item);
  });
}

function renderCustomerGrowth(rows) {
  elements.customerGrowthChart.replaceChildren();
  rows = rows.slice(-24);
  const maximum = Math.max(...rows.map((row) => Number(row.cumulative_customers) || 0), 1);
  rows.forEach((item) => {
    const column = document.createElement("div");
    column.className = "growth-column";
    const pair = document.createElement("div");
    pair.className = "growth-bar-pair";
    [[item.new_customers, false], [item.cumulative_customers, true]].forEach(([value, cumulative]) => {
      const bar = document.createElement("div");
      bar.className = cumulative ? "growth-bar is-cumulative" : "growth-bar";
      bar.style.setProperty("--bar-height", `${Math.max(Number(value) / maximum * 100, 1)}%`);
      bar.title = `${item.month}: ${numberFormat.format(value)} ${cumulative ? "kümülatif müşteri" : "yeni müşteri"}`;
      pair.append(bar);
    });
    const label = document.createElement("span");
    label.className = "growth-label";
    label.textContent = item.month;
    column.append(pair, label);
    elements.customerGrowthChart.append(column);
  });
}

function renderCustomerCohorts(rows) {
  elements.customerCohortRows.replaceChildren();
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "table-empty";
    cell.textContent = "Cohort analizi için eşleşen işlem geçmişi bulunamadı.";
    row.append(cell);
    elements.customerCohortRows.append(row);
    return;
  }
  rows.forEach((cohort) => {
    const row = document.createElement("tr");
    [cohort.cohort_month, numberFormat.format(cohort.cohort_size), `Ay ${cohort.month_age}`, numberFormat.format(cohort.active_customers)].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    const retention = document.createElement("td");
    retention.className = "cohort-cell";
    const heat = document.createElement("span");
    heat.className = "cohort-heat";
    heat.textContent = `${Number(cohort.retention_pct).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}%`;
    const intensity = Math.max(0.08, Math.min(Number(cohort.retention_pct) / 100, 1));
    heat.style.backgroundColor = `rgba(77, 150, 112, ${0.08 + intensity * 0.35})`;
    retention.append(heat);
    row.append(retention);
    elements.customerCohortRows.append(row);
  });
}

function renderCustomerActivity(rows) {
  elements.customerActivityRows.replaceChildren();
  rows.forEach((item) => {
    const row = document.createElement("tr");
    [item.segment, item.customer_count, item.active_30_days, item.active_90_days, item.inactive_90_days].forEach((value, index) => {
      const cell = document.createElement("td");
      if (index > 0) cell.className = "numeric-cell";
      cell.textContent = index > 0 ? numberFormat.format(value || 0) : value;
      row.append(cell);
    });
    elements.customerActivityRows.append(row);
  });
}

function renderCustomerClv(report) {
  elements.clvCaveat.textContent = report.caveat;
  renderBreakdownChart(
    elements.clvChart,
    report.segments.map((item) => ({ ...item, category: item.segment, amount_total: item.historical_value_average })),
    { textContent: "" },
    {
      valueKey: "amount_total",
      detailKey: "customer_count",
      valueFormat: (value) => compactCurrencyFormat.format(value),
      totalFormat: (value) => compactCurrencyFormat.format(value),
      detailSuffix: "müşteri",
      color: "#547eaa",
    },
  );
}

function renderSegments(report) {
  const colors = {
    "High Value": "#d77b4a",
    Active: "#23815f",
    "At Risk": "#8391bf",
    "Low Activity": "#a1a950",
  };
  setText(elements.segmentCustomerTotal, numberFormat.format(report.customer_count));
  setText(elements.segmentClusterTotal, numberFormat.format(report.cluster_count));
  setText(elements.segmentModelFeatures, `Kullanılan özellik: ${report.feature_names.join(", ")}`);
  elements.segmentSummaryGrid.replaceChildren();
  const segmentEntries = Object.entries(report.segments).sort((left, right) => right[1].customer_count - left[1].customer_count);
  segmentEntries.forEach(([name, summary]) => {
    const card = document.createElement("article");
    card.className = "panel segment-result-card";
    const color = colors[name] || "#4b9871";
    card.style.setProperty("--segment-color", color);
    const title = document.createElement("h3");
    title.textContent = name;
    const count = document.createElement("strong");
    count.className = "segment-result-count";
    count.textContent = numberFormat.format(summary.customer_count);
    const share = document.createElement("div");
    share.className = "segment-result-share";
    share.textContent = `${(summary.customer_count / report.customer_count * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}% müşteri · ${compactCurrencyFormat.format(summary.gross_volume)} brüt hacim`;
    const track = document.createElement("div");
    track.className = "segment-result-track";
    const fill = document.createElement("div");
    fill.className = "segment-result-fill";
    fill.style.setProperty("--bar-width", `${summary.customer_count / report.customer_count * 100}%`);
    track.append(fill);
    card.append(title, count, share, track);
    elements.segmentSummaryGrid.append(card);
  });

  elements.segmentCustomerRows.replaceChildren();
  report.customers.slice(0, 100).forEach((customer) => {
    const row = document.createElement("tr");
    const id = document.createElement("td");
    id.textContent = `#${numberFormat.format(customer.customer_id)}`;
    const segment = document.createElement("td");
    segment.textContent = customer.segment;
    const values = [customer.transaction_count, customer.gross_volume, customer.total_balance, customer.active_accounts];
    row.append(id, segment);
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.className = "numeric-cell";
      cell.textContent = index === 1 || index === 2 ? compactCurrencyFormat.format(value) : numberFormat.format(value);
      row.append(cell);
    });
    elements.segmentCustomerRows.append(row);
  });
}

function renderChurn(report) {
  setText(elements.churnModelName, report.model);
  setText(elements.churnCutoff, `Kesim tarihi ${report.observation_cutoff} · ${numberFormat.format(report.training_customers)} müşteri`);
  setText(elements.churnHighCount, numberFormat.format(report.risk_level_counts.High || 0));
  setText(elements.churnAuc, report.evaluation ? Number(report.evaluation.roc_auc).toLocaleString("tr-TR", { maximumFractionDigits: 3 }) : "—");
  setText(elements.churnEvaluationNote, report.evaluation
    ? `Holdout ${numberFormat.format(report.evaluation.test_size)} · F1 ${Number(report.evaluation.f1).toLocaleString("tr-TR", { maximumFractionDigits: 3 })}`
    : "Yeterli sınıf dağılımı yok; kural tabanlı ön tarama");
  setText(elements.churnCaveat, `${report.caveat} Etiket tanımı: ${report.label_definition}`);
  elements.churnFeatureImpact.replaceChildren();
  const impacts = report.feature_impact || [];
  const maxImpact = Math.max(...impacts.map((item) => Number(item.weight) || 0), 1);
  impacts.forEach((impact) => {
    const row = document.createElement("div");
    row.className = "feature-impact-row";
    const label = document.createElement("span");
    label.className = "feature-impact-label";
    label.textContent = impact.feature.replaceAll("_", " ");
    const track = document.createElement("div");
    track.className = "feature-impact-track";
    const bar = document.createElement("div");
    bar.className = "feature-impact-fill";
    bar.style.setProperty("--bar-width", `${Math.max(Number(impact.weight) / maxImpact * 100, 1)}%`);
    bar.style.setProperty("--impact-color", impact.direction === "risk_increases" ? "#d77b4a" : "#4b9871");
    track.append(bar);
    const direction = document.createElement("span");
    direction.className = "feature-impact-direction";
    direction.textContent = `${impact.direction === "risk_increases" ? "Riski artırır" : "Riski azaltır"} · ${impact.weight}`;
    row.append(label, track, direction);
    elements.churnFeatureImpact.append(row);
  });
  if (!impacts.length) {
    const note = document.createElement("p");
    note.className = "data-note";
    note.textContent = "Sınıf dağılımı model eğitimi için uygun değil; katsayı etkisi hesaplanmadı.";
    elements.churnFeatureImpact.append(note);
  }
  elements.churnCustomerRows.replaceChildren();

  report.customers
    .filter((customer) => customer.risk_score > 0.7)
    .forEach((customer) => {
    const row = document.createElement("tr");
    const id = document.createElement("td");
    id.textContent = `#${numberFormat.format(customer.customer_id)}`;
    const risk = document.createElement("td");
    const riskLabel = document.createElement("span");
    riskLabel.className = `risk-level is-${customer.risk_level.toLowerCase()}`;
    const riskLabels = { High: "Yüksek", Medium: "Orta", Low: "Düşük" };
    riskLabel.textContent = riskLabels[customer.risk_level] || customer.risk_level;
    if (customer.inactivity_proxy_label) {
      const proxy = document.createElement("small");
      proxy.className = "risk-proxy-label";
      proxy.textContent = "proxy";
      riskLabel.append(proxy);
    }
    const action = document.createElement("small");
    action.className = "risk-proxy-label";
    action.textContent = customer.recommended_action || "Takip Et";
    risk.append(riskLabel, action);
    const score = document.createElement("td");
    score.className = "numeric-cell";
    score.textContent = `${(customer.risk_score * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}%`;
    const recentCount = document.createElement("td");
    recentCount.className = "numeric-cell";
    recentCount.textContent = numberFormat.format(customer.transactions_recent_history);
    const lastTransaction = document.createElement("td");
    lastTransaction.textContent = customer.last_transaction || "İşlem yok";
    const factors = document.createElement("td");
    factors.className = "risk-factor-list";
    factors.textContent = customer.risk_factors.join(" · ");
    row.append(id, risk, score, recentCount, lastTransaction, factors);
    elements.churnCustomerRows.append(row);
    });
  if (!report.customers.some((customer) => customer.risk_score > 0.7)) {
    const row = document.createElement("tr");
    const empty = document.createElement("td");
    empty.colSpan = 6;
    empty.className = "table-empty";
    empty.textContent = "%70 üzerinde churn risk puanına sahip müşteri bulunamadı.";
    row.append(empty);
    elements.churnCustomerRows.append(row);
  }
}

function renderForecasts(reports) {
  elements.forecastGrid.replaceChildren();
  reports.forEach((report) => {
    const card = document.createElement("article");
    card.className = "panel forecast-card";
    const heading = document.createElement("div");
    heading.className = "forecast-card-heading";
    const title = document.createElement("h2");
    title.textContent = report.metric_label;
    const model = document.createElement("span");
    model.className = "forecast-model-label";
    model.textContent = report.model;
    heading.append(title, model);
    const caveat = document.createElement("p");
    caveat.className = "forecast-caveat";
    caveat.textContent = report.caveat;

    const series = [...report.actuals.map((point) => ({ ...point, future: false })), ...report.forecast.map((point) => ({ ...point, future: true }))];
    const chart = document.createElement("div");
    chart.className = "forecast-chart";
    chart.setAttribute("role", "img");
    chart.setAttribute("aria-label", `${report.metric_label}: geçmiş ve tahmin değerleri`);
    const maxValue = Math.max(...series.map((point) => Number(point.value) || 0), 1);
    series.forEach((point) => {
      const month = document.createElement("div");
      month.className = "forecast-month";
      const value = document.createElement("span");
      value.className = "forecast-value";
      value.textContent = compactCurrencyFormat.format(point.value);
      const track = document.createElement("div");
      track.className = "forecast-bar-track";
      const bar = document.createElement("div");
      bar.className = `forecast-bar${point.future ? " is-future" : ""}`;
      bar.style.setProperty("--bar-height", `${Math.max(Number(point.value) / maxValue * 100, 1)}%`);
      bar.title = `${point.month} · ${currencyFormat.format(point.value)}${point.future ? " · Tahmin" : " · Gerçekleşen"}`;
      track.append(bar);
      const label = document.createElement("span");
      label.className = "forecast-month-label";
      label.textContent = point.month.slice(2);
      month.append(value, track, label);
      chart.append(month);
    });

    const metrics = document.createElement("div");
    metrics.className = "forecast-metrics";
    const evaluation = report.evaluation.find((item) => item.model === report.model) || report.evaluation[0];
    [["MAE", evaluation?.mae], ["RMSE", evaluation?.rmse], ["MAPE", evaluation?.mape == null ? null : `${evaluation.mape}%`]].forEach(([label, value]) => {
      const metric = document.createElement("span");
      metric.textContent = `${label} `;
      const output = document.createElement("strong");
      if (value == null) output.textContent = "—";
      else if (typeof value === "number") output.textContent = compactCurrencyFormat.format(value);
      else output.textContent = value;
      metric.append(output);
      metrics.append(metric);
    });
    card.append(heading, caveat, chart, metrics);
    elements.forecastGrid.append(card);
  });
}

function appendMessage(text, role, extra = {}) {
  const message = document.createElement("div");
  message.className = role === "user" ? "user-message" : "assistant-message";
  const label = document.createElement("span");
  label.className = "message-label";
  label.textContent = role === "user" ? "SİZ · ŞİMDİ" : "AI ASİSTANI · ŞİMDİ";
  const paragraph = document.createElement("p");
  paragraph.textContent = text;
  message.append(label, paragraph);

  if (extra.sql) {
    const details = document.createElement("details");
    details.className = "sql-details";
    const summary = document.createElement("summary");
    summary.textContent = `SQL sorgusu · ${extra.rows ?? 0} satır`;
    const code = document.createElement("pre");
    code.textContent = extra.sql;
    details.append(summary, code);
    message.append(details);
  }

  if (extra.sources?.length) {
    const list = document.createElement("ul");
    list.className = "source-list";
    extra.sources.forEach((source) => {
      const item = document.createElement("li");
      item.textContent = source;
      list.append(item);
    });
    message.append(list);
  }

  if (extra.metadata) {
    const metadata = document.createElement("p");
    metadata.className = "assistant-metadata";
    metadata.textContent = [extra.tool, extra.method, extra.dataSource].filter(Boolean).join(" · ");
    message.append(metadata);
  }

  elements.messages.append(message);
  elements.messages.scrollTop = elements.messages.scrollHeight;
}

function setLoading(loading) {
  isLoading = loading;
  elements.sendButton.disabled = loading;
  elements.questionInput.disabled = loading;
  elements.questionForm.setAttribute("aria-busy", String(loading));
  document.querySelector("#typing-indicator")?.remove();
  if (loading) {
    const indicator = document.createElement("div");
    indicator.className = "typing-indicator";
    indicator.id = "typing-indicator";
    indicator.setAttribute("aria-label", "Yanıt hazırlanıyor");
    indicator.innerHTML = "<span></span><span></span><span></span>";
    elements.messages.append(indicator);
    elements.messages.scrollTop = elements.messages.scrollHeight;
  }
}

async function askAnalyst(question) {
  const endpoint = currentMode === "documents" ? "/api/ai/documents" : "/api/ai/chat";
  elements.chatContext.textContent = currentMode === "sql"
    ? "Finansal veriler hakkında sorun"
    : "Kurum dokümanları hakkında sorun";
  appendMessage(question, "user");
  setLoading(true);

  try {
    const response = await apiFetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ question }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || `Sunucu ${response.status} yanıtı verdi.`);
    appendMessage(result.cevap || "Yanıt alınamadı.", "assistant", {
      sql: result.sql || result.data?.sql,
      rows: result.satirlar?.length || result.data?.rows?.length,
      sources: result.kaynaklar,
      metadata: Boolean(result.tool || result.method || result.data_source),
      tool: result.tool,
      method: result.method,
      dataSource: result.data_source,
    });
  } catch (error) {
    appendMessage(error.message || "İstek tamamlanamadı.", "assistant");
  } finally {
    setLoading(false);
    elements.questionInput.disabled = false;
    elements.questionInput.focus();
  }
}

async function runAnomalyScan() {
  elements.anomalyButton.disabled = true;
  elements.anomalyButton.textContent = "Taranıyor...";
  elements.anomalySummary.textContent = "İşlem tutarları analiz ediliyor";
  elements.anomalyResults.replaceChildren();

  try {
    const result = await getJson("/api/ml/transactions/anomalies?limit=500");
    const mediumRisk = result.risk_level_counts?.medium || 0;
    const lowRisk = result.risk_level_counts?.low || 0;
    const highRiskResults = result.results.filter((item) => item.risk_level === "high");
    const uniqueHighRiskResults = [...new Map(
      highRiskResults.map((item) => [String(item.transaction_id), item]),
    ).values()];
    anomalySummaryState = {
      sampleSize: result.sample_size,
      highRiskCount: uniqueHighRiskResults.length,
      mediumRiskCount: mediumRisk,
      lowRiskCount: lowRisk,
    };
    renderAnomalySummary();
    if (!uniqueHighRiskResults.length) {
      const empty = document.createElement("div");
      empty.className = "anomaly-empty";
      empty.textContent = "Yüksek riskli işlem bulunamadı.";
      elements.anomalyResults.append(empty);
      return;
    }

    uniqueHighRiskResults.forEach((item) => {
      const row = document.createElement("div");
      row.className = "anomaly-row";
      const identity = document.createElement("div");
      identity.className = "anomaly-identity";
      const type = document.createElement("strong");
      const customerLabel = item.customer_name || `Müşteri #${item.customer_id ?? "-"}`;
      type.textContent = `${item.transaction_type || "İşlem"} · ${customerLabel}`;
      const details = document.createElement("small");
      const segment = item.customer_segment ? ` · ${item.customer_segment}` : "";
      details.textContent = `${item.date || "Tarih yok"} · ${item.channel || "Kanal belirtilmemiş"} · Hesap ${item.account_id}${segment} · ${item.account_type || "Hesap türü yok"}`;
      identity.append(type, details);

      const amount = document.createElement("span");
      amount.className = "anomaly-amount";
      amount.textContent = currencyFormat.format(item.amount);

      const score = document.createElement("span");
      score.className = "anomaly-score";
      const riskLabels = { high: "Yüksek", medium: "Orta", low: "Düşük" };
      score.textContent = `${riskLabels[item.risk_level] || "İnceleme"} · ${Math.round(Number(item.risk_score) * 100)}% risk`;

      const reasons = document.createElement("span");
      reasons.className = "anomaly-reasons";
      const actor = item.customer_name ? `Müşteri: ${item.customer_name}` : `Müşteri: #${item.customer_id ?? "-"}`;
      const accountInfo = item.account_type ? ` · Hesap: ${item.account_type}` : "";
      const segmentInfo = item.customer_segment ? ` · Segment: ${item.customer_segment}` : "";
      reasons.textContent = `${actor}${segmentInfo}${accountInfo} · ${(item.anomaly_reasons || []).join(" · ") || "İstatistiksel sapma"}`;
      row.append(identity, amount, score, reasons);
      elements.anomalyResults.append(row);
    });
  } catch (error) {
    elements.anomalySummary.textContent = "Tarama tamamlanamadı";
    const message = document.createElement("div");
    message.className = "anomaly-empty";
    message.textContent = error.message || "ML servisine ulaşılamıyor.";
    elements.anomalyResults.append(message);
  } finally {
    elements.anomalyButton.disabled = false;
    elements.anomalyButton.innerHTML = 'Taramayı çalıştır <span aria-hidden="true">↗</span>';
  }
}

function renderAnomalySummary() {
  if (!elements.anomalySummary || !anomalySummaryState) return;
  const { sampleSize, highRiskCount, mediumRiskCount, lowRiskCount } = anomalySummaryState;
  elements.anomalySummary.textContent = `${numberFormat.format(sampleSize)} işlem tarandı · ${numberFormat.format(highRiskCount)} yüksek riskli işlem gösteriliyor · ${numberFormat.format(mediumRiskCount)} orta / ${numberFormat.format(lowRiskCount)} düşük risk gizli`;
}

elements.refreshButton?.addEventListener("click", loadDashboard);
elements.logsStatusFilter?.addEventListener("change", loadDashboard);
elements.period?.addEventListener("change", renderMonthlyChart);
elements.anomalyButton?.addEventListener("click", runAnomalyScan);
document.querySelectorAll("[data-chart-mode]").forEach((button) => {
  button.addEventListener("click", () => {
    currentChartMode = button.dataset.chartMode;
    document.querySelectorAll("[data-chart-mode]").forEach((modeButton) => {
      const selected = modeButton === button;
      modeButton.classList.toggle("is-selected", selected);
      modeButton.setAttribute("aria-pressed", String(selected));
    });
    renderMonthlyChart();
  });
});
elements.questionForm?.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = elements.questionInput.value.trim();
  if (!question || isLoading) return;
  elements.questionInput.value = "";
  askAnalyst(question);
});

document.querySelectorAll(".analyst-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    currentMode = tab.dataset.mode;
    document.querySelectorAll(".analyst-tab").forEach((item) => {
      const selected = item === tab;
      item.classList.toggle("is-selected", selected);
      item.setAttribute("aria-selected", String(selected));
    });
    elements.chatContext.textContent = currentMode === "sql"
      ? "Finansal veriler hakkında sorun"
      : "Kurum dokümanları hakkında sorun";
    elements.questionInput.placeholder = currentMode === "sql"
      ? "Bir veri sorusu yazın..."
      : "Bir doküman sorusu yazın...";
  });
});

elements.suggestions?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-question]");
  if (!button) return;
  elements.questionInput.value = button.dataset.question;
  elements.questionInput.focus();
});

elements.customerSearchForm?.addEventListener("submit", (event) => {
  event.preventDefault();
  customerSearch = elements.customerSearchInput.value.trim();
  customerOffset = 0;
  loadDashboard();
});

elements.customerPrevious?.addEventListener("click", () => {
  customerOffset = Math.max(0, customerOffset - customerPageSize);
  loadDashboard();
});

elements.customerNext?.addEventListener("click", () => {
  if (customerOffset + customerPageSize >= customerTotal) return;
  customerOffset += customerPageSize;
  loadDashboard();
});

elements.accountSearchForm?.addEventListener("submit", (event) => {
  event.preventDefault();
  accountSearch = elements.accountSearchInput.value.trim();
  accountOffset = 0;
  loadDashboard();
});

elements.accountPrevious?.addEventListener("click", () => {
  accountOffset = Math.max(0, accountOffset - accountPageSize);
  loadDashboard();
});

elements.accountNext?.addEventListener("click", () => {
  if (accountOffset + accountPageSize >= accountTotal) return;
  accountOffset += accountPageSize;
  loadDashboard();
});

elements.forecastHorizon?.addEventListener("change", loadDashboard);

document.querySelectorAll("[data-analyze-chart='monthly']").forEach((button) => {
  button.addEventListener("click", async () => {
    const resultContainer = document.querySelector("#monthly-chart-ai-result");
    const limit = elements.period?.value === "all" ? monthlyRows.length : Number(elements.period?.value || 12);
    const points = monthlyRows.slice(-limit).map((row) => ({ label: row.month, value: Number(row.total_amount) || 0 }));
    button.disabled = true;
    button.textContent = "Analiz ediliyor…";
    resultContainer.replaceChildren();
    try {
      const response = await apiFetch("/api/ai/analyze-chart", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ title: "Aylık işlem hacmi", data_source: "fact_islem · islem_tarihi/tutar", points }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || `Sunucu ${response.status} yanıtı verdi.`);
      const answer = document.createElement("p");
      answer.textContent = result.answer;
      const details = document.createElement("p");
      details.className = "chart-ai-meta";
      const changeText = result.metrics.change_percent == null ? "hesaplanamadı" : `${result.metrics.change_percent}%`;
      details.textContent = `${result.method} · ${result.data_source} · Değişim ${changeText}`;
      resultContainer.append(answer, details);
    } catch (error) {
      const message = document.createElement("p");
      message.textContent = error.message || "Grafik analizi tamamlanamadı.";
      resultContainer.append(message);
    } finally {
      button.disabled = false;
      button.innerHTML = "✦ AI ile analiz et";
    }
  });
});

elements.customerListBody?.addEventListener("click", async (event) => {
  const row = event.target.closest("[data-customer-id]");
  if (!row) return;
  selectedCustomerId = Number(row.dataset.customerId);
  document.querySelectorAll(".customer-row").forEach((item) => {
    item.classList.toggle("is-selected", item === row);
  });
  elements.customer360.innerHTML = '<div class="customer-360-empty">Customer 360 yükleniyor</div>';
  try {
    const detail = await getJson(`/api/customers/${selectedCustomerId}/360`);
    renderCustomer360(detail);
  } catch (error) {
    elements.customer360.innerHTML = "";
    const message = document.createElement("div");
    message.className = "customer-360-empty";
    message.textContent = error.message || "Customer 360 yüklenemedi.";
    elements.customer360.append(message);
  }
});

if (pageName === "anomalies") {
  void runAnomalyScan();
}

document.querySelectorAll(".nav-link").forEach((link) => {
  link.addEventListener("click", () => {
    const sidebar = document.querySelector(".sidebar");
    const toggle = document.querySelector("#nav-toggle");
    sidebar?.classList.remove("nav-open");
    toggle?.setAttribute("aria-expanded", "false");
    toggle?.setAttribute("aria-label", "Menüyü aç");
  });
});

const navToggle = document.querySelector("#nav-toggle");
navToggle?.addEventListener("click", () => {
  const isOpen = document.querySelector(".sidebar")?.classList.toggle("nav-open") ?? false;
  navToggle.setAttribute("aria-expanded", String(isOpen));
  navToggle.setAttribute("aria-label", isOpen ? "Menüyü kapat" : "Menüyü aç");
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  document.querySelector(".sidebar")?.classList.remove("nav-open");
  navToggle?.setAttribute("aria-expanded", "false");
  navToggle?.setAttribute("aria-label", "Menüyü aç");
});

void loadDashboard();