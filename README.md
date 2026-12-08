# חומרים מאירים · Meir's Materials ("Illuminating Materials")

First static draft of a Hebrew (RTL) site where Meir shares his illustrated
worksheets, books, parasha videos and teacher materials.
Plain HTML/CSS + a few lines of vanilla JS. No backend, no real login, no payments.

## Structure

```
index.html      Home
students.html   Student materials (in-site viewer placeholder)
parasha.html    Weekly parasha (video embed placeholder + list)
teachers.html   Teacher login + locked teacher materials
extras.html     Extras list
access.html     Plans (personal / class / per-seat school subscription), seat calculator, mock login + request
print.html      Printed materials note
contact.html    Contact form (mock)
admin.html      Admin mock: requests, products + prices + upload, users, schools/seats
assets/style.css
assets/main.js
```

Editable placeholder copy is marked with `<!-- עריכה: ... -->` comments.
Header and footer are repeated in each page; change them in all 8 files.

## Run locally

Open `index.html` in a browser, or:

```
python3 -m http.server 8000   # then http://localhost:8000
```

## Deploy to GitHub Pages

Settings → Pages → Source: "Deploy from a branch" → pick the branch and `/ (root)` → Save.
Note: Pages on a private repo needs a paid GitHub plan; otherwise make the repo public
(no materials are stored here, so that is safe) or use Netlify / Cloudflare Pages.

## Next steps

1. **Real authentication with per-seat licences**: personal accounts, plus class/school
   licences with a seat count and a join code (e.g. Supabase / Firebase Auth).
2. **Protected file viewing**: files live in private storage and are served page-by-page
   as images through short-lived signed URLs to logged-in users only. Never public links.
   Watermark each page with the viewer's name. (Note: anything shown on screen can still be
   screenshotted; the goal is to prevent easy sharing, not make it impossible.)
3. **Unlisted YouTube embeds** for the parasha page (swap the placeholder for an `iframe`).
4. **Real admin backend**: admin.html is UI only today. Needs an admin-only role, a database
   (products, prices, users, schools, seats) and protected file upload.
5. **Optional payments** (e.g. Stripe, or an Israeli provider such as Grow/Meshulam).
6. Real content, logo and illustrations from Meir.
