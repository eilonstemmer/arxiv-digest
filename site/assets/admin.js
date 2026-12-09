// Admin area. All data from /api/admin/* (server checks the admin role on every call).
document.addEventListener("me-ready", async () => {
  const loginForm = $("#admin-login"), appEl = $("#admin-app");
  if (ME.user?.role !== "admin") {
    loginForm.hidden = false;
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const me = await api("/login", { json: formData(loginForm) });
        if (me.user.role !== "admin") return say(loginForm, "לחשבון זה אין הרשאת ניהול");
        location.reload();
      } catch (err) { say(loginForm, err.message); }
    });
    return;
  }
  appEl.hidden = false;

  const kindName = { booklet: "חוברת", teacher: "למורה", extra: "תוספת" };
  const orderName = { digital: "גישה דיגיטלית", print: "מודפס + דיגיטלי", subscription: "מנוי", seats: "מקומות נוספים" };
  const roleName = { admin: "מנהל", coordinator: "רכז", teacher: "מורה", student: "תלמיד", member: "אישי" };
  const date = (s) => (s || "").slice(0, 10);
  const table = (head, rows) => `<table class="tbl"><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("") || `<tr><td colspan="${head.length}" class="muted">אין נתונים</td></tr>`}</tbody></table>`;
  const what = (o) => o.kind === "subscription" ? `${o.payload.school_name} · ${o.payload.seats} מקומות`
    : o.kind === "seats" ? `${o.payload.seats} מקומות` : `${o.payload.title || ""}${o.payload.qty ? " × " + o.payload.qty : ""}`;

  // Every change asks "are you sure?" first; on cancel the input goes back to its saved value.
  const sure = (msg) => confirm("בטוחים?\n" + msg);
  const revert = (inp) => { if (inp.type === "checkbox") inp.checked = inp.defaultChecked; else inp.value = inp.defaultValue; };
  const keep = (inp) => { if (inp.type === "checkbox") inp.defaultChecked = inp.checked; else inp.defaultValue = inp.value; };
  const shown = (inp) => inp.type === "checkbox" ? (inp.checked ? "כן" : "לא") : inp.value === "" ? "ללא" : inp.value;
  const fieldName = { print_price: "מחיר מודפס", in_sub: "כלול במנוי", published: "מפורסם", seats: "מספר מקומות", expires: "תוקף" };
  const rowName = (el) => { const tr = el.closest("tr"); return (tr.querySelector("a") || tr.children[0]).textContent.trim(); };
  async function saveField(inp, url, value) {
    const was = inp.type === "checkbox" ? (inp.defaultChecked ? "כן" : "לא") : inp.defaultValue || "ללא";
    if (!sure(`לשנות ${fieldName[inp.dataset.f] || ""} של "${rowName(inp)}"\nמ־${was} ל־${shown(inp)}?`)) return revert(inp);
    try {
      await api(url, { method: "PATCH", json: { [inp.dataset.f]: value } });
      keep(inp);
      inp.classList.add("saved"); setTimeout(() => inp.classList.remove("saved"), 800);
    } catch (err) { alert(err.message); revert(inp); }
  }

  const tabs = {
    async overview() {
      const [d, os, sh] = await Promise.all([api("/admin/overview"), api("/admin/orders"), api("/admin/shares")]);
      const wait = os.filter((o) => o.status === "awaiting").concat(sh.map((s) => ({ ...s, share: s.id, id: s.order_id,
        name: `${s.payer} (עבור ${s.name})`, part: ` · חלק ${s.n}/${s.parts}` })));
      const waitHtml = wait.length ? `<div class="panel awaiting"><h2>העברות בנקאיות לאישור (${wait.length})</h2>
        <p class="muted small">בדקו בחשבון הבנק שההעברה עם "הזמנה N" התקבלה, ואז אשרו. אישור פותח את המנוי / העותק הדיגיטלי מיד.</p>` +
        table(["הזמנה", "תאריך", "לקוח", "סוג", "פרטים", "סכום", ""], wait.map((o) =>
          `<tr><td><b>${o.id}</b>${o.part || ""}</td><td>${date(o.created)}</td><td>${esc(o.name)}<br><small dir="ltr">${esc(o.email)}</small></td><td>${orderName[o.kind]}</td><td>${esc(what(o))}</td><td><b>${nis(o.amount)}</b></td>
          <td class="act"><button class="ok" data-confirm="${o.id}" data-share="${o.share || ""}" data-sum="${o.amount}" data-who="${esc(o.name)}">ההעברה התקבלה</button>
          <button class="no" data-reject="${o.id}" data-share="${o.share || ""}" data-who="${esc(o.name)}">לא התקבלה</button></td></tr>`)) + "</div>" : "";
      $("#overview").innerHTML = waitHtml + `<div class="stats">
        <div class="stat"><span>הכנסות החודש</span><b>${nis(d.revenue_month)}</b></div>
        <div class="stat"><span>משתמשים</span><b>${d.users}</b></div>
        <div class="stat"><span>מנויים פעילים</span><b>${d.schools}</b></div>
        <div class="stat"><span>הזמנות הדפסה לטיפול</span><b class="hot">${d.print_open}</b></div></div>
        <h2>רכישות אחרונות</h2>` + table(["תאריך", "לקוח", "סוג", "פרטים", "סכום"], d.recent.map((o) =>
        `<tr><td>${date(o.created)}</td><td>${esc(o.name)}</td><td>${orderName[o.kind]}</td><td>${esc(what(o))}</td><td>${nis(o.amount)}</td></tr>`));
      $$("[data-confirm]").forEach((b) => b.addEventListener("click", async () => {
        if (!sure(`לאשר שהתקבלה העברה של ${nis(+b.dataset.sum)} מ־${b.dataset.who} (הזמנה ${b.dataset.confirm})?\nהמנוי / העותק הדיגיטלי ייפתח מיד.`)) return;
        await api(b.dataset.share ? `/admin/shares/${b.dataset.share}/confirm` : `/admin/orders/${b.dataset.confirm}/confirm`, { method: "POST" });
        tabs.overview();
      }));
      $$("[data-reject]").forEach((b) => b.addEventListener("click", async () => {
        if (!sure(`לסמן שההעברה של ${b.dataset.who} (הזמנה ${b.dataset.reject}) לא התקבלה?\nההזמנה תחזור ללא שולמה.`)) return;
        await api(b.dataset.share ? `/admin/shares/${b.dataset.share}/reject` : `/admin/orders/${b.dataset.reject}/reject`, { method: "POST" });
        tabs.overview();
      }));
    },

    async products() {
      const ps = await api("/admin/products");
      $("#product-table").innerHTML = `<div class="bulk" id="bulk" hidden>
          <b>נבחרו <span id="bulk-n">0</span></b>
          <select id="bulk-action">
            <option value="">בחרו פעולה…</option>
            <option value="publish">פרסום באתר</option>
            <option value="unpublish">הסתרה מהאתר</option>
            <option value="sub_on">הכללה במנוי</option>
            <option value="sub_off">הוצאה מהמנוי</option>
            <option value="print_price">קביעת מחיר מודפס</option>
            <option value="no_print">ביטול גרסה מודפסת</option>
            <option value="delete">מחיקה</option>
          </select>
          <input id="bulk-value" class="mini" type="number" min="0" placeholder="₪" hidden>
          <button class="btn small-btn" id="bulk-apply">החלה</button>
          <button class="linkish" id="bulk-clear">ניקוי בחירה</button>
        </div>` +
        table(['<input type="checkbox" id="sel-all" aria-label="בחירת הכל">', "שם", "סוג", "כיתות", "עמודים", "מחיר מודפס ₪", "במנוי", "מפורסם", "קובץ", ""], ps.map((p) =>
        `<tr data-id="${p.id}"><td><input type="checkbox" class="sel" value="${p.id}" aria-label="בחירה"></td><td><a href="viewer.html?id=${p.id}">${esc(p.title)} ${esc(p.subtitle)}</a></td><td>${kindName[p.kind] || p.kind}</td><td>${esc(p.grades)}</td><td>${p.pages}</td>
        <td><input class="mini" data-f="print_price" type="number" min="0" value="${p.print_price ?? ""}" placeholder="אין"></td>
        <td><input type="checkbox" data-f="in_sub" ${p.in_sub ? "checked" : ""}></td>
        <td><input type="checkbox" data-f="published" ${p.published ? "checked" : ""}></td>
        <td><label class="file-btn">החלפת קובץ<input type="file" class="mini-file" accept=".pdf,image/*"></label></td>
        <td class="act"><button class="no" data-remove="${p.id}" data-buyers="${p.buyers}" data-name="${esc(p.title)} ${esc(p.subtitle)}">מחיקה</button></td></tr>`));
      // --- bulk selection ---
      const picked = () => $$("#product-table .sel:checked").map((c) => +c.value);
      const sync = () => {
        const n = picked().length, all = $$("#product-table .sel");
        $("#bulk").hidden = !n;
        $("#bulk-n").textContent = n;
        $("#sel-all").checked = n > 0 && n === all.length;
        $("#sel-all").indeterminate = n > 0 && n < all.length;
        all.forEach((c) => c.closest("tr").classList.toggle("picked", c.checked));
      };
      $("#sel-all").addEventListener("change", (e) => { $$("#product-table .sel").forEach((c) => (c.checked = e.target.checked)); sync(); });
      $$("#product-table .sel").forEach((c) => c.addEventListener("change", sync));
      $("#bulk-clear").addEventListener("click", () => { $$("#product-table .sel").forEach((c) => (c.checked = false)); sync(); });
      $("#bulk-action").addEventListener("change", (e) => {
        const needsValue = ["price", "print_price"].includes(e.target.value);
        $("#bulk-value").hidden = !needsValue;
        if (needsValue) $("#bulk-value").focus();
      });
      $("#bulk-apply").addEventListener("click", async () => {
        const ids = picked(), action = $("#bulk-action").value, val = $("#bulk-value").value;
        if (!action) return alert("בחרו פעולה");
        const changes = { publish: { published: 1 }, unpublish: { published: 0 }, sub_on: { in_sub: 1 }, sub_off: { in_sub: 0 },
          no_print: { print_price: null }, price: { price: +val }, print_price: { print_price: +val } }[action];
        if (["price", "print_price"].includes(action) && (val === "" || +val < 0)) return alert("הזינו מחיר");
        if (action === "delete") {
          const buyers = ps.filter((p) => ids.includes(p.id)).reduce((s, p) => s + p.buyers, 0);
          if (!confirm(`למחוק ${ids.length} מוצרים לצמיתות?\n` + (buyers ? `${buyers} רכישות יאבדו גישה. כדי רק להסתיר, בחרו "הסתרה מהאתר".` : "לא ניתן לשחזר."))) return;
        } else {
          const label = $("#bulk-action").selectedOptions[0].textContent;
          const price = ["price", "print_price"].includes(action) ? ` ל־₪${val}` : "";
          if (!sure(`${label}${price} עבור ${ids.length} מוצרים?`)) return;
        }
        $("#bulk-apply").disabled = true;
        for (const id of ids) {
          if (action === "delete") await api("/admin/products/" + id, { method: "DELETE" });
          else await api("/admin/products/" + id, { method: "PATCH", json: changes });
        }
        tabs.products();
      });

      $$("#product-table [data-remove]").forEach((b) => b.addEventListener("click", async () => {
        const buyers = +b.dataset.buyers;
        const msg = `למחוק את "${b.dataset.name}" לצמיתות?\n` +
          (buyers ? `${buyers} לקוחות קנו אותו ויאבדו גישה אליו.\nכדי רק להסתיר מהאתר, בטלו את הסימון "מפורסם".` : "לא ניתן לשחזר.");
        if (!confirm(msg)) return;
        await api("/admin/products/" + b.dataset.remove, { method: "DELETE" });
        tabs.products();
      }));
      $$("#product-table [data-f]").forEach((inp) => inp.addEventListener("change", () => {
        const v = inp.type === "checkbox" ? (inp.checked ? 1 : 0) : inp.value === "" ? null : +inp.value;
        saveField(inp, "/admin/products/" + inp.closest("tr").dataset.id, v);
      }));
      $$("#product-table .mini-file").forEach((inp) => inp.addEventListener("change", async () => {
        if (!sure(`להחליף את הקובץ של "${rowName(inp)}" ב־${inp.files[0].name}?`)) { inp.value = ""; return; }
        const fd = new FormData();
        fd.append("file", inp.files[0]);
        await api(`/admin/products/${inp.closest("tr").dataset.id}/file`, { method: "POST", body: fd });
        tabs.products();
      }));
    },

    async print() {
      const os = await api("/admin/orders?kind=print");
      $("#print").innerHTML = `<p class="muted">הזמנות ששולמו. שולחים ידנית מול הספק ומסמנים "נשלח".</p>` +
        table(["תאריך", "חוברת", "כמות", "שם", "טלפון", "כתובת", "סכום", "סטטוס"], os.map((o) => {
          const s = o.payload.shipping;
          return `<tr><td>${date(o.created)}</td><td>${esc(o.payload.title)}</td><td>${o.payload.qty}</td><td>${esc(s.name)}</td>
          <td dir="ltr">${esc(s.phone)}</td><td>${esc(s.address)}, ${esc(s.city)}</td><td>${nis(o.amount)}</td>
          <td class="act">${o.status === "shipped" ? '<span class="st pub">נשלח</span>' : `<button class="ok" data-ship="${o.id}">סימון כנשלח</button>`}</td></tr>`;
        }));
      $$("[data-ship]").forEach((b) => b.addEventListener("click", async () => {
        if (!sure(`לסמן את ההזמנה של ${b.closest("tr").children[3].textContent} כנשלחה?`)) return;
        await api("/admin/orders/" + b.dataset.ship, { method: "PATCH", json: { status: "shipped" } });
        tabs.print();
      }));
    },

    async users() {
      const us = await api("/admin/users");
      $("#users").innerHTML = `<input class="search" id="user-search" placeholder="חיפוש לפי שם, דוא״ל או מוסד…">` +
        table(["שם", "דוא״ל", "תפקיד", "מוסד", "נרשם", ""], us.map((u) =>
          `<tr><td>${esc(u.name)}</td><td dir="ltr">${esc(u.email)}</td><td>${roleName[u.role]}</td><td>${esc(u.school || "-")}</td><td>${date(u.created)}</td>
          <td class="act">${u.role === "admin" ? "" : `<button data-user="${u.id}" data-active="${u.active ? 0 : 1}">${u.active ? "השהיה" : "הפעלה"}</button>
            <button class="no" data-user-del="${u.id}" data-name="${esc(u.name)}" data-email="${esc(u.email)}">מחיקה</button>`}</td></tr>`));
      $$("[data-user-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm(`למחוק לצמיתות את ${b.dataset.name} (${b.dataset.email})?\nכולל הרכישות וההזמנות שלו. לא ניתן לשחזר.`)) return;
        try { await api("/admin/users/" + b.dataset.userDel, { method: "DELETE" }); } catch (err) { alert(err.message); }
        tabs.users();
      }));
      $("#user-search").addEventListener("input", (e) => {
        const q = e.target.value.trim().toLowerCase();
        $$("#users tbody tr").forEach((r) => (r.hidden = q && !r.textContent.toLowerCase().includes(q)));
      });
      $$("[data-user]").forEach((b) => b.addEventListener("click", async () => {
        if (!sure(`${b.textContent.trim()} של ${b.closest("tr").children[0].textContent}?`)) return;
        await api("/admin/users/" + b.dataset.user, { method: "PATCH", json: { active: +b.dataset.active } });
        tabs.users();
      }));
    },

    async schools() {
      const ss = await api("/admin/schools");
      $("#schools").innerHTML = table(["מוסד", "קוד", "בשימוש", "מקומות", "תוקף עד", ""], ss.map((s) =>
        `<tr data-id="${s.id}"><td>${esc(s.name)}</td><td><code>${esc(s.code)}</code><br><code>${esc(s.teacher_code || "")}</code></td><td>${s.used}</td>
        <td><input class="mini" data-f="seats" type="number" min="0" value="${s.seats}"></td>
        <td><input class="mini" data-f="expires" type="date" value="${s.expires}"></td>
        <td class="act"><button class="no" data-school-del="${s.id}" data-name="${esc(s.name)}" data-used="${s.used}">מחיקה</button></td></tr>`));
      $$("#schools [data-f]").forEach((inp) => inp.addEventListener("change", () =>
        saveField(inp, "/admin/schools/" + inp.closest("tr").dataset.id, inp.dataset.f === "seats" ? +inp.value : inp.value)));
      $$("[data-school-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm(`למחוק את המנוי של "${b.dataset.name}"?\n${b.dataset.used} משתמשים יאבדו את הגישה של המנוי (החשבונות שלהם נשארים).`)) return;
        await api("/admin/schools/" + b.dataset.schoolDel, { method: "DELETE" });
        tabs.schools();
      }));
    },

    async coupons() {
      const cs = await api("/admin/coupons");
      const appliesName = { all: "הכל", digital: "דיגיטלי", print: "מודפס", subscription: "מנוי" };
      $("#coupon-table").innerHTML = table(["קוד", "הנחה", "תקף עבור", "שימושים", "בתוקף עד", "הערה", "פעיל", ""], cs.map((c) =>
        `<tr><td dir="ltr"><code>${esc(c.code)}</code></td><td>${c.kind === "percent" ? c.value + "%" : nis(c.value)}</td>
        <td>${appliesName[c.applies]}</td><td>${c.used}${c.max_uses ? " מתוך " + c.max_uses : ""}</td><td>${c.expires || "-"}</td><td>${esc(c.note)}</td>
        <td><input type="checkbox" data-coupon="${c.id}" ${c.active ? "checked" : ""}></td>
        <td class="act"><button class="no" data-coupon-del="${c.id}">מחיקה</button></td></tr>`));
      $$("[data-coupon]").forEach((b) => b.addEventListener("change", async () => {
        const code = b.closest("tr").querySelector("code").textContent;
        if (!sure(`${b.checked ? "להפעיל" : "להשבית"} את הקופון ${code}?`)) return revert(b);
        await api("/admin/coupons/" + b.dataset.coupon, { method: "PATCH", json: { active: b.checked } });
        keep(b);
      }));
      $$("[data-coupon-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("למחוק את הקופון?")) return;
        await api("/admin/coupons/" + b.dataset.couponDel, { method: "DELETE" });
        tabs.coupons();
      }));
    },

    async videos() {
      const [vs, st] = await Promise.all([api("/admin/videos"), api("/admin/settings")]);
      const sf = $("#settings-form");
      for (const k of ["seat_price", "min_seats", "bank_holder", "bank_name", "bank_branch", "bank_account", "bank_note"]) sf[k].value = st[k];
      $("#video-table").innerHTML = table(["שם", "YouTube", "דקות", ""], vs.map((v) =>
        `<tr><td>${esc(v.title)}</td><td dir="ltr">${esc(v.youtube_id)}</td><td>${v.minutes}</td><td class="act"><button class="no" data-del="${v.id}">מחיקה</button></td></tr>`));
      $$("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("למחוק את הסרטון?")) return;
        await api("/admin/videos/" + b.dataset.del, { method: "DELETE" });
        tabs.videos();
      }));
    },
  };

  $("#add-product").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target, fd = new FormData(f);
    fd.set("in_sub", f.in_sub.checked); fd.set("published", f.published.checked);
    if (!sure(`להוסיף את "${f.title.value} ${f.subtitle.value}" ${f.print_price.value ? ` במחיר מודפס ₪${f.print_price.value}` : ""}${f.published.checked ? " ולפרסם באתר" : ""}?`)) return;
    say(f, "מעלה ומעבד את הקובץ…", true);
    try {
      await api("/admin/products", { method: "POST", body: fd });
      f.reset(); say(f, "נוסף בהצלחה", true); tabs.products();
    } catch (err) { say(f, err.message); }
  });
  $("#coupon-gen").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target, d = formData(f);
    const body = { kind: d.kind, value: +d.value, applies: d.applies, count: +d.count || 1,
      max_uses: d.max_uses ? +d.max_uses : null, expires: d.expires || null, prefix: d.prefix, note: d.note };
    if (d.code) body.code = d.code;
    const off = d.kind === "percent" ? d.value + "%" : "₪" + d.value;
    if (!sure(d.code ? `ליצור את הקופון ${d.code.toUpperCase()} (${off} הנחה)?` : `ליצור ${body.count} קופונים של ${off} הנחה?`)) return;
    try {
      const r = await api("/admin/coupons", { json: body });
      const out = $("#new-codes");
      out.value = r.codes.join("\n"); out.hidden = false; out.select();
      say(f, `נוצרו ${r.codes.length} קודים. אפשר להעתיק מהתיבה.`, true);
      tabs.coupons();
    } catch (err) { say(f, err.message); }
  });
  $("#add-video").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!sure(`להוסיף את הסרטון "${e.target.title.value}"?`)) return;
    await api("/admin/videos", { json: formData(e.target) });
    e.target.reset(); tabs.videos();
  });
  $("#settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = formData(e.target);
    if (!sure(`לעדכן את ההגדרות?\nמחיר למורה ₪${d.seat_price}, מינימום ${d.min_seats} מקומות\nחשבון: ${d.bank_holder} · ${d.bank_name} · סניף ${d.bank_branch} · ${d.bank_account}`)) return;
    await api("/admin/settings", { method: "PUT", json: { ...d, seat_price: +d.seat_price, min_seats: +d.min_seats } });
    e.target.querySelector("button").textContent = "נשמר ✓";
  });

  $$(".tab").forEach((t) => t.addEventListener("click", () => {
    $$(".tab").forEach((x) => x.classList.toggle("on", x === t));
    $$(".tab-panel").forEach((p) => (p.hidden = p.id !== t.dataset.tab));
    tabs[t.dataset.tab]();
  }));
  tabs.overview();
});
