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
Payment is by bank transfer: the admin enters the bank details (admin → סרטונים והגדרות), buyers report the transfer, and the admin confirms it in the overview, which opens the subscription or the digital copy. Printed copies include the digital copy.
Email (password reset): `ACS_CONNECTION_STRING`, `MAIL_FROM` (Azure Communication Services) and
`PUBLIC_URL` for links. Without them, emails are only logged.
`ADMIN_PASSWORD` is reapplied on every start: change it and restart to reset the admin password.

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

## Live (Azure)

https://meirs-materials.azurewebsites.net/

| Resource | Name | Tier |
|---|---|---|
| App Service (Linux, Python 3.12) | `meirs-materials` on the shared plan `kivun-prod-plan` (B1, Israel Central, with kivun and mezuula) | shared B1 |
| Storage account | `meirsmat15618` (North Europe) | Standard LRS, pay per use (cents) |
| Blob container `pages` | booklet page images, private | |
| Blob container `backups` | SQLite backup every 6 h (`app-latest.db`, `app-YYYY-MM-DD.db`) | |

SQLite lives on the app's persistent `/home/data`. Keep the app at one instance.
App settings: `DATA_DIR`, `AZURE_STORAGE_CONNECTION_STRING`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`,
`COOKIE_SECURE=1`, `SCM_DO_BUILD_DURING_DEPLOYMENT=true`.

Deploy:

```
zip -qr app.zip app site requirements.txt -x '*/__pycache__/*'
# zipdeploy runs the Oryx build (az webapp deploy skipped it and the app failed to start)
curl -H "Authorization: Bearer $(az account get-access-token --query accessToken -o tsv)" \
  --data-binary @app.zip 'https://meirs-materials.scm.azurewebsites.net/api/zipdeploy?isAsync=false'
```

Plan: B1 (~$13/month) with Always On, so the 6-hourly backup runs and custom domains work.
Email: `meir-acs` + `meir-email` (Azure-managed sender domain, pay per email) in the same group.
Legal pages (`terms.html`, `privacy.html`) are drafts: fill the [bracketed] details and have a lawyer review.
