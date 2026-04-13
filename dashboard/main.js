// main.js — fetches orders from Supabase and renders the table
// Credentials are injected via window.ENV (set by a build step) or
// read from meta tags for a pure static deploy.

const SUPABASE_URL = "https://predmaqxqskllvqutlbz.supabase.co";
const SUPABASE_KEY = "sb_publishable_sK7qO_A-SOtO-_pnzGUOHA_sOw7fQK0";

// Base schema columns (run supabase/migrate.sql in SQL Editor for extended columns)
const EXTENDED_COLS = "crm_id,first_name,last_name,phone,city,total_sum,status,utm_source,items,synced_at";
const BASE_COLS     = "id,number,customer_name,customer_phone,status,total_sum,currency,synced_at";

const HEADERS = {
  apikey: SUPABASE_KEY,
  Authorization: `Bearer ${SUPABASE_KEY}`,
};

let allOrders = [];
let isExtended = false;

async function detectSchema() {
  // Check if extended columns exist by trying to fetch crm_id
  const resp = await fetch(
    `${SUPABASE_URL}/rest/v1/orders?select=crm_id&limit=1`,
    { headers: HEADERS }
  );
  isExtended = resp.ok && resp.status !== 400;
}

async function fetchOrders() {
  await detectSchema();
  const cols = isExtended ? EXTENDED_COLS : BASE_COLS;
  // Always sort by synced_at desc — id is stored as text so numeric sort breaks
  const url  = `${SUPABASE_URL}/rest/v1/orders?select=${cols}&order=synced_at.desc&limit=200`;

  const resp = await fetch(url, { headers: HEADERS });
  if (!resp.ok) throw new Error(`Supabase ${resp.status}: ${await resp.text()}`);
  return resp.json();
}

// Normalize row → unified shape regardless of schema
function normalizeRow(o) {
  if (isExtended) {
    return {
      crmId:   o.crm_id,
      name:    `${o.first_name ?? ""} ${o.last_name ?? ""}`.trim(),
      phone:   o.phone,
      city:    o.city,
      total:   o.total_sum,
      status:  o.status,
      source:  o.utm_source,
      date:    o.synced_at,
    };
  }
  return {
    crmId:  o.id || o.number,
    name:   o.customer_name,
    phone:  o.customer_phone,
    city:   "—",
    total:  o.total_sum,
    status: o.status,
    source: "—",
    date:   o.synced_at,
  };
}

function statusBadge(status) {
  const map = {
    new:             "badge-new",
    "in-progress":   "badge-in-progress",
    complete:        "badge-complete",
    cancel:          "badge-cancel",
    "offer-analog":  "badge-in-progress",
    "client-confirmed": "badge-new",
  };
  const cls = map[status] || "badge-default";
  return `<span class="badge ${cls}">${status ?? "—"}</span>`;
}

function fmtDate(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("ru-RU", {
    day: "2-digit", month: "2-digit", year: "numeric",
  });
}

function fmtSum(n) {
  if (n == null) return "—";
  return Number(n).toLocaleString("ru-RU") + " ₸";
}

function renderTable(rows) {
  const tbody = document.getElementById("orders-body");
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading">Заказов не найдено</td></tr>`;
    return;
  }

  tbody.innerHTML = rows
    .map(
      (o) => `
      <tr>
        <td>${o.crmId ?? "—"}</td>
        <td>${o.name || "—"}</td>
        <td>${o.phone ?? "—"}</td>
        <td>${o.city ?? "—"}</td>
        <td>${fmtSum(o.total)}</td>
        <td>${statusBadge(o.status)}</td>
        <td>${o.source ?? "—"}</td>
        <td>${fmtDate(o.date)}</td>
      </tr>`
    )
    .join("");
}

function renderStats(rows) {
  document.getElementById("stat-total").textContent = rows.length;
  document.getElementById("stat-new").textContent = rows.filter(
    (o) => o.status === "new"
  ).length;
  const sum = rows.reduce((acc, o) => acc + (Number(o.total) || 0), 0);
  document.getElementById("stat-sum").textContent = sum.toLocaleString("ru-RU");
  const cities = new Set(rows.map((o) => o.city).filter((c) => c && c !== "—"));
  document.getElementById("stat-cities").textContent = cities.size || "—";
}

let normalizedOrders = [];

function applyFilters() {
  const search  = document.getElementById("search").value.toLowerCase();
  const statusF = document.getElementById("filter-status").value;
  const sourceF = document.getElementById("filter-source").value;

  const filtered = normalizedOrders.filter((o) => {
    const haystack = `${o.name ?? ""} ${o.phone ?? ""}`.toLowerCase();
    if (search && !haystack.includes(search)) return false;
    if (statusF && o.status !== statusF) return false;
    if (sourceF && o.source !== sourceF) return false;
    return true;
  });

  renderTable(filtered);
}

async function init() {
  try {
    const raw = await fetchOrders();
    normalizedOrders = raw.map(normalizeRow);
    allOrders = normalizedOrders;
  } catch (err) {
    document.getElementById("orders-body").innerHTML =
      `<tr><td colspan="8" class="loading">Ошибка: ${err.message}</td></tr>`;
    return;
  }

  renderStats(normalizedOrders);
  renderTable(normalizedOrders);

  const ts = new Date().toLocaleTimeString("ru-RU");
  document.getElementById("last-updated").textContent = `Обновлено: ${ts}`;

  ["search", "filter-status", "filter-source"].forEach((id) => {
    document.getElementById(id).addEventListener("input", applyFilters);
  });
}

init();
