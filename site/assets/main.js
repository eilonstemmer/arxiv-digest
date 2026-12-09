// Shared front-end logic. Talks to the backend under /api.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const nis = (n) => "₪" + Number(n).toLocaleString("en-US");

async function api(path, opts = {}) {
  const init = { credentials: "same-origin", ...opts };
  if (opts.json !== undefined) {
    init.method = init.method || "POST";
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(opts.json);
  }
  const r = await fetch("/api" + path, init);
  const data = r.headers.get("content-type")?.includes("json") ? await r.json() : null;
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "נא לבדוק את הפרטים בטופס" : "שגיאה, נסו שוב");
  }
  return data;
}

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function say(form, msg, ok = false) {
  const el = $(".form-msg", form);
  if (el) { el.textContent = msg; el.className = "form-msg " + (ok ? "ok" : "err"); }
}

let ME = { user: null };
const loggedIn = () => !!ME.user;
const goLogin = () => (location.href = "access.html?next=" + encodeURIComponent(location.pathname.slice(1) + location.search) + "#account");

async function checkout(body) {
  if (!loggedIn()) return goLogin();
  const r = await api("/checkout", { json: body });
  location.href = r.redirect;
}

// ---------- header ----------
const menuBtn = $(".menu-btn"), nav = $("#nav");
menuBtn?.addEventListener("click", () => menuBtn.setAttribute("aria-expanded", nav.classList.toggle("open")));

async function loadMe() {
  try { ME = await api("/me"); } catch { ME = { user: null }; }
  if (ME.user) { $("#acct-name").textContent = ME.user.name.split(" ")[0]; $("#acct-link").href = "account.html"; }
  return ME;
}

async function loadSettings() {
  const s = await api("/settings");
  $$("[data-seat-price]").forEach((e) => (e.textContent = nis(s.seat_price)));
  $$("[data-min-seats]").forEach((e) => (e.textContent = s.min_seats));
  return s;
}

// ---------- product cards ----------
function coverHtml(p) {
  return p.pages
    ? `<img class="cover-img" src="/api/cover/${p.id}" alt="" loading="lazy" draggable="false">`
    : `<div class="cover ${esc(p.color)}"><span class="cv-brand">☀ חומרים מאירים</span><span class="cv-label"><b>${esc(p.title)}</b><small>${esc(p.subtitle)}</small></span></div>`;
}

function card(p) {
  const digital = p.access
    ? `<div class="buy-row"><span>דיגיטלי · <b>יש לך גישה</b></span><a class="btn" href="viewer.html?id=${p.id}&project=1">▶ הקרנה בכיתה</a><a class="btn ghost" href="viewer.html?id=${p.id}">צפייה</a></div>`
    : p.in_sub
      ? `<div class="buy-row"><span>דיגיטלי · כלול במנוי בית ספר</span><a class="btn ghost" href="access.html#plans">למנוי</a></div>`
      : "";
  const printed = p.print_price != null
    ? `<div class="buy-row"><span>מודפס <b>${nis(p.print_price)}</b> <small class="muted">+ עותק דיגיטלי להקרנה</small></span><a class="btn" href="print.html?product=${p.id}">הזמנה</a></div>`
    : "";
  return `<article class="product">
    ${p.badge ? `<span class="badge-dot">${esc(p.badge)}</span>` : ""}
    ${coverHtml(p)}
    <h3>${esc(p.title)} ${esc(p.subtitle)}</h3>
    <p class="meta">${p.grades ? "כיתות " + esc(p.grades) + " · " : ""}${p.pages} עמודים${p.in_sub && !p.access ? " · כלול במנוי" : ""}</p>
    <div class="buy">${digital}${printed}</div>
  </article>`;
}

async function fillGrids() {
  for (const g of $$("[data-grid]")) {
    let items = await api("/products?kind=" + g.dataset.grid);
    if (g.dataset.limit) items = items.slice(0, +g.dataset.limit);
    g.innerHTML = items.length ? items.map(card).join("") : '<p class="muted">אין עדיין פריטים.</p>';
  }
}

