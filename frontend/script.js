// Shared API helper
const API = {
  async request(path, opts = {}) {
    const res = await fetch(path, {
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    let data = null;
    try { data = await res.json(); } catch (_) {}
    if (!res.ok) throw new Error((data && data.error) || res.statusText);
    return data;
  },
  get(p) { return this.request(p); },
  post(p, body) { return this.request(p, { method: "POST", body: JSON.stringify(body || {}) }); },
  del(p) { return this.request(p, { method: "DELETE" }); },
};

async function requireAuth() {
  try {
    const me = await API.get("/auth/me");
    if (!me.user) { window.location.href = "/login.html"; return null; }
    return me.user;
  } catch { window.location.href = "/login.html"; return null; }
}

async function logout() {
  try { await API.post("/auth/logout"); } catch {}
  window.location.href = "/login.html";
}

// ---------------- Login ----------------
function initLogin() {
  const form = document.getElementById("loginForm");
  const err = document.getElementById("err");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    err.textContent = "";
    try {
      await API.post("/auth/login", {
        email: form.email.value,
        password: form.password.value,
      });
      window.location.href = "/dashboard.html";
    } catch (ex) { err.textContent = ex.message; }
  });
}

// ---------------- Register ----------------
function initRegister() {
  const form = document.getElementById("regForm");
  const err = document.getElementById("err");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    err.textContent = "";
    try {
      await API.post("/auth/register", {
        email: form.email.value,
        password: form.password.value,
      });
      window.location.href = "/dashboard.html";
    } catch (ex) { err.textContent = ex.message; }
  });
}

// ---------------- Dashboard ----------------
let timelineChart = null;
let mixChart = null;

async function loadDomains() {
  const list = document.getElementById("domainList");
  const domains = await API.get("/dashboard/domains");
  if (!domains.length) {
    list.innerHTML = `<p style="color:#8b95c4">No domains yet. Add one above to get an API key.</p>`;
    return;
  }
  list.innerHTML = `<table><thead><tr>
      <th>Name</th><th>API Key</th><th>Endpoint</th><th></th>
    </tr></thead><tbody>
    ${domains.map(d => `<tr>
      <td>${d.name}</td>
      <td><span class="code">${d.api_key}</span></td>
      <td><span class="code">POST /api/login_attempt</span></td>
      <td><button class="btn ghost" onclick="deleteDomain(${d.id})">Delete</button></td>
    </tr>`).join("")}
  </tbody></table>`;
}

async function deleteDomain(id) {
  if (!confirm("Delete this domain and all its data?")) return;
  await API.del(`/dashboard/domains/${id}`);
  await loadAll();
}

async function addDomain(e) {
  e.preventDefault();
  const name = document.getElementById("domainName").value.trim();
  if (!name) return;
  await API.post("/dashboard/domains", { name });
  document.getElementById("domainName").value = "";
  await loadAll();
}

async function loadStats() {
  const s = await API.get("/dashboard/stats");
  document.getElementById("statTotal").textContent = s.total;
  document.getElementById("statFailed").textContent = s.failed;
  document.getElementById("statSuccess").textContent = s.success;
  document.getElementById("statBlocked").textContent = s.blocked;

  const labels = s.timeline.map(t => t.hour.slice(5));
  const failed = s.timeline.map(t => t.failed || 0);
  const success = s.timeline.map(t => t.success || 0);

  const ctx = document.getElementById("timelineChart");
  if (timelineChart) timelineChart.destroy();
  timelineChart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Failed", data: failed, borderColor: "#ff8a82", backgroundColor: "rgba(255,138,130,0.2)", tension: 0.3, fill: true },
        { label: "Success", data: success, borderColor: "#6ee7a3", backgroundColor: "rgba(110,231,163,0.2)", tension: 0.3, fill: true },
      ],
    },
    options: { responsive: true, plugins: { legend: { labels: { color: "#c5cdf0" } } },
      scales: { x: { ticks: { color: "#8b95c4" } }, y: { ticks: { color: "#8b95c4" }, beginAtZero: true } } },
  });

  const ctx2 = document.getElementById("mixChart");
  if (mixChart) mixChart.destroy();
  mixChart = new Chart(ctx2, {
    type: "doughnut",
    data: {
      labels: ["Success", "Failed", "Blocked IPs"],
      datasets: [{ data: [s.success, s.failed, s.blocked],
        backgroundColor: ["#6ee7a3", "#ff8a82", "#ffcf5c"] }],
    },
    options: { plugins: { legend: { labels: { color: "#c5cdf0" } } } },
  });
}

