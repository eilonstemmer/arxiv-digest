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
