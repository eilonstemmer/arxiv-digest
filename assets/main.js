// Minimal behaviour: mobile menu, mock forms, viewer paging. No real auth.
const btn = document.querySelector(".menu-btn");
const nav = document.getElementById("nav");
btn?.addEventListener("click", () => {
  const open = nav.classList.toggle("open");
  btn.setAttribute("aria-expanded", open);
});

// Mock submit: show a thank-you line, send nothing.
function mock(form) {
  form.querySelector(".sent")?.remove();
  form.insertAdjacentHTML("beforeend", '<p class="sent">תודה! (טיוטה: שום דבר לא נשלח)</p>');
  return false;
}

// Access form: show institution fields for class / school.
document.querySelectorAll('input[name="type"]').forEach((r) =>
  r.addEventListener("change", () =>
    r.form.classList.toggle("institution", r.value !== "personal")
  )
);

// Viewer: page counter only (real pages will come from a protected source).
document.querySelectorAll(".viewer").forEach((v) => {
  const total = +v.dataset.pages;
  const num = v.querySelector(".pg-num b");
  let p = 1;
  v.querySelectorAll(".pg").forEach((b) =>
    b.addEventListener("click", () => {
      p = Math.min(total, Math.max(1, p + +b.dataset.dir));
      num.textContent = p;
    })
  );
  v.addEventListener("contextmenu", (e) => e.preventDefault());
});

// Seat calculator (mock prices).
const seats = document.getElementById("seats");
const teachers = document.getElementById("teachers");
const total = document.getElementById("seat-total");
const calc = () => (total.textContent = (+seats.value || 0) + (+teachers.value || 0));
seats?.addEventListener("input", calc);
teachers?.addEventListener("input", calc);

// Filter pills: visual toggle only.
document.querySelectorAll(".pill").forEach((p) =>
  p.addEventListener("click", () => {
    document.querySelectorAll(".pill").forEach((x) => x.classList.remove("on"));
    p.classList.add("on");
  })
);

// Admin (mock): tabs, add product row, approve/reject, user search. Nothing is saved.
document.querySelectorAll(".tab").forEach((t) =>
  t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
    document.querySelectorAll(".tab-panel").forEach((p) => (p.hidden = p.id !== t.dataset.tab));
  })
);
document.getElementById("add-product")?.addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target.elements;
  const tr = document.createElement("tr");
  const cells = [f.title.value, f.type.value, f.grades.value || "-",
    f.free.checked || !+f.price.value ? "חינם" : "₪ " + f.price.value,
    +f.seat.value ? "₪ " + f.seat.value : "-"];
  cells.forEach((v) => tr.insertCell().textContent = v);
  tr.insertCell().innerHTML = f.pub.checked ? '<span class="st pub">מפורסם</span>' : '<span class="st draft">טיוטה</span>';
  tr.insertCell().outerHTML = '<td class="act"><button>עריכה</button></td>';
  document.getElementById("product-rows").prepend(tr);
  e.target.reset();
});
document.querySelectorAll(".act .ok, .act .no").forEach((b) =>
  b.addEventListener("click", () => {
    b.parentElement.innerHTML = b.classList.contains("ok") ? '<span class="st pub">אושר</span>' : '<span class="st draft">נדחה</span>';
  })
);
document.getElementById("user-search")?.addEventListener("input", (e) => {
  const q = e.target.value.trim();
  document.querySelectorAll("#user-rows tr").forEach((r) => (r.hidden = q && !r.textContent.includes(q)));
});