async function loadLogs() {
  const logs = await API.get("/dashboard/logs?limit=50");
  const el = document.getElementById("logTable");
  if (!logs.length) { el.innerHTML = `<p style="color:#8b95c4">No logs yet.</p>`; return; }
  el.innerHTML = `<table><thead><tr>
    <th>Time</th><th>IP</th><th>Username</th><th>Status</th><th>Domain</th>
  </tr></thead><tbody>
  ${logs.map(l => `<tr>
    <td>${new Date(l.timestamp + 'Z').toLocaleString()}</td>
    <td>${l.ip}</td><td>${l.username || '-'}</td>
    <td><span class="badge ${l.status}">${l.status}</span></td>
    <td>#${l.domain_id}</td>
  </tr>`).join("")}
  </tbody></table>`;
}

async function loadBlocked() {
  const rows = await API.get("/dashboard/blocked");
  const el = document.getElementById("blockedTable");
  if (!rows.length) { el.innerHTML = `<p style="color:#8b95c4">No active blocks.</p>`; return; }
  el.innerHTML = `<table><thead><tr>
    <th>IP</th><th>Domain</th><th>Blocked At</th><th></th>
  </tr></thead><tbody>
  ${rows.map(b => `<tr>
    <td><span class="code">${b.ip}</span></td>
    <td>#${b.domain_id}</td>
    <td>${new Date(b.timestamp + 'Z').toLocaleString()}</td>
    <td><button class="btn ghost" onclick="unblock('${b.ip}', ${b.domain_id})">Unblock</button></td>
  </tr>`).join("")}
  </tbody></table>`;
}

async function unblock(ip, domain_id) {
  await API.post("/dashboard/unblock", { ip, domain_id });
  await loadAll();
}

async function loadAdmin(user) {
  const panel = document.getElementById("adminPanel");
  if (!user || user.role !== "admin") { panel.style.display = "none"; return; }
  panel.style.display = "block";
  const [users, domains] = await Promise.all([
    API.get("/dashboard/admin/users"),
    API.get("/dashboard/admin/domains"),
  ]);
  document.getElementById("adminUsers").innerHTML = `<table><thead><tr>
    <th>Email</th><th>Role</th><th>Domains</th><th>Joined</th>
  </tr></thead><tbody>${users.map(u => `<tr>
    <td>${u.email}</td><td>${u.role}</td><td>${u.domains}</td>
    <td>${new Date(u.created_at + 'Z').toLocaleDateString()}</td></tr>`).join("")}</tbody></table>`;
  document.getElementById("adminDomains").innerHTML = `<table><thead><tr>
    <th>Name</th><th>Owner</th><th>API Key</th>
  </tr></thead><tbody>${domains.map(d => `<tr>
    <td>${d.name}</td><td>${d.owner}</td>
    <td><span class="code">${d.api_key}</span></td></tr>`).join("")}</tbody></table>`;
}

async function loadAll() {
  await Promise.all([loadDomains(), loadStats(), loadLogs(), loadBlocked()]);
}

async function initDashboard() {
  const user = await requireAuth();
  if (!user) return;
  document.getElementById("userEmail").textContent = user.email + (user.role === "admin" ? " (admin)" : "");
  document.getElementById("addDomainForm").addEventListener("submit", addDomain);
  document.getElementById("logoutBtn").addEventListener("click", logout);
  await loadAll();
  await loadAdmin(user);
  setInterval(loadAll, 10000); // live refresh
}

window.deleteDomain = deleteDomain;
window.unblock = unblock;
