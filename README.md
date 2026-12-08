# חומרים מאירים · Meir's Materials ("Illuminating Materials")

First static draft of a Hebrew (RTL) site where Meir shares his illustrated
worksheets, books, parasha videos and teacher materials.
Plain HTML/CSS + a few lines of vanilla JS. No backend, no real login, no payments.

## Structure

```
site/            Static front end (HTML/CSS/vanilla JS), served by the backend
  viewer.html    Protected booklet viewer (canvas, watermarked pages)
  pay.html       Checkout page (demo payments until a provider is connected)
  admin.html     Admin area (products, prices, uploads, print orders, users, schools, videos)
app/main.py      FastAPI backend: auth, catalogue, access rules, checkout, admin API
app/render.py    PDF -> page images; per-viewer watermark
app/seed.py      Demo content on first start + admin account from env
app/seed_pages/  Demo page images
tools/build_pages.py  Regenerates site/*.html (shared header/footer)
tests/           Backend tests (pytest)
```

## Run locally

```
pip install -r requirements.txt
ADMIN_EMAIL=you@example.com ADMIN_PASSWORD=change-me uvicorn app.main:app --reload
# open http://localhost:8000
```

Env: `DATA_DIR` (database + page images, default ./data), `ADMIN_EMAIL`/`ADMIN_PASSWORD`
(admin account; public signup can never become admin), `COOKIE_SECURE=1` behind HTTPS,
`PAYMENTS=fake` (only mode until a payment provider is chosen).

Tests: `pip install pytest httpx && pytest tests`

## Content protection

- Uploaded PDFs are turned into page images; the PDF itself is never served.
- Pages are served one at a time, only to logged-in users with access, never cached, and
  watermarked with the viewer's email, school code and date.
- Drawn on a canvas; right-click, drag, select, copy, save and print shortcuts are blocked;
  print shows a notice; the page blanks when the window loses focus (screenshot tools).
- One active session per account (a new login signs out the other device).
- Limit: no website can fully block screenshots or a phone camera. The watermark makes any
  leak traceable to the account.

## Business rules (agreed)

- Buying a booklet or subscribing gives in-site viewing and classroom projection (fullscreen).
- School/class subscription: ₪100 per seat per year, minimum 3 seats.
- No manual approval: access opens automatically after payment.
- Teachers get access only through their school's subscription; logins are capped at the seats bought.
- Printed booklets: customer fills details and pays; the order is fulfilled manually with the supplier.
- All current content is demo content.

## Live demo (Azure)

Hosted as an Azure Storage static website:
https://meirsmat15618.z16.web.core.windows.net/

Resource group `meirs-materials-rg`, storage account `meirsmat15618` (North Europe).
To redeploy after changes:

```
az storage blob upload-batch --account-name meirsmat15618 --auth-mode key \
  -d '$web' -s . --pattern '*.html' --overwrite
az storage blob upload-batch --account-name meirsmat15618 --auth-mode key \
  -d '$web' -s . --pattern 'assets/*' --overwrite
```
