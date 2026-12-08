// Protected viewer. Pages arrive as watermarked images from /api/view (login + access checked
// on the server, never cached) and are drawn on a canvas. No file is ever linkable or downloadable.
// The measures below deter copying; no website can fully block screenshots or phone cameras,
// which is why every page carries the viewer's email in the watermark.
//
// Projection ("הקרנה בכיתה"): the page fills the whole screen on black. Next/previous by arrow keys,
// presentation clickers (PageDown/PageUp), space, or clicking either half of the screen.
// Works without the Fullscreen API too (iPad/iPhone): the viewer is pinned over the whole window.
document.addEventListener("me-ready", async () => {
  const params = new URLSearchParams(location.search);
  const id = +params.get("id");
  const viewer = $("#viewer"), stage = $("#v-stage"), canvas = $("#v-canvas"), ctx = canvas.getContext("2d");
  const locked = $("#v-locked"), shield = $("#v-shield"), start = $("#v-start");
  let n = 1, total = 0, bitmap = null;
  const cache = new Map(); // page -> Promise<ImageBitmap>, for instant page turns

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
  $("#v-project").hidden = false;
  $("#v-hint").hidden = false;

  function load(k) {
    if (!cache.has(k)) {
      cache.set(k, fetch(`/api/view/${id}/${k}`, { credentials: "same-origin", cache: "no-store" }).then(async (r) => {
        if (!r.ok) { cache.delete(k); throw r.status; }
        return createImageBitmap(await r.blob());
      }));
    }
    return cache.get(k);
  }

  function draw() {
    if (!bitmap) return;
    const box = stage.getBoundingClientRect();
    const scale = Math.min(box.width / bitmap.width, box.height / bitmap.height);
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(bitmap.width * scale * dpr);
    canvas.height = Math.round(bitmap.height * scale * dpr);
    canvas.style.width = Math.round(bitmap.width * scale) + "px";
    canvas.style.height = Math.round(bitmap.height * scale) + "px";
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  }

  async function show(k) {
    k = Math.min(total, Math.max(1, k));
    if (k === n && bitmap) return;
    try { bitmap = await load(k); } catch (status) {
      return status === 401
        ? lock(`<p>החיבור הסתיים (אולי נכנסתם ממכשיר אחר).</p><button class="btn" onclick="goLogin()">כניסה מחדש</button>`)
        : lock("<p>שגיאה בטעינת העמוד.</p>");
    }
    n = k;
    $("#v-n").textContent = n;
    viewer.classList.toggle("first", n === 1);
    viewer.classList.toggle("last", n === total);
    draw();
    if (n < total) load(n + 1).catch(() => {}); // preload the next page
  }
  const next = () => show(n + 1), prev = () => show(n - 1);

  // --- projection mode ---
  const projecting = () => viewer.classList.contains("projecting");
  let idle;
  function wake() { // show controls and cursor; hide them again after 2.5s of no movement
    viewer.classList.remove("idle");
    clearTimeout(idle);
    if (projecting()) idle = setTimeout(() => viewer.classList.add("idle"), 2500);
  }
  async function enterProjection() {
    start.hidden = true;
    viewer.classList.add("projecting");
    document.body.classList.add("no-scroll");
    try { await viewer.requestFullscreen?.(); } catch { /* not supported: the pinned layout still fills the window */ }
    wake();
    setTimeout(draw, 60);
  }
  function exitProjection() {
    viewer.classList.remove("projecting", "idle");
    document.body.classList.remove("no-scroll");
    if (document.fullscreenElement) document.exitFullscreen();
    setTimeout(draw, 60);
  }
  $("#v-project").addEventListener("click", enterProjection);
  $("#v-exit").addEventListener("click", exitProjection);
  start.querySelector("button").addEventListener("click", enterProjection);
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && projecting()) exitProjection(); // Esc in the browser
    setTimeout(draw, 60);
  });

  $$("[data-dir]", viewer).forEach((b) => b.addEventListener("click", (e) => { e.stopPropagation(); show(n + +b.dataset.dir); }));
  // Click anywhere on the page: left half = next, right half = previous (Hebrew reads right to left).
  stage.addEventListener("click", (e) => {
    if (!projecting() || !shield.hidden) return;
    const r = stage.getBoundingClientRect();
    e.clientX < r.left + r.width / 2 ? next() : prev();
  });
  viewer.addEventListener("mousemove", wake);
  document.addEventListener("keydown", (e) => {
    if (["ArrowLeft", "PageDown", "ArrowDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); next(); }
    else if (["ArrowRight", "PageUp", "ArrowUp", "Backspace"].includes(e.key)) { e.preventDefault(); prev(); }
    else if (e.key === "Home") show(1);
    else if (e.key === "End") show(total);
    else if (e.key === "Escape" && projecting()) exitProjection();
    else return;
    wake();
  });
  // Touch: swipe left = next, right = previous
  let x0 = null;
  stage.addEventListener("touchstart", (e) => (x0 = e.touches[0].clientX), { passive: true });
  stage.addEventListener("touchend", (e) => {
    if (x0 === null) return;
    const dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 50) dx < 0 ? next() : prev();
  });
  window.addEventListener("resize", draw);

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
  shield.addEventListener("click", (e) => { e.stopPropagation(); unhide(); });

  await show(1);
  // Opened from a card's "הקרנה בכיתה" button: fullscreen needs one click, so offer a big start button.
  if (params.get("project") === "1") start.hidden = false;
});
