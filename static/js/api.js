/* QuickBite shared frontend helpers: API calls, auth state, header, notifications, toasts. */
(function () {
  const TOKEN_KEY = "qb_token";
  const USER_KEY = "qb_user";

  // ---------- storage (wrapped: storage can be unavailable) ----------
  function store(key, value) {
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, value);
    } catch (e) { /* ignore */ }
  }
  function load(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }

  const Auth = {
    token: () => load(TOKEN_KEY),
    user() {
      try { return JSON.parse(load(USER_KEY) || "null"); } catch (e) { return null; }
    },
    set(token, user) { store(TOKEN_KEY, token); store(USER_KEY, JSON.stringify(user)); },
    setUser(user) { store(USER_KEY, JSON.stringify(user)); },
    clear() { store(TOKEN_KEY, null); store(USER_KEY, null); },
  };

  // ---------- API ----------
  function errorMessage(data, status) {
    if (!data) return `Request failed (${status})`;
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      // Pydantic validation errors -> readable text
      return data.detail.map((d) => {
        const field = (d.loc || []).filter((x) => x !== "body").join(".");
        return field ? `${field}: ${d.msg}` : d.msg;
      }).join("; ");
    }
    return `Request failed (${status})`;
  }

  async function request(method, path, body) {
    const headers = { "Accept": "application/json" };
    const token = Auth.token();
    if (token) headers["Authorization"] = "Bearer " + token;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let res;
    try {
      res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      throw new Error("Cannot reach the server. Is it running?");
    }
    let data = null;
    const text = await res.text();
    if (text) { try { data = JSON.parse(text); } catch (e) { data = null; } }
    if (res.status === 401 && token) {
      Auth.clear();
      location.href = "/login.html?next=" + encodeURIComponent(location.pathname + location.search);
      throw new Error("Session expired");
    }
    if (!res.ok) {
      const err = new Error(errorMessage(data, res.status));
      err.status = res.status;
      throw err;
    }
    return data;
  }

  const API = {
    get: (p) => request("GET", p),
    post: (p, b) => request("POST", p, b === undefined ? {} : b),
    put: (p, b) => request("PUT", p, b),
    patch: (p, b) => request("PATCH", p, b),
    del: (p) => request("DELETE", p),
  };

  // ---------- small utils ----------
  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }
  const money = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });

  const STATUS = {
    PLACED: ["Placed", "warn"], ACCEPTED: ["Accepted", "brand"], REJECTED: ["Rejected", "bad"],
    PREPARING: ["Preparing", "brand"], READY: ["Ready for pickup", "brand"],
    PICKED_UP: ["Out for delivery", "warn"], DELIVERED: ["Delivered", "ok"],
  };
  function statusPill(s) {
    const [label, cls] = STATUS[s] || [s, ""];
    return `<span class="pill ${cls}">${esc(label)}</span>`;
  }
  function payPill(s) {
    const cls = { PAID: "ok", PENDING: "warn", REFUNDED: "bad", CANCELLED: "bad" }[s] || "";
    return `<span class="pill ${cls}">${esc(s)}</span>`;
  }

  let toastTimer;
  function toast(msg, type) {
    let el = document.getElementById("toast");
    if (!el) { el = document.createElement("div"); el.id = "toast"; document.body.appendChild(el); }
    el.textContent = msg;
    el.className = "show " + (type || "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.className = ""; }, 3200);
  }

  function homeFor(role) {
    return { restaurant: "/owner.html", delivery: "/delivery.html", admin: "/admin.html" }[role] || "/index.html";
  }

  /** Redirect to login unless the user has one of the given roles. Returns the user. */
  function requireRole(...roles) {
    const user = Auth.user();
    if (!user || !Auth.token()) {
      location.href = "/login.html?next=" + encodeURIComponent(location.pathname + location.search);
      throw new Error("redirect");
    }
    if (roles.length && !roles.includes(user.role)) {
      location.href = homeFor(user.role);
      throw new Error("redirect");
    }
    return user;
  }

  // ---------- header ----------
  function renderHeader(active) {
    const user = Auth.user();
    const links = {
      guest: [["browse", "/index.html", "Restaurants"], ["login", "/login.html", "Log in / Sign up"]],
      customer: [["browse", "/index.html", "Restaurants"], ["cart", "/cart.html", "Cart"],
                 ["orders", "/orders.html", "My Orders"], ["profile", "/profile.html", "Profile"]],
      restaurant: [["owner", "/owner.html", "My Restaurant"], ["profile", "/profile.html", "Profile"]],
      delivery: [["delivery", "/delivery.html", "Deliveries"], ["profile", "/profile.html", "Profile"]],
      admin: [["admin", "/admin.html", "Admin Panel"], ["profile", "/profile.html", "Profile"]],
    }[user ? user.role : "guest"];

    const nav = links.map(([key, href, text]) =>
      `<a href="${href}" class="${key === active ? "active" : ""}" data-key="${key}">${text}</a>`).join("");
    const extra = user
      ? `<span class="bell"><button class="linkish" id="bellBtn" aria-label="Notifications">🔔<span id="bellCount" class="badge-count hidden">0</span></button>
           <div id="notifPanel" class="notif-panel hidden"></div></span>
         <span class="small muted">Hi, ${esc(user.name.split(" ")[0])}</span>
         <button class="linkish" id="logoutBtn">Log out</button>`
      : "";

    const header = document.createElement("header");
    header.className = "topbar";
    header.innerHTML = `<div class="inner">
        <a class="logo" href="${user ? homeFor(user.role) : "/index.html"}">Quick<span>Bite</span></a>
        <nav class="nav">${nav}${extra}</nav></div>`;
    document.body.prepend(header);

    if (user) {
      document.getElementById("logoutBtn").onclick = async () => {
        try { await API.post("/api/auth/logout"); } catch (e) { /* ignore */ }
        Auth.clear();
        location.href = "/index.html";
      };
      const panel = document.getElementById("notifPanel");
      document.getElementById("bellBtn").onclick = async (ev) => {
        ev.stopPropagation();
        panel.classList.toggle("hidden");
        if (!panel.classList.contains("hidden")) await loadNotifications(true);
      };
      document.addEventListener("click", (ev) => {
        if (!panel.contains(ev.target)) panel.classList.add("hidden");
      });
      loadNotifications(false);
      setInterval(() => loadNotifications(false), 15000);
    }
  }

  async function loadNotifications(renderPanel) {
    let data;
    try { data = await API.get("/api/notifications"); } catch (e) { return; }
    const count = document.getElementById("bellCount");
    if (count) {
      count.textContent = data.unread;
      count.classList.toggle("hidden", data.unread === 0);
    }
    // Let pages refresh themselves when the notification feed changes.
    document.dispatchEvent(new CustomEvent("qb:notifications", { detail: data }));
    const panel = document.getElementById("notifPanel");
    if (!panel || (!renderPanel && panel.classList.contains("hidden"))) return;
    panel.innerHTML = `<div class="row between" style="padding:.3rem .5rem">
        <strong>Notifications</strong>
        <button class="btn small secondary" id="readAll">Mark all read</button></div>` +
      (data.items.length
        ? data.items.map((n) => `<div class="n ${n.is_read ? "" : "unread"}">${esc(n.message)}
             <time>${esc(n.created_at)}</time></div>`).join("")
        : `<div class="empty small">No notifications yet</div>`);
    document.getElementById("readAll").onclick = async (ev) => {
      ev.stopPropagation();
      await API.post("/api/notifications/read-all");
      loadNotifications(true);
    };
  }

  window.QB = { API, Auth, esc, money, statusPill, payPill, toast, requireRole, renderHeader, homeFor };
})();
