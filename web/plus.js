/* AdGuard Home Plus: Hebrew RTL UI, modern theme, AI assistant, devices, health & self-repair. */
(function () {
  "use strict";

  const qs = new URLSearchParams(location.search);
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch {} },
  };
  if (qs.get("lang")) store.set("agp_lang", qs.get("lang"));
  if (qs.get("theme")) store.set("agp_theme", qs.get("theme"));

  const lang = store.get("agp_lang", "he");
  const HE = lang === "he";
  const T = (he, en) => (HE ? he : en);
  const theme = store.get("agp_theme", "dark");

  document.documentElement.classList.add("agp", "agp-theme-" + theme);
  document.documentElement.lang = HE ? "he" : "en";
  document.documentElement.dir = HE ? "rtl" : "ltr";

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (sel, root) => (root || document).querySelector(sel);
  const el = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const isolate = (h) => h.replace(/(^|[\s(>א-ת-])((?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,}(?::\d+)?|\d{1,3}(?:\.\d{1,3}){3})(?=$|[\s),.?!:;<])/gi, '$1<bdi dir="ltr">$2</bdi>');

  function md(text) {
    let h = esc(text || "");
    h = h.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    h = h.replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>");
    h = isolate(h);
    return h.split("\n").map((l) => (l.trim() ? `<p style="margin:0 0 6px">${l}</p>` : "")).join("");
  }

  async function api(ep, data) {
    const url = `/plus/api?ep=${encodeURIComponent(ep)}&lang=${HE ? "he" : "en"}&_=${Date.now()}`;
    const opts = data !== undefined
      ? { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }
      : { method: "GET", credentials: "same-origin" };
    const r = await fetch(url, opts);
    const j = await r.json();
    if (j && j.error) throw new Error(j.error);
    return j;
  }

  function toast(msg, kind = "info") {
    let box = $("#agp-toasts");
    if (!box) { box = el('<div id="agp-toasts" aria-live="polite"></div>'); document.body.appendChild(box); }
    const t = el(`<div class="agp-toast agp-toast-${kind}"></div>`);
    t.textContent = msg;
    box.appendChild(t);
    setTimeout(() => t.remove(), 3800);
  }

  // ---- Translation Observer
  const DICT = window.AGP_HE || {};
  const PATTERNS = window.AGP_HE_PATTERNS || [];
  const SKIP = new Set(["SCRIPT", "STYLE", "CODE", "PRE", "TEXTAREA", "NOSCRIPT"]);
  function trStr(v) {
    const t = (v || "").trim();
    if (!t || !/[A-Za-z]/.test(t)) return null;
    const n = t.replace(/\s+/g, " ");
    let h = DICT[n];
    if (h === undefined) {
      for (const [re, rep] of PATTERNS) { if (re.test(n)) { h = n.replace(re, rep); break; } }
    }
    if (!h || h === n) return null;
    return v.replace(t, h);
  }
  function translateNode(root) {
    if (!HE || !root) return;
    if (root.nodeType === 3) {
      if (root.parentElement && root.parentElement.closest(".agp-no-tr,.agp-sheet,.agp-topbar,.agp-dash-strip,script,style,code,pre")) return;
      const h = trStr(root.nodeValue);
      if (h) root.nodeValue = h;
      return;
    }
    if (root.nodeType !== 1 || SKIP.has(root.tagName) || (root.classList && (root.classList.contains("agp-no-tr") || root.classList.contains("agp-sheet")))) return;
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    let n;
    while ((n = tw.nextNode())) nodes.push(n);
    for (const t of nodes) translateNode(t);
  }

  // ---- Slide-over Panel
  let panelEl = null;
  function closePanel() {
    if (!panelEl) return;
    const p = panelEl; panelEl = null;
    p.classList.remove("agp-open");
    setTimeout(() => p.remove(), 220);
  }
  function openPanel(title, icon, contentEl, wide = false) {
    if (panelEl) { panelEl.remove(); panelEl = null; }
    const p = el(`<div class="agp-overlay agp-no-tr"><aside class="agp-sheet ${wide ? "agp-wide" : ""}" role="dialog" aria-modal="true">
      <header class="agp-sheet-head"><span class="agp-sheet-icon">${icon}</span><h3>${esc(title)}</h3>
      <button class="agp-icon-btn agp-close" aria-label="${T("סגור", "Close")}">✕</button></header>
      <div class="agp-sheet-body"></div></aside></div>`);
    p.querySelector(".agp-sheet-body").appendChild(contentEl);
    p.addEventListener("mousedown", (e) => { if (e.target === p) closePanel(); });
    p.querySelector(".agp-close").addEventListener("click", closePanel);
    document.body.appendChild(p);
    panelEl = p;
    requestAnimationFrame(() => p.classList.add("agp-open"));
    return p;
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePanel();
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
  });

  // ---- AI Assistant Panel
  async function openAI(initialAsk) {
    const wrap = el(`<div>
      <div class="agp-chips">
        <button class="agp-suggest" data-q="${T("למה האתר הזה לא נטען?", "Why doesn't this site load?")}">${T("למה אתר לא נטען?", "Why won't a site load?")}</button>
        <button class="agp-suggest" data-q="${T("איזה מכשיר הכי פעיל היום?", "Which device is most active today?")}">${T("איזה מכשיר הכי פעיל?", "Most active device?")}</button>
        <button class="agp-suggest" data-q="${T("יש משהו חשוד ברשת היום?", "Anything suspicious today?")}">${T("משהו חשוד היום?", "Anything suspicious?")}</button>
      </div>
      <div class="agp-chat-list" id="agp-chat-list"></div>
      <form class="agp-quick-form" id="agp-ai-form">
        <input class="agp-input" id="agp-ai-in" placeholder="${T("שאל את עוזר ה-AI על הרשת או ה-DNS...", "Ask AI about your network or DNS...")}" required />
        <button class="agp-pill-btn agp-primary" type="submit">${T("שלח", "Send")}</button>
      </form>
    </div>`);
    openPanel(T("עוזר AI לרשת", "AI Network Assistant"), "✨", wrap);
    const list = wrap.querySelector("#agp-chat-list");
    const ask = async (q) => {
      list.appendChild(el(`<div class="agp-msg agp-msg-user">${esc(q)}</div>`));
      const wait = el(`<div class="agp-msg agp-msg-ai">${T("בודק נתונים חיים מ-AdGuard Home...", "Checking live AdGuard Home data...")}</div>`);
      list.appendChild(wait);
      try {
        const res = await api("ai_chat", { question: q });
        wait.innerHTML = md(res.reply) + `<div class="agp-msg-meta">${esc(res.provider || "AI")}</div>`;
      } catch (e) {
        wait.textContent = e.message;
      }
    };
    wrap.querySelectorAll(".agp-suggest").forEach((b) => b.addEventListener("click", () => ask(b.dataset.q)));
    wrap.querySelector("#agp-ai-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const inp = wrap.querySelector("#agp-ai-in");
      const q = inp.value.trim();
      if (!q) return;
      inp.value = "";
      ask(q);
    });
    if (initialAsk) ask(initialAsk);
  }

  // ---- Why is it blocked?
  async function openCheck(initialDomain) {
    const wrap = el(`<div>
      <form class="agp-quick-form" id="agp-chk-form">
        <input class="agp-input" id="agp-chk-in" dir="ltr" placeholder="example.com" value="${esc(initialDomain || "")}" required />
        <button class="agp-pill-btn agp-primary" type="submit">${T("בדוק", "Check")}</button>
      </form>
      <div id="agp-chk-res" style="margin-top:16px"></div>
    </div>`);
    openPanel(T("למה האתר חסום?", "Why is it blocked?"), "🔍", wrap);
    const run = async (d) => {
      const box = wrap.querySelector("#agp-chk-res");
      box.innerHTML = `<div class="agp-item">${T("בודק...", "Checking...")}</div>`;
      try {
        const r = await api("check_domain", { domain: d });
        const badge = r.verdict === "blocked" ? "bad" : (r.verdict === "allowed" ? "ok" : "info");
        const cats = (r.categories || []).map((c) => `<span class="agp-badge agp-badge-warn">${esc(c.label)}</span>`).join(" ");
        box.innerHTML = `<div class="agp-card">
          <div class="agp-card-head"><bdi dir="ltr">${esc(r.domain)}</bdi><span class="agp-badge agp-badge-${badge}">${esc(r.verdict.toUpperCase())}</span></div>
          <p style="margin:0 0 10px">${isolate(esc(r.summary))}</p>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px">${cats}</div>
          <div style="display:flex;gap:8px">
            <button class="agp-pill-btn agp-primary" data-act="allow">${T("אפשר דומיין", "Allow domain")}</button>
            <button class="agp-pill-btn" data-act="block">${T("חסום דומיין", "Block domain")}</button>
          </div>
        </div>`;
        box.querySelectorAll("[data-act]").forEach((btn) => btn.addEventListener("click", async () => {
          await api("domain_action", { domain: r.domain, action: btn.dataset.act });
          toast(T("החוק עודכן", "Rule updated"), "ok");
          run(r.domain);
        }));
      } catch (e) {
        box.textContent = e.message;
      }
    };
    wrap.querySelector("#agp-chk-form").addEventListener("submit", (e) => {
      e.preventDefault();
      run(wrap.querySelector("#agp-chk-in").value.trim());
    });
    if (initialDomain) run(initialDomain);
  }

  // ---- Home Devices
  async function openDevices() {
    const wrap = el(`<div><div class="agp-item-list" id="agp-dev-list">${T("טוען מכשירים...", "Loading devices...")}</div></div>`);
    openPanel(T("מכשירים בבית", "Home Devices"), "📱", wrap, true);
    const load = async () => {
      const r = await api("devices");
      const list = wrap.querySelector("#agp-dev-list");
      list.innerHTML = "";
      for (const d of r.devices || []) {
        const badge = d.blocked
          ? `<span class="agp-badge agp-badge-bad">${T("מנותק", "Cut off")}</span>`
          : (d.focus ? `<span class="agp-badge agp-badge-warn">${T("מצב שיעורים", "Homework mode")}</span>` : `<span class="agp-badge agp-badge-ok">${T("מחובר", "Online")}</span>`);
        const row = el(`<div class="agp-item">
          <div>
            <div class="agp-item-title">${esc(d.name || d.ip)} ${badge}</div>
            <div class="agp-item-sub"><bdi dir="ltr">${esc(d.ip)}${d.vendor ? " · " + esc(d.vendor) : ""}</bdi></div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${d.blocked
              ? `<button class="agp-pill-btn agp-primary" data-re="${esc(d.key)}">${T("חבר מחדש", "Reconnect")}</button>`
              : `<button class="agp-pill-btn" data-cut="${esc(d.key)}" data-min="60">${T("נתק לשעה", "Cut off 1h")}</button>`}
          </div>
        </div>`);
        const cutBtn = row.querySelector("[data-cut]");
        if (cutBtn) cutBtn.addEventListener("click", async () => { await api("device_cutoff", { key: d.key, minutes: 60 }); toast(T("המכשיר נותק", "Device cut off"), "ok"); load(); });
        const reBtn = row.querySelector("[data-re]");
        if (reBtn) reBtn.addEventListener("click", async () => { await api("device_reconnect", { key: d.key }); toast(T("המכשיר חובר מחדש", "Device reconnected"), "ok"); load(); });
        list.appendChild(row);
      }
    };
    load();
  }

  // ---- Server Health & Self-Repair + Security Score + Backups
  async function openHealth() {
    const wrap = el(`<div>${T("טוען מדדי שרת...", "Loading server health...")}</div>`);
    openPanel(T("בריאות השרת ותיקון עצמי", "Server Health & Self-Repair"), "❤️", wrap, true);
    const [h, sec, bk] = await Promise.all([api("health"), api("security"), api("backups")]);
    wrap.innerHTML = `
      <div class="agp-stat-grid">
        <div class="agp-mini-stat"><small>${T("מעבד", "CPU")}</small><b>${h.cpu.pct}%</b></div>
        <div class="agp-mini-stat"><small>${T("זיכרון", "RAM")}</small><b>${h.ram.pct}%</b></div>
        <div class="agp-mini-stat"><small>${T("דיסק", "Disk")}</small><b>${h.disk.pct}%</b></div>
        <div class="agp-mini-stat"><small>${T("ציון אבטחה", "Security")}</small><b>${sec.score}/100</b></div>
      </div>
      <div style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap">
        <button class="agp-pill-btn agp-primary" id="agp-fix-now">${T("הרץ אבחון ותיקון עכשיו", "Run diagnostics & repair")}</button>
        <button class="agp-pill-btn" id="agp-bk-now">${T("צור גיבוי עכשיו", "Create backup now")}</button>
      </div>
      <h4 style="margin:12px 0 8px">${T("בדיקות תקינות", "Health checks")}</h4>
      <div class="agp-item-list">
        ${(h.autofix.checks || []).map((c) => `<div class="agp-item"><span>${esc(c.label)}</span><span class="agp-badge agp-badge-${c.ok ? "ok" : "warn"}">${c.ok ? T("תקין", "OK") : T("אזהרה", "Warn")}</span></div>`).join("")}
      </div>
      <h4 style="margin:16px 0 8px">${T("גיבויים אחרונים", "Recent backups")} (${(bk.backups || []).length})</h4>
      <div class="agp-item-list">
        ${(bk.backups || []).slice(0, 4).map((b) => `<div class="agp-item"><span class="agp-item-sub"><bdi dir="ltr">${esc(b.name)}</bdi></span><span class="agp-badge agp-badge-info">${esc(b.reason)}</span></div>`).join("")}
      </div>
    `;
    wrap.querySelector("#agp-fix-now").addEventListener("click", async () => { await api("autofix_run", {}); toast(T("האבחון והתיקון הסתיימו", "Diagnostics & repair complete"), "ok"); openHealth(); });
    wrap.querySelector("#agp-bk-now").addEventListener("click", async () => { await api("backup_create", {}); toast(T("גיבוי נוצר בהצלחה", "Backup created"), "ok"); openHealth(); });
  }

  // ---- Settings
  async function openSettings() {
    const wrap = el(`<div>${T("טוען הגדרות...", "Loading settings...")}</div>`);
    openPanel(T("הגדרות AdGuard Plus", "AdGuard Plus Settings"), "⚙️", wrap);
    const cfg = await api("ai_config");
    const opts = Object.entries(cfg.providers || {}).map(([k, p]) => `<option value="${k}" ${cfg.mode === k ? "selected" : ""}>${esc(p.name)} ${p.has_key ? "✓" : ""}</option>`).join("");
    wrap.innerHTML = `<div class="agp-card">
      <div class="agp-card-head"><span>${T("ספק AI", "AI Provider")}</span></div>
      <select class="agp-input" id="agp-ai-mode" style="width:100%;margin-bottom:10px">
        <option value="auto" ${cfg.mode === "auto" ? "selected" : ""}>${T("אוטומטי (מפתחות שמורים ואז חינמי)", "Auto (saved keys, then keyless)")}</option>
        ${opts}
      </select>
      <label style="display:block;font-size:12px;margin-bottom:4px">${T("מפתח Google Gemini (חינמי)", "Google Gemini API Key (free)")}</label>
      <input class="agp-input" id="agp-gem-key" type="password" style="width:100%;margin-bottom:12px" placeholder="${cfg.providers?.gemini?.key_hint || "AIza..."}" />
      <button class="agp-pill-btn agp-primary" id="agp-save-ai">${T("שמור הגדרות", "Save settings")}</button>
    </div>`;
    wrap.querySelector("#agp-save-ai").addEventListener("click", async () => {
      const mode = wrap.querySelector("#agp-ai-mode").value;
      const gkey = wrap.querySelector("#agp-gem-key").value.trim();
      await api("ai_config_set", { mode, keys: gkey ? { gemini: gkey } : {} });
      toast(T("הגדרות נשמרו", "Settings saved"), "ok");
    });
  }

  // ---- Command Palette (Ctrl+K)
  function openPalette(initialQuery = "") {
    const o = el(`<div class="agp-overlay agp-open agp-palette-overlay agp-no-tr">
      <div class="agp-palette">
        <div class="agp-palette-head"><span>🔍</span><input class="agp-input" id="agp-pal-in" placeholder="${T("חפש כלי, בדוק דומיין או שאל AI...", "Search tool, check domain, or ask AI...")}" value="${esc(initialQuery)}" /></div>
        <div class="agp-palette-list" id="agp-pal-list"></div>
      </div>
    </div>`);
    const items = [
      { icon: "✨", label: T("פתח עוזר AI", "Open AI Assistant"), fn: () => openAI(o.querySelector("#agp-pal-in").value) },
      { icon: "🔍", label: T("למה האתר חסום?", "Why is it blocked?"), fn: () => openCheck() },
      { icon: "📱", label: T("מכשירים בבית", "Home Devices"), fn: () => openDevices() },
      { icon: "❤️", label: T("בריאות השרת ותיקון עצמי", "Server Health & Self-Repair"), fn: () => openHealth() },
      { icon: "⚙️", label: T("הגדרות AdGuard Plus", "AdGuard Plus Settings"), fn: () => openSettings() },
    ];
    const list = o.querySelector("#agp-pal-list");
    for (const it of items) {
      const b = el(`<button class="agp-pal-row"><span>${it.icon}</span><span>${esc(it.label)}</span></button>`);
      b.addEventListener("click", () => { o.remove(); it.fn(); });
      list.appendChild(b);
    }
    o.addEventListener("mousedown", (e) => { if (e.target === o) o.remove(); });
    document.body.appendChild(o);
    o.querySelector("#agp-pal-in").focus();
  }

  // ---- Power Menu
  function openPowerMenu(anchor) {
    const old = $(".agp-menu-pop"); if (old) { old.remove(); return; }
    const rect = anchor.getBoundingClientRect();
    const m = el(`<div class="agp-menu-pop agp-no-tr" style="top:${rect.bottom + 8}px;inset-inline-end:${Math.max(12, window.innerWidth - rect.right)}px">
      <button data-p="refresh_filters">🔄 ${T("עדכן רשימות חסימה", "Update filter lists")}</button>
      <button data-p="restart_dns">⚡ ${T("הפעל מחדש AdGuard Home", "Restart AdGuard Home")}</button>
      <button data-p="update_agh">⬆️ ${T("עדכן גרסת AdGuard Home", "Update AdGuard Home")}</button>
      <button data-p="reboot" class="agp-danger">⏻ ${T("הפעל מחדש את השרת", "Reboot server")}</button>
    </div>`);
    m.querySelectorAll("[data-p]").forEach((b) => b.addEventListener("click", async () => {
      m.remove();
      await api("power", { action: b.dataset.p });
      toast(T("הפעולה נשלחה", "Action executed"), "ok");
    }));
    document.body.appendChild(m);
    setTimeout(() => document.addEventListener("click", () => m.remove(), { once: true }), 10);
  }

  // ---- Topbar & Dashboard Hero Strip Injection
  function mountUI() {
    if ($("#agp-topbar")) return;
    const bar = el(`<div id="agp-topbar" class="agp-topbar agp-no-tr">
      <div class="agp-brand">
        <div class="agp-logo-badge">A+</div>
        <span>AdGuard Home <span style="color:var(--agp-accent)">Plus</span></span>
        <span class="agp-chip">AI</span>
      </div>
      <div class="agp-tools">
        <button class="agp-pill-btn agp-primary" data-tool="ai">✨ <span class="agp-lbl">${T("עוזר AI", "AI Assistant")}</span></button>
        <button class="agp-pill-btn" data-tool="check">🔍 <span class="agp-lbl">${T("למה חסום?", "Why blocked?")}</span></button>
        <button class="agp-pill-btn" data-tool="devices">📱 <span class="agp-lbl">${T("מכשירים", "Devices")}</span></button>
        <button class="agp-pill-btn" data-tool="health">❤️ <span class="agp-lbl">${T("בריאות השרת", "Health")}</span></button>
        <button class="agp-icon-btn" data-tool="palette" title="Ctrl+K">⌘</button>
        <button class="agp-icon-btn" data-tool="power" title="${T("תפריט הפעלה", "Power")}">⏻</button>
        <button class="agp-icon-btn" data-tool="settings" title="${T("הגדרות", "Settings")}">⚙️</button>
        <button class="agp-icon-btn" data-tool="theme" title="${T("מצב בהיר / כהה", "Theme")}">${theme === "dark" ? "☀️" : "🌙"}</button>
        <button class="agp-icon-btn" data-tool="lang">${T("EN", "עב")}</button>
      </div>
    </div>`);

    bar.addEventListener("click", (e) => {
      const b = e.target.closest("[data-tool]");
      if (!b) return;
      const t = b.dataset.tool;
      if (t === "ai") openAI();
      if (t === "check") openCheck();
      if (t === "devices") openDevices();
      if (t === "health") openHealth();
      if (t === "settings") openSettings();
      if (t === "palette") openPalette();
      if (t === "power") openPowerMenu(b);
      if (t === "theme") { store.set("agp_theme", theme === "dark" ? "light" : "dark"); location.reload(); }
      if (t === "lang") { store.set("agp_lang", HE ? "en" : "he"); location.reload(); }
    });
    document.body.insertBefore(bar, document.body.firstChild);

    // Dashboard Hero Strip
    const host = $(".page-main, main, .container") || document.body;
    const strip = el(`<div class="agp-dash-strip agp-no-tr" id="agp-dash-strip">
      <div class="agp-card">
        <div class="agp-card-head"><span>✨ ${T("תובנת AI יומית", "Daily AI Insight")}</span><span class="agp-badge agp-badge-ok">${T("פעיל", "Live")}</span></div>
        <div class="agp-insight-text" id="agp-insight-box">${T("מנתח נתוני DNS חיים...", "Analyzing live DNS stats...")}</div>
      </div>
      <div class="agp-card">
        <div class="agp-card-head"><span>🔍 ${T("בדיקת אתר מהירה והשהיה", "Quick Site Check & Pause")}</span></div>
        <form class="agp-quick-form" id="agp-hero-chk">
          <input class="agp-input" dir="ltr" placeholder="ads.example.com" required />
          <button class="agp-pill-btn agp-primary" type="submit">${T("בדוק", "Check")}</button>
        </form>
        <div class="agp-pause-row">
          <span>${T("השהה חסימה:", "Pause:")}</span>
          <button class="agp-pill-btn" data-pause="5">${T("5 דק'", "5m")}</button>
          <button class="agp-pill-btn" data-pause="30">${T("30 דק'", "30m")}</button>
          <button class="agp-pill-btn" data-pause="60">${T("שעה", "1h")}</button>
        </div>
      </div>
    </div>`);
    host.insertBefore(strip, host.firstChild);

    strip.querySelector("#agp-hero-chk").addEventListener("submit", (e) => {
      e.preventDefault();
      openCheck(strip.querySelector("input").value.trim());
    });
    strip.querySelectorAll("[data-pause]").forEach((b) => b.addEventListener("click", async () => {
      await api("pause_blocking", { minutes: Number(b.dataset.pause) });
      toast(T(`החסימה הושהתה ל-${b.dataset.pause} דקות`, `Protection paused for ${b.dataset.pause}m`), "ok");
    }));

    api("ai_insight").then((r) => {
      const box = $("#agp-insight-box");
      if (box && r.text) box.textContent = r.text;
    }).catch(() => {});
  }

  function boot() {
    mountUI();
    if (HE) {
      translateNode(document.body);
      new MutationObserver((muts) => {
        for (const m of muts) m.addedNodes.forEach((n) => translateNode(n));
      }).observe(document.body, { childList: true, subtree: true });
    }
    const open = qs.get("open");
    if (open === "ai") openAI(qs.get("ask") || "");
    else if (open === "check") openCheck(qs.get("domain") || "");
    else if (open === "devices") openDevices();
    else if (open === "health") openHealth();
    else if (open === "settings") openSettings();
    else if (open === "palette") openPalette(qs.get("ask") || "");
    else if (open === "power") { const p = $('[data-tool="power"]'); if (p) openPowerMenu(p); }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
