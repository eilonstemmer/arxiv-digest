// Minimal behaviour. Demo only: no real auth, payments or storage.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// Mobile menu
const menuBtn = $(".menu-btn"), nav = $("#nav");
menuBtn?.addEventListener("click", () => menuBtn.setAttribute("aria-expanded", nav.classList.toggle("open")));

// Mock submit: show a line, send nothing.
function mock(form, msg = "תודה! (הדגמה: שום דבר לא נשלח)") {
  $(".sent", form)?.remove();
  form.insertAdjacentHTML("beforeend", `<p class="sent">${msg}</p>`);
  return false;
}

// Signup: hide institution + seats for a single booklet.
$$('input[name="type"]').forEach((r) =>
  r.addEventListener("change", () => r.form.classList.toggle("personal", r.value === "personal")));

// Subscription calculator: ₪100 per seat, minimum 3.
const seats = $("#seats");
seats?.addEventListener("input", () => {
  const n = Math.max(3, Math.floor(+seats.value || 0));
  $("#seat-total").textContent = "₪" + (n * 100).toLocaleString("en-US");
  $("#seat-note").textContent = `${n} מקומות × ₪100` + (+seats.value < 3 ? " (מינימום 3)" : "");
});

// Viewer: paging, projection (fullscreen), no right-click.
$$(".viewer").forEach((v) => {
  const total = +v.dataset.pages;
  let p = 1;
  $$(".pg", v).forEach((b) => b.addEventListener("click", () => {
    p = Math.min(total, Math.max(1, p + +b.dataset.dir));
    $(".pg-num b", v).textContent = p;
    const cur = $(".pg-cur", v);
    if (cur) cur.textContent = p;
  }));
  $(".project", v)?.addEventListener("click", () =>
    document.fullscreenElement ? document.exitFullscreen() : v.requestFullscreen());
  v.addEventListener("contextmenu", (e) => e.preventDefault());
});

// Filter pills: visual only.
$$(".pill").forEach((p) => p.addEventListener("click", () => {
  $$(".pill").forEach((x) => x.classList.toggle("on", x === p));
}));

// Admin: tabs
$$(".tab").forEach((t) => t.addEventListener("click", () => {
  $$(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $$(".tab-panel").forEach((p) => (p.hidden = p.id !== t.dataset.tab));
}));

// Admin: add product row (not saved)
$("#add-product")?.addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target.elements;
  const tr = document.createElement("tr");
  [f.title.value, f.type.value, f.grades.value || "-",
   +f.price.value ? "₪" + f.price.value : "במנוי",
   +f.printp.value ? "₪" + f.printp.value : "-"].forEach((v) => (tr.insertCell().textContent = v));
  tr.insertCell().innerHTML = f.pub.checked ? '<span class="st pub">מפורסם</span>' : '<span class="st draft">טיוטה</span>';
  tr.insertCell().outerHTML = '<td class="act"><button>עריכה</button></td>';
  $("#product-rows").prepend(tr);
  e.target.reset();
});

// Admin: mark print order shipped
$$(".act .ok").forEach((b) => b.addEventListener("click", () => {
  b.parentElement.innerHTML = '<span class="st pub">נשלח</span>';
}));

// Admin: user search
$("#user-search")?.addEventListener("input", (e) => {
  const q = e.target.value.trim();
  $$("#user-rows tr").forEach((r) => (r.hidden = q && !r.textContent.includes(q)));
});