// ---------- pages ----------
const pages = {
  async teachers() {
    const ok = ME.user && ["teacher", "coordinator", "admin"].includes(ME.user.role);
    $("#teacher-note").hidden = !!ok;
  },

  async parasha() {
    const { access, videos } = await api("/videos");
    const list = $("#video-list");
    list.innerHTML = videos.map((v) => `<li><button class="linkish" data-v="${v.id}">▶ ${esc(v.title)}</button><span class="muted">${v.minutes ? v.minutes + " דק׳" : ""}</span></li>`).join("") || "<li>אין עדיין סרטונים.</li>";
    const play = (v) => {
      $("#video").innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(v.youtube_id)}?rel=0&modestbranding=1" title="${esc(v.title)}" allow="fullscreen; encrypted-media" allowfullscreen></iframe>`;
    };
    if (!access) {
      $("#video-msg").innerHTML = 'הסרטונים כלולים במנוי בית ספר.<br><a class="btn" href="access.html">להצטרפות או כניסה</a>';
    } else if (videos[0]) play(videos[0]);
    $$("[data-v]").forEach((b) => b.addEventListener("click", () => {
      const v = videos.find((x) => x.id === +b.dataset.v);
      access ? play(v) : $("#video").scrollIntoView({ behavior: "smooth" });
    }));
  },

  async access() {
    const box = $("#account-box"), forms = $("#auth-forms");
    const next = new URLSearchParams(location.search).get("next");
    const done = async () => { if (next) location.href = next; else { await loadMe(); render(); } };
    function render() {
      box.hidden = !loggedIn();
      forms.hidden = loggedIn();
      $("#sub-form").hidden = !!ME.school;
      if (!loggedIn()) return;
      const u = ME.user, s = ME.school;
      const roles = { admin: "מנהל", coordinator: "רכז מנוי", teacher: "מורה", student: "תלמיד", member: "חשבון אישי" };
      box.innerHTML = `<h2>שלום ${esc(u.name)}</h2>
        <p>${esc(u.email)} · ${roles[u.role] || ""}</p>
        ${s ? `<p>מנוי: <b>${esc(s.name)}</b> · בתוקף עד ${esc(s.expires)}${s.active ? "" : " · <b class='err'>פג תוקף</b>"}</p>` : ""}
        ${s?.code ? `<div class="seats-mock"><div class="seats-head"><strong>קוד לתלמידים: <code>${esc(s.code)}</code><br>קוד למורים: <code>${esc(s.teacher_code)}</code></strong><span>${s.used} מתוך ${s.seats} מקומות בשימוש</span></div>
          <div class="meter"><span style="width:${Math.min(100, (s.used / s.seats) * 100)}%"></span></div>
          <p class="muted small">שלחו לתלמידים את קוד התלמידים, ואת קוד המורים רק למורים. כשכל המקומות תפוסים, הרשמה נוספת נחסמת.</p>
          <form id="seats-form" class="inline"><label>הוספת מקומות<input name="seats" type="number" min="1" value="5"></label><button class="btn">לתשלום</button><span class="form-msg"></span></form></div>` : ""}
        <p class="actions"><a class="btn" href="account.html">⚙ הגדרות חשבון</a>${u.role === "admin" ? '<a class="btn" href="admin.html">לאזור הניהול</a>' : ""}<button class="btn ghost" id="logout">יציאה</button></p>`;
      $("#logout").onclick = async () => { await api("/logout", { method: "POST" }); location.reload(); };
      $("#seats-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try { await checkout({ kind: "seats", seats: +formData(e.target).seats }); } catch (err) { say(e.target, err.message); }
      });
    }
    render();
    $("#login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try { await api("/login", { json: formData(e.target) }); await done(); } catch (err) { say(e.target, err.message); }
    });
    $("#forgot-open").addEventListener("click", () => {
      const f = $("#forgot-form");
      f.hidden = false;
      f.email.value = $("#login-form").email.value;
      f.scrollIntoView({ behavior: "smooth" });
    });
    $("#forgot-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/forgot", { json: formData(e.target) });
        say(e.target, "אם הכתובת רשומה, נשלח אליה קישור לאיפוס. בדקו גם בתיקיית הספאם.", true);
      } catch (err) { say(e.target, err.message); }
    });
    $("#register-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(e.target);
      if (!d.code) delete d.code;
      try { await api("/register", { json: d }); await done(); } catch (err) { say(e.target, err.message); }
    });
    const s = await loadSettings();
    const seats = $("#seats");
    seats.min = s.min_seats;
    const calc = () => ($("#seat-total").textContent = nis(Math.max(s.min_seats, +seats.value || 0) * s.seat_price));
    seats.addEventListener("input", calc);
    calc();
    $("#sub-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(e.target);
      try { await checkout({ kind: "subscription", seats: +d.seats, school_name: d.school_name }); } catch (err) { say(e.target, err.message); }
    });
  },

  async print() {
    const all = (await api("/products")).filter((p) => p.print_price != null);
    const sel = $("#print-product"), form = $("#print-form");
    sel.innerHTML = all.map((p) => `<option value="${p.id}" data-price="${p.print_price}">${esc(p.title)} ${esc(p.subtitle)} · ${nis(p.print_price)}</option>`).join("");
    const want = new URLSearchParams(location.search).get("product");
    if (want) sel.value = want;
    const total = () => ($("#print-total").textContent = nis((+sel.selectedOptions[0]?.dataset.price || 0) * (+form.qty.value || 0)));
    form.addEventListener("input", total);
    total();
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(form);
      try {
        await checkout({ kind: "print", product_id: +d.product_id, qty: +d.qty,
          shipping: { name: d.name, phone: d.phone, address: d.address, city: d.city } });
      } catch (err) { say(form, err.message); }
    });
  },

  async account() {
    if (!loggedIn()) return goLogin();
    $("#settings").hidden = false;
    const roles = { admin: "מנהל", coordinator: "רכז מנוי", teacher: "מורה", student: "תלמיד", member: "חשבון אישי" };

    // --- profile ---
    const pf = $("#profile-form");
    const fillProfile = () => { pf.name.value = ME.user.name; pf.email.value = ME.user.email; $("#email-pw").hidden = true; };
    fillProfile();
    pf.email.addEventListener("input", () => ($("#email-pw").hidden = pf.email.value.trim().toLowerCase() === ME.user.email));
    pf.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(pf), body = { name: d.name };
      if (d.email.trim().toLowerCase() !== ME.user.email) Object.assign(body, { email: d.email, current_password: d.current_password });
      try {
        ME = await api("/me", { method: "PATCH", json: body });
        $("#acct-name").textContent = ME.user.name.split(" ")[0];
        fillProfile(); pf.current_password.value = "";
        say(pf, "נשמר", true);
      } catch (err) { say(pf, err.message); }
    });

    // --- password ---
    const pw = $("#password-form");
    pw.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { await api("/me/password", { json: formData(pw) }); pw.reset(); say(pw, "הסיסמה עודכנה", true); }
      catch (err) { say(pw, err.message); }
    });

    // --- subscription ---
    async function renderSub() {
      const u = ME.user, s = ME.school, body = $("#sub-body");
      if (u.role === "admin") { body.innerHTML = '<p class="muted">חשבון ניהול. <a href="admin.html">לאזור הניהול</a></p>'; return; }
      if (!s) {
        body.innerHTML = `<p>אין מנוי פעיל לחשבון זה.</p>
          <form id="join-form" class="inline"><label>הצטרפות עם קוד בית ספר<input name="code" dir="ltr" placeholder="MEIR-XXXXXXXX" required></label>
          <button class="btn">הצטרפות</button><span class="form-msg"></span></form>
          <p class="small">רוצים מנוי לבית הספר? <a href="access.html#plans">לרכישת מנוי</a></p>`;
        $("#join-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          try { ME = await api("/me/join", { json: formData(e.target) }); renderSub(); } catch (err) { say(e.target, err.message); }
        });
        return;
      }
      const head = `<p><b>${esc(s.name)}</b> · ${roles[u.role]} · בתוקף עד ${esc(s.expires)}${s.active ? "" : " · <b class='err'>פג תוקף</b>"}</p>`;
      if (u.role !== "coordinator") {
        body.innerHTML = head + `<button class="btn ghost" id="leave-btn">יציאה מהמנוי</button>`;
        $("#leave-btn").onclick = async () => {
          if (!confirm("לצאת מהמנוי של בית הספר? הגישה לחומרי המנוי תיפסק.")) return;
          ME = await api("/me/leave", { method: "POST" }); renderSub();
        };
        return;
      }
      const members = await api("/school/members");
      body.innerHTML = head + `
        <div class="seats-mock"><div class="seats-head"><strong>קוד לתלמידים: <code>${esc(s.code)}</code><br>קוד למורים: <code>${esc(s.teacher_code)}</code></strong>
          <span>${s.used} מתוך ${s.seats} מקומות בשימוש</span></div>
          <div class="meter"><span style="width:${Math.min(100, (s.used / s.seats) * 100)}%"></span></div>
          <p class="muted small">שלחו לתלמידים את קוד התלמידים, ואת קוד המורים רק למורים.
            <button class="linkish" id="new-codes-btn">הקוד דלף? יצירת קודים חדשים</button></p>
          <form id="seats-form" class="inline"><label>הוספת מקומות<input name="seats" type="number" min="1" value="5"></label><button class="btn">לתשלום</button><span class="form-msg"></span></form></div>
        <h3>משתמשים במנוי (${members.length})</h3>
        <table class="tbl"><thead><tr><th>שם</th><th>דוא״ל</th><th>תפקיד</th><th></th></tr></thead><tbody>
        ${members.map((m) => `<tr><td>${esc(m.name)}</td><td dir="ltr">${esc(m.email)}</td><td>${roles[m.role] || ""}</td>
          <td class="act">${m.id === u.id ? "" : `<button class="no" data-kick="${m.id}" data-name="${esc(m.name)}">הסרה</button>`}</td></tr>`).join("")}
        </tbody></table>
        <details class="cancel-sub"><summary>ביטול המנוי</summary>
          <form id="cancel-form" class="inline"><p class="muted small">הגישה של כל המשתמשים במנוי תיפסק מיד. לבקשת החזר לפי תנאי השימוש, פנו אלינו.</p>
          <label>סיסמה לאישור<input name="password" type="password" required dir="ltr" autocomplete="current-password"></label>
          <button class="btn danger">ביטול המנוי</button><span class="form-msg"></span></form></details>`;
      $("#seats-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try { await checkout({ kind: "seats", seats: +formData(e.target).seats }); } catch (err) { say(e.target, err.message); }
      });
      $("#new-codes-btn").onclick = async () => {
        if (!confirm("ליצור קודים חדשים? הקודים הישנים יפסיקו לעבוד. מי שכבר הצטרף נשאר.")) return;
        ME = await api("/school/codes", { method: "POST" }); renderSub();
      };
      $$("[data-kick]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm(`להסיר את ${b.dataset.name} מהמנוי? המקום יתפנה.`)) return;
        await api("/school/members/" + b.dataset.kick, { method: "DELETE" });
        ME = await api("/me"); renderSub();
      }));
      $("#cancel-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!confirm("לבטל את המנוי? כל המשתמשים יאבדו גישה מיד.")) return;
        try { ME = await api("/school/cancel", { json: formData(e.target) }); renderSub(); } catch (err) { say(e.target, err.message); }
      });
    }
    renderSub();

    // --- purchases ---
    const orders = await api("/me/purchases");
    const kindName = { digital: "גישה דיגיטלית", print: "חוברת מודפסת", subscription: "מנוי בית ספר", seats: "מקומות נוספים" };
    const status = { awaiting: "ממתין לאישור העברה", paid: "שולם", shipped: "נשלח" };
    const stat = (o) => o.status === "pending" ? `<a href="pay.html?order=${o.id}">תשלום מחולק: ${o.paid_parts}/${o.parts} שולמו</a>` : status[o.status] || "";
    $("#purchases-body").innerHTML = orders.length
      ? `<table class="tbl"><thead><tr><th>תאריך</th><th>מה</th><th>סכום</th><th>סטטוס</th><th></th></tr></thead><tbody>
        ${orders.map((o) => `<tr><td>${esc((o.created || "").slice(0, 10))}</td>
          <td>${kindName[o.kind]}${o.payload.title ? ": " + esc(o.payload.title) : ""}${o.payload.qty ? " × " + o.payload.qty : ""}${o.payload.seats ? ` · ${o.payload.seats} מקומות` : ""}</td>
          <td>${nis(o.amount)}${o.coupon ? ` <span class="muted small">(${esc(o.coupon)})</span>` : ""}</td>
          <td>${stat(o)}</td>
          <td>${o.payload.product_id && o.status !== "awaiting" ? `<a href="viewer.html?id=${o.payload.product_id}&project=1">הקרנה</a>` : ""}</td></tr>`).join("")}
        </tbody></table>`
      : '<p class="muted">אין עדיין רכישות. <a href="students.html">לחוברות</a></p>';

    // --- logout / delete ---
    $("#logout-btn").onclick = async () => { await api("/logout", { method: "POST" }); location.href = "index.html"; };
    $("#delete-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!confirm("למחוק את החשבון לצמיתות?")) return;
      try { await api("/me", { method: "DELETE", json: formData(e.target) }); location.href = "index.html"; }
      catch (err) { say(e.target, err.message); }
    });
  },

  async reset() {
    const form = $("#reset-form");
    const token = new URLSearchParams(location.search).get("t") || "";
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/reset", { json: { token, password: form.password.value } });
        location.href = "account.html";
      } catch (err) { say(form, err.message); }
    });
  },

  async pay() {
    const box = $("#pay-box");
    const qs = new URLSearchParams(location.search), id = qs.get("order");
    const bankRows = (b, ref) => {
      const row = (k, v) => (v ? `<div class="sum-row"><span>${k}</span><b dir="ltr">${esc(v)}</b></div>` : "");
      return `<div class="bank-box">${row("שם המוטב", b.bank_holder)}${row("בנק", b.bank_name)}${row("סניף", b.bank_branch)}${row("מספר חשבון", b.bank_account)}
        <div class="sum-row"><span>בהערה להעברה כתבו</span><b>${ref}</b></div></div>${b.bank_note ? `<p class="muted small">${esc(b.bank_note)}</p>` : ""}`;
    };
    if (qs.get("share")) {  // one part of a split payment: anyone with the link, no account needed
      const tok = qs.get("share");
      const show = (s) => {
        box.classList.add("checkout");
        const ref = `הזמנה ${s.order_id} חלק ${s.n}`;
        box.innerHTML = `<h2>חלק ${s.n} מתוך ${s.parts} בתשלום</h2>
          <p>${esc(s.owner)} מחלק/ת את התשלום על <b>${s.kind === "seats" ? s.payload.seats + " מקומות נוספים" : "מנוי שנתי: " + esc(s.payload.school_name)}</b>.</p>
          <div class="sum-row total"><span>החלק שלך</span><b>${nis(s.amount)}</b></div>
          ${s.status === "paid" ? '<p class="ok-msg">✓ החלק הזה שולם ואושר. תודה!</p>'
            : s.status === "awaiting" ? '<p class="ok-msg">✓ קיבלנו את ההודעה על ההעברה. נאשר כשהיא תגיע.</p>'
            : s.bank.bank_account ? `<h3>תשלום בהעברה בנקאית</h3>${bankRows(s.bank, ref)}
              <form id="share-form"><label>השם שלך (כדי שנזהה את ההעברה)<input name="payer" required minlength="2" maxlength="80"></label>
              <button class="btn">ביצעתי את ההעברה</button><p class="form-msg"></p></form>`
            : '<p class="err">התשלום עדיין לא זמין. נסו שוב מאוחר יותר.</p>'}`;
        $("#share-form")?.addEventListener("submit", async (e) => {
          e.preventDefault();
          try { show(await api(`/shares/${tok}/transferred`, { json: formData(e.target) })); } catch (err) { say(e.target, err.message); }
        });
      };
      try { show(await api("/shares/" + tok)); } catch (e) { box.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
      return;
    }
    if (!loggedIn()) return goLogin();
    let o;
    try { o = await api("/orders/" + id); } catch (e) { box.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
    const what = { print: `עותק מודפס + דיגיטלי: ${o.payload.title} × ${o.payload.qty}`,
      subscription: `מנוי שנתי: ${o.payload.school_name} · ${o.payload.seats} מקומות`, seats: `${o.payload.seats} מקומות נוספים` }[o.kind];
    const after = () => {
      if (o.status === "awaiting") {
        box.innerHTML = `<h2>תודה! קיבלנו את ההודעה על ההעברה</h2>
          <p>מספר הזמנה <b>${o.id}</b>. ${o.kind === "print"
            ? "כשההעברה תאושר, העותק הדיגיטלי ייפתח בחשבון שלכם והחוברות יישלחו אליכם."
            : "כשההעברה תאושר, המנוי ייפתח בחשבון שלכם."}</p>
          <a class="btn" href="account.html">להגדרות החשבון</a>`;
      } else if (o.kind === "print") location.href = "viewer.html?id=" + o.payload.product_id;
      else location.href = "account.html";
    };
    if (o.status !== "pending") return after();

    const b = o.bank || {};
    const canSplit = ["subscription", "seats"].includes(o.kind) && o.amount > 0;
    const stName = { pending: "ממתין", awaiting: "דווח, ממתין לאישור", paid: "שולם ✓" };
    const splitHtml = () => !canSplit ? "" : o.shares?.length
      ? `<div class="split"><h3>התשלום מחולק ל־${o.shares.length} משלמים</h3>
          <p class="muted small">שלחו לכל משלם את הקישור שלו. המנוי ייפתח כשכל החלקים ישולמו ויאושרו.</p>
          ${o.shares.map((s) => {
            const url = `${location.origin}/pay.html?share=${s.token}`;
            return `<div class="share-row"><span>חלק ${s.n} · <b>${nis(s.amount)}</b> · ${stName[s.status]}${s.payer ? " · " + esc(s.payer) : ""}</span>
              <span><button class="btn ghost small-btn" data-copy="${url}">העתקת קישור</button> <a href="${url}" target="_blank">פתיחה</a></span></div>`;
          }).join("")}
          ${o.shares.every((s) => s.status === "pending") ? '<button class="linkish" id="unsplit">ביטול החלוקה</button>' : ""}</div>`
      : `<form class="split coupon" id="split-form"><label>מתחלקים בתשלום? מספר משלמים
          <input name="parts" type="number" min="2" max="20" value="3"></label><button class="btn ghost small-btn">חלוקה</button><p class="form-msg"></p></form>`;
    function render() {
      box.classList.add("checkout");
      box.innerHTML = `<h2>סיכום הזמנה</h2>
        <div class="sum-row"><span>${esc(what)}</span><b>${nis(o.base)}</b></div>
        ${o.coupon ? `<div class="sum-row discount"><span>קופון <code>${esc(o.coupon)}</code> <button class="linkish" id="coupon-x">הסרה</button></span><b>−${nis(o.discount)}</b></div>` : ""}
        <div class="sum-row total"><span>לתשלום</span><b data-total>${nis(o.amount)}</b></div>
        ${o.coupon ? "" : `<form class="coupon" id="coupon-form">
          <input name="code" placeholder="קוד קופון" dir="ltr" autocomplete="off" required>
          <button class="btn ghost small-btn">החלה</button>
          <p class="form-msg"></p></form>`}
        <div class="pay-area">${o.amount === 0
          ? `<p>הקופון מכסה את כל הסכום. אין צורך בתשלום.</p><button class="btn" id="free-btn">אישור הזמנה</button>`
          : o.shares?.length ? splitHtml()
          : b.bank_account
            ? `${splitHtml()}<h3>תשלום בהעברה בנקאית</h3>
              ${bankRows(b, "הזמנה " + o.id)}
              <button class="btn" id="sent-btn">ביצעתי את ההעברה</button>
              <p class="muted small">אחרי שההעברה תתקבל ונאשר אותה, ${o.kind === "print" ? "העותק הדיגיטלי ייפתח בחשבון וההזמנה תישלח" : "המנוי ייפתח בחשבון"}.</p>`
            : `<p class="err">התשלום עדיין לא זמין. נסו שוב מאוחר יותר.</p>`}</div>`;
      $("#coupon-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try { o = { ...(await api(`/orders/${id}/coupon`, { json: { code: e.target.code.value } })), bank: o.bank, shares: [] }; render(); }
        catch (err) { say(e.target, err.message); }
      });
      $("#coupon-x")?.addEventListener("click", async () => {
        try { o = { ...(await api(`/orders/${id}/coupon`, { method: "DELETE" })), bank: o.bank, shares: [] }; render(); } catch (err) { alert(err.message); }
      });
      $("#free-btn")?.addEventListener("click", async () => { await api("/pay/free/" + id, { method: "POST" }); await loadMe(); o.status = "paid"; after(); });
      $("#split-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        try { o.shares = (await api(`/orders/${id}/split`, { json: { parts: +e.target.parts.value } })).shares; render(); }
        catch (err) { say(e.target, err.message); }
      });
      $("#unsplit")?.addEventListener("click", async () => { o.shares = (await api(`/orders/${id}/split`, { json: { parts: 1 } })).shares; render(); });
      $$("[data-copy]").forEach((x) => x.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(x.dataset.copy); x.textContent = "הועתק ✓"; } catch { prompt("העתיקו את הקישור:", x.dataset.copy); }
      }));
      $("#sent-btn")?.addEventListener("click", async (e) => {
        e.target.disabled = true;
        try { o = await api(`/orders/${id}/transferred`, { method: "POST" }); after(); }
        catch (err) { alert(err.message); e.target.disabled = false; }
      });
    }
    render();
  },
};

// ---------- boot ----------
(async () => {
  await loadMe();
  const name = document.body.dataset.page;
  try {
    if ($("[data-grid]")) await fillGrids();
    if ($("[data-seat-price]") && name !== "access") await loadSettings();
    await pages[name]?.();
  } catch (e) { console.error(e); }
  document.dispatchEvent(new Event("me-ready"));
})();
