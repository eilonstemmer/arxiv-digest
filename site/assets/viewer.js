// Protected viewer. Pages arrive as watermarked images from /api/view (login + access checked
// on the server, never cached) and are drawn on a canvas. No file is ever linkable or downloadable.
// The measures below deter copying; no website can fully block screenshots or phone cameras,
// which is why every page carries the viewer's email in the watermark.
document.addEventListener("me-ready", async () => {
  const id = +new URLSearchParams(location.search).get("id");
  const viewer = $("#viewer"), canvas = $("#v-canvas"), ctx = canvas.getContext("2d");
  const locked = $("#v-locked"), shield = $("#v-shield");
  let n = 1, total = 0, bitmap = null;

  const lock = (html) => { locked.innerHTML = html; locked.hidden = false; canvas.hidden = true; };
  let p;
  try { p = await api("/products/" + id); } catch { return lock("<p>החוברת לא נמצאה.</p>"); }
  $("#v-title").textContent = `${p.title} ${p.subtitle}`.trim();
  document.title = $("#v-title").textContent + " · חומרים מאירים";
  total = p.pages;
  $("#v-total").textContent = total;
  if (!loggedIn()) return lock(`<p>יש להתחבר כדי לצפות.</p><button class="btn" onclick="goLogin()">כניסה</button>`);
  if (!p.access) {
    return lock(`<p>אין לך עדיין גישה לחוברת זו.</p>
      ${p.price > 0 ? `<button class="btn" id="buy-now">קבלת גישה ${nis(p.price)}</button>` : ""}
      <a class="btn ghost" href="access.html#plans">מנוי בית ספר</a>`), $("#buy-now")?.addEventListener("click", () => checkout({ kind: "digital", product_id: id }));
  }
  $(".project").hidden = false;

  function draw() {
    if (!bitmap) return;
    const box = $("#v-stage").getBoundingClientRect();
    const scale = Math.min(box.width / bitmap.width, box.height / bitmap.height);
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(bitmap.width * scale * dpr);
    canvas.height = Math.round(bitmap.height * scale * dpr);
    canvas.style.width = Math.round(bitmap.width * scale) + "px";
    canvas.style.height = Math.round(bitmap.height * scale) + "px";
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  }

  async function show(k) {
    n = Math.min(total, Math.max(1, k));
    $("#v-n").textContent = n;
    const r = await fetch(`/api/view/${id}/${n}`, { credentials: "same-origin", cache: "no-store" });
    if (r.status === 401) return lock(`<p>החיבור הסתיים (אולי נכנסתם ממכשיר אחר).</p><button class="btn" onclick="goLogin()">כניסה מחדש</button>`);
    if (!r.ok) return lock("<p>שגיאה בטעינת העמוד.</p>");
    bitmap?.close?.();
    bitmap = await createImageBitmap(await r.blob());
    draw();
  }

  $$(".pg", viewer).forEach((b) => b.addEventListener("click", () => show(n + +b.dataset.dir)));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") show(n + 1);
    if (e.key === "ArrowRight") show(n - 1);
  });
  window.addEventListener("resize", draw);
  document.addEventListener("fullscreenchange", () => setTimeout(draw, 50));
  $(".project").addEventListener("click", () =>
    document.fullscreenElement ? document.exitFullscreen() : viewer.requestFullscreen());

  // --- deterrents ---
  const hide = () => (shield.hidden = false);
  const unhide = () => (shield.hidden = true);
  ["contextmenu", "dragstart", "copy", "cut", "selectstart"].forEach((ev) =>
    viewer.addEventListener(ev, (e) => e.preventDefault()));
  document.addEventListener("keydown", (e) => {
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && ["s", "p", "c", "u"].includes(k)) e.preventDefault();
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && ["i", "j", "c", "s", "3", "4", "5"].includes(k)) { e.preventDefault(); hide(); }
    if (e.key === "PrintScreen" || (e.metaKey && e.shiftKey)) hide();
  });
  document.addEventListener("keyup", (e) => {
    if (e.key === "PrintScreen") { navigator.clipboard?.writeText("").catch(() => {}); hide(); }
  });
  // Screenshot tools (Snipping Tool, macOS capture UI) take focus: blank the page while unfocused.
  window.addEventListener("blur", hide);
  document.addEventListener("visibilitychange", () => document.hidden && hide());
  window.addEventListener("focus", () => setTimeout(unhide, 300));
  shield.addEventListener("click", unhide);

  await show(1);
});
