// main.js — fetches orders from Supabase and renders the table
// Credentials are injected via window.ENV (set by a build step) or
// read from meta tags for a pure static deploy.

const SUPABASE_URL = "https://predmaqxqskllvqutlbz.supabase.co";
const SUPABASE_ANON = "sb_publishable_sK7qO_A-SOtO-_pnzGUOHA_sOw7fQK0";

const HEADERS = {
  apikey: SUPABASE_ANON,
  Authorization: `Bearer ${SUPABASE_ANON}`,
};

let allOrders = [];

async function fetchOrders() {
  const url =
    `${SUPABASE_URL}/rest/v1/orders` +
    `?select=crm_id,first_name,last_name,phone,city,total_sum,status,utm_source,created_at` +
    `&order=created_at.desc&limit=200`;

  const resp = await fetch(url, { headers: HEADERS });
  if (!resp.ok) throw new Error(`Supabase ${resp.status}: ${await resp.text()}`);
  return resp.json();
}

function statusBadge(status) {
  const map = {
    new:         "badge-new",
    "in-progress": "badge-in-progress",
    complete:    "badge-complete",
    cancel:      "badge-cancel",
  };
  const cls = map[status] || "badge-default";
  return `<span class="badge ${cls}">${status}</span>`;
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

function renderTable(orders) {
  const tbody = document.getElementById("orders-body");
  if (!orders.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading">Заказов не найдено</td></tr>`;
    return;
  }

  tbody.innerHTML = orders
    .map(
      (o) => `
      <tr>
        <td>${o.crm_id ?? "—"}</td>
        <td>${o.first_name ?? ""} ${o.last_name ?? ""}</td>
        <td>${o.phone ?? "—"}</td>
        <td>${o.city ?? "—"}</td>
        <td>${fmtSum(o.total_sum)}</td>
        <td>${statusBadge(o.status)}</td>
        <td>${o.utm_source ?? "—"}</td>
        <td>${fmtDate(o.created_at)}</td>
      </tr>`
    )
    .join("");
}

function renderStats(orders) {
  document.getElementById("stat-total").textContent = orders.length;
  document.getElementById("stat-new").textContent = orders.filter(
    (o) => o.status === "new"
  ).length;
  const sum = orders.reduce((acc, o) => acc + (Number(o.total_sum) || 0), 0);
  document.getElementById("stat-sum").textContent = sum.toLocaleString("ru-RU");
  const cities = new Set(orders.map((o) => o.city).filter(Boolean));
  document.getElementById("stat-cities").textContent = cities.size;
}

function applyFilters() {
  const search = document.getElementById("search").value.toLowerCase();
  const statusF = document.getElementById("filter-status").value;
  const sourceF = document.getElementById("filter-source").value;

  const filtered = allOrders.filter((o) => {
    const name = `${o.first_name ?? ""} ${o.last_name ?? ""} ${o.phone ?? ""}`.toLowerCase();
    if (search && !name.includes(search)) return false;
    if (statusF && o.status !== statusF) return false;
    if (sourceF && o.utm_source !== sourceF) return false;
    return true;
  });

  renderTable(filtered);
}

async function init() {
  try {
    allOrders = await fetchOrders();
  } catch (err) {
    document.getElementById("orders-body").innerHTML =
      `<tr><td colspan="8" class="loading">Ошибка: ${err.message}</td></tr>`;
    return;
  }

  renderStats(allOrders);
  renderTable(allOrders);

  const ts = new Date().toLocaleTimeString("ru-RU");
  document.getElementById("last-updated").textContent = `Обновлено: ${ts}`;

  // Wire up filters
  ["search", "filter-status", "filter-source"].forEach((id) => {
    document.getElementById(id).addEventListener("input", applyFilters);
  });
}

init();
