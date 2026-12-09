"""Generates the static pages in site/ (run: python3 tools/build_pages.py site) so header/footer stay identical. Output: plain HTML."""
import pathlib, sys

OUT = pathlib.Path(sys.argv[1])

LOGO = """<svg class="logo-mark" viewBox="0 0 48 48" aria-hidden="true"><g stroke="#f6c453" stroke-width="3" stroke-linecap="round"><line x1="24" y1="3" x2="24" y2="9"/><line x1="10" y1="9" x2="14" y2="13"/><line x1="38" y1="9" x2="34" y2="13"/><line x1="3" y1="21" x2="9" y2="21"/><line x1="45" y1="21" x2="39" y2="21"/></g><path d="M14 27a10 10 0 0 1 20 0z" fill="#f6c453"/><path d="M3 30c7-3 15-3 21 2c6-5 14-5 21-2v13c-7-3-15-3-21 2c-6-5-14-5-21-2z" fill="currentColor"/><path d="M24 32v13" stroke="#2a3d57" stroke-width="2"/></svg>"""

NAV = [
    ("students.html", "חומרים", "לתלמידים"),
    ("parasha.html", "פרשת", "השבוע"),
    ("teachers.html", "אזור", "מורים"),
    ("extras.html", "תוספות", "ומשחקים"),
    ("print.html", "חוברות", "מודפסות"),
    ("access.html", "מנוי", "לבתי ספר"),
]

def page(file, title, body, scripts=()):
    links = "\n".join(
        f'        <a href="{h}"{" aria-current=\"page\"" if h == file else ""}><small>{a}</small>{b}</a>'
        for h, a, b in NAV
    )
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · חומרים מאירים</title>
  <link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body data-page="{file.removesuffix('.html')}">
  <!-- עריכה: הודעה עליונה -->
  <a class="announce" href="access.html">מנוי לבתי ספר: ₪100 למורה לשנה · גישה מיידית · <u>להצטרפות</u> ‹‹</a>

  <header class="topbar">
    <div class="wrap bar">
      <a class="logo" href="index.html">{LOGO}חומרים מאירים</a>
      <div class="utils">
        <a href="parasha.html"><span class="ui-ic">▷</span><span class="ui-tx">YouTube</span></a>
        <a class="teacher-login" id="acct-link" href="access.html#account"><span class="ui-ic">👤</span><span id="acct-name">כניסה</span></a>
        <button class="menu-btn" aria-expanded="false" aria-controls="nav" aria-label="תפריט">☰</button>
      </div>
    </div>
  </header>

  <nav id="nav" class="mainnav">
    <div class="wrap navrow">
{links}
      <a class="search-btn" href="students.html" aria-label="חיפוש">⌕</a>
    </div>
  </nav>

  <main>
{body}
  </main>

  <footer class="site-footer">
    <div class="wrap foot">
      <div>
        <a class="logo" href="index.html">{LOGO}חומרים מאירים</a>
        <p>חומרי לימוד מאוירים מאת מאיר.</p>
      </div>
      <div class="foot-links">
        <a href="students.html">לתלמידים</a><a href="teachers.html">למורים</a><a href="access.html">מנוי לבתי ספר</a><a href="print.html">חוברות מודפסות</a><a href="terms.html">תנאי שימוש</a><a href="privacy.html">פרטיות</a><a href="admin.html">ניהול</a>
      </div>
    </div>
    <div class="wrap fine">© מאיר · כל החומרים מוגנים בזכויות יוצרים ומיועדים לשימוש מורשה בלבד · אתר הדגמה, תוכן לדוגמה</div>
  </footer>
  <script src="assets/main.js"></script>{"".join(f'\n  <script src="assets/{s}"></script>' for s in scripts)}
</body>
</html>
"""

def head(kicker, h1, lead, tone=""):
    return f"""    <section class="page-head {tone}">
      <div class="wrap">
        <!-- עריכה: כותרת ופתיח -->
        <p class="kicker">{kicker}</p>
        <h1>{h1}</h1>
        <p class="lead">{lead}</p>
      </div>
    </section>"""

def cover(c, title, sub):
    return f"""<div class="cover {c}"><span class="cv-brand">☀ חומרים מאירים</span><span class="cv-label"><b>{title}</b><small>{sub}</small></span><span class="cv-foot">חוברת מאוירת</span></div>"""

LOADING = '<p class="muted">טוען…</p>'

PAGES = {}

PAGES["index.html"] = ("בית", f"""    <section class="hero">
      <div class="wrap">
        <div class="hero-grid">
          <div class="hero-text">
            <!-- עריכה: משפט פתיחה -->
            <h1>חומרי לימוד מאוירים<br>שמאירים את הכיתה</h1>
            <p class="lead">חוברות, דפי עבודה וסרטונים מאוירים, לצפייה ולהקרנה בכיתה. מזמינים עותק מודפס (כולל עותק דיגיטלי להקרנה), או מצטרפים למנוי בית ספר.</p>
            <div class="actions">
              <a class="btn" href="students.html">לכל החוברות ‹</a>
              <a class="btn ghost" href="access.html">מנוי לבית ספר</a>
            </div>
          </div>
          <div class="hero-books" aria-hidden="true">
            {cover("c2", "חגי", "ישראל")}
            {cover("c1", "אותיות", "ומילים")}
          </div>
        </div>
      </div>
    </section>

    <section class="wrap block">
      <div class="block-head"><h2>החוברות החדשות</h2><a class="more" href="students.html">לכל החוברות ‹</a></div>
      <div class="grid" data-grid="booklet" data-limit="4">{LOADING}</div>
    </section>

    <section class="wrap duo">
      <a class="tile navy" href="teachers.html">
        <small>אזור מורים</small>
        <h2>מערכי שיעור, מדריכים והפעלות</h2>
        <p>למורים בבתי ספר עם מנוי. כל מורה נכנס עם קוד בית הספר.</p>
        <span class="btn light">לאזור המורים ‹</span>
      </a>
      <a class="tile mint" href="access.html">
        <small>לבתי ספר ולכיתות</small>
        <h2><span data-seat-price>₪100</span> למורה לשנה</h2>
        <p>כל החוברות, הסרטונים ואזור המורים. גישה מיידית.</p>
        <span class="btn">להצטרפות ‹</span>
      </a>
    </section>""")

PAGES["students.html"] = ("חוברות לתלמידים", head("חומרים לתלמידים", "חוברות ודפי עבודה מאוירים", "כל חוברת מודפסת מגיעה עם עותק דיגיטלי בחשבון שלכם, לצפייה ולהקרנה בכיתה.", "mint") + f"""

    <section class="wrap block">
      <div class="grid" data-grid="booklet">{LOADING}</div>
    </section>""")

PAGES["viewer.html"] = ("צפייה", f"""    <section class="wrap block">
      <div class="viewer" id="viewer" data-pages="0">
        <div class="viewer-top">
          <strong id="v-title">טוען…</strong>
          <button class="btn project-btn" id="v-project" hidden>▶ הקרנה בכיתה</button>
        </div>
        <p class="project-hint" id="v-hint" hidden>חברו את המחשב למקרן ולחצו "הקרנה בכיתה". החוברת תמלא את המסך. מעבר עמודים: חצים במקלדת, שלט מצגות, או לחיצה על צד המסך.</p>
        <div class="viewer-page" id="v-stage">
          <canvas id="v-canvas" aria-label="עמוד החוברת"></canvas>
          <button class="side side-prev" data-dir="-1" aria-label="עמוד קודם">›</button>
          <button class="side side-next" data-dir="1" aria-label="עמוד הבא">‹</button>
          <div class="start" id="v-start" hidden><button class="btn big">▶ התחלת הקרנה</button><p>מסך מלא · Esc ליציאה</p></div>
          <div class="shield" id="v-shield" hidden><p>הצפייה מושהית.<br>לחצו כאן כדי להמשיך.</p></div>
          <div class="locked" id="v-locked" hidden></div>
        </div>
        <div class="viewer-controls">
          <button class="pg" data-dir="-1" aria-label="עמוד קודם">→</button>
          <span class="pg-num">עמוד <b id="v-n">1</b> מתוך <span id="v-total">-</span></span>
          <button class="pg" data-dir="1" aria-label="עמוד הבא">←</button>
          <button class="pg exit" id="v-exit" aria-label="יציאה מהקרנה">✕ יציאה</button>
        </div>
      </div>
      <p class="muted center small">החוברת מוצגת בתוך האתר בלבד ומסומנת בפרטי החשבון שלכם. אין הורדה, העתקה או הדפסה.</p>
    </section>""", ("viewer.js",))

PAGES["parasha.html"] = ("פרשת השבוע", head("פרשת השבוע", "סרטוני פרשת השבוע", "סרטון קצר ומאויר לכל פרשה, להקרנה בכיתה או לצפייה משפחתית. כלול במנוי בתי ספר.", "peach") + f"""

    <section class="wrap block">
      <div class="video" id="video"><div class="video-ph"><span>▶</span><p id="video-msg">בחרו פרשה מהרשימה</p></div></div>
    </section>

    <section class="wrap block">
      <div class="block-head"><h2>כל הפרשות</h2></div>
      <ul class="list" id="video-list">{LOADING}</ul>
    </section>""")

PAGES["teachers.html"] = ("אזור מורים", head("אזור מורים", "חומרי עבודה למורה", "אזור המורים פתוח למורים בבתי ספר עם מנוי. מצטרפים עם קוד בית הספר, וכל מורה תופס מקום אחד מתוך המנוי.", "navy") + f"""

    <section class="wrap block">
      <div class="note" id="teacher-note" hidden>
        <p>כדי לצפות בחומרי המורים יש להצטרף כמורה עם קוד בית הספר.</p>
        <a class="btn" href="access.html#account">הצטרפות עם קוד</a>
      </div>
      <div class="grid" data-grid="teacher">{LOADING}</div>
    </section>""")

PAGES["extras.html"] = ("תוספות", head("תוספות ומשחקים", "עוד קצת אור", "כרטיסיות, דפי צביעה ותוספות קטנות שמשלימות את החוברות.", "mint") + f"""

    <section class="wrap block">
      <div class="grid" data-grid="extra">{LOADING}</div>
    </section>""")

PAGES["access.html"] = ("מנוי וחשבון", head("מנוי וחשבון", "רוכשים, נכנסים, מקרינים", "אחרי רכישה או מנוי הגישה נפתחת מיד, ללא המתנה לאישור.", "peach") + """

    <section class="wrap block" id="account">
      <div class="panel account-box" id="account-box" hidden></div>
      <div class="two" id="auth-forms">
        <form class="panel" id="login-form">
          <h2>כניסה</h2>
          <label>דוא״ל<input name="email" type="email" required autocomplete="email" dir="ltr"></label>
          <label>סיסמה<input name="password" type="password" required autocomplete="current-password" dir="ltr"></label>
          <button class="btn" type="submit">כניסה</button>
          <p class="form-msg"></p>
          <p class="small"><button type="button" class="linkish" id="forgot-open">שכחתי סיסמה</button></p>
        </form>
        <form class="panel" id="forgot-form" hidden>
          <h2>איפוס סיסמה</h2>
          <p class="muted small">נשלח אליכם קישור לבחירת סיסמה חדשה.</p>
          <label>דוא״ל<input name="email" type="email" required autocomplete="email" dir="ltr"></label>
          <button class="btn" type="submit">שליחת קישור</button>
          <p class="form-msg"></p>
        </form>
        <form class="panel" id="register-form">
          <h2>הרשמה</h2>
          <label>שם מלא<input name="name" required minlength="2" autocomplete="name"></label>
          <label>דוא״ל<input name="email" type="email" required autocomplete="email" dir="ltr"></label>
          <label>סיסמה (8 תווים לפחות)<input name="password" type="password" required minlength="8" autocomplete="new-password" dir="ltr"></label>
          <label>קוד בית ספר <span class="muted">(אם קיבלתם מבית הספר; למורים יש קוד נפרד)</span><input name="code" placeholder="MEIR-XXXXXXXX" dir="ltr"></label>
          <label class="check"><input type="checkbox" required> קראתי ואני מסכים/ה ל<a href="terms.html" target="_blank">תנאי השימוש</a> ול<a href="privacy.html" target="_blank">מדיניות הפרטיות</a></label>
          <button class="btn" type="submit">הרשמה</button>
          <p class="form-msg"></p>
        </form>
      </div>
    </section>

    <section class="wrap block" id="plans">
      <div class="block-head"><h2>מנוי בית ספר / כיתה</h2></div>
      <div class="plans two-plans">
        <div class="plan">
          <h3>חוברת מודפסת</h3>
          <p class="price">לפי חוברת</p>
          <ul><li>עותק מודפס עד הבית או בית הספר</li><li>עותק דיגיטלי בחשבון שלכם</li><li>צפייה והקרנה בכיתה</li></ul>
          <a class="btn ghost" href="students.html">לבחירת חוברת</a>
        </div>
        <div class="plan featured">
          <span class="badge-dot">מומלץ</span>
          <h3>מנוי בית ספר / כיתה</h3>
          <p class="price"><span data-seat-price>₪100</span> <small>למורה / לשנה</small></p>
          <ul><li>כל החוברות, הסרטונים והתוספות</li><li>אזור מורים לצוות</li><li>הקרנה בכיתה</li><li>מינימום <span data-min-seats>3</span> מקומות</li></ul>
        </div>
      </div>

      <form class="calc" id="sub-form">
        <div>
          <h3>הצטרפות למנוי</h3>
          <p class="muted small">תלמידים ומורים יחד · מינימום <span data-min-seats>3</span></p>
        </div>
        <label>שם המוסד<input name="school_name" required maxlength="120"></label>
        <label>מספר מקומות<input type="number" name="seats" id="seats" min="3" value="30" required></label>
        <div class="calc-out"><span>סה״כ לשנה</span><b id="seat-total">₪3,000</b><button class="btn" type="submit">להצטרפות ותשלום</button></div>
        <p class="form-msg"></p>
      </form>
    </section>

    <section class="wrap block">
      <div class="block-head"><h2>איך זה עובד</h2></div>
      <ol class="steps">
        <li><b>בוחרים ומשלמים</b><span>בוחרים מספר מקומות ומשלמים באתר.</span></li>
        <li><b>מקבלים קוד מיד</b><span>קוד בית ספר מופיע בחשבון מיד אחרי התשלום.</span></li>
        <li><b>נכנסים ומקרינים</b><span>תלמידים ומורים נרשמים עם הקוד, עד מספר המקומות שנרכשו.</span></li>
      </ol>
    </section>""")

PAGES["print.html"] = ("חוברות מודפסות", head("חוברות מודפסות", "הזמנת חוברות מודפסות", "ממלאים פרטים, משלמים, והחוברות נשלחות אליכם.", "mint") + """

    <section class="wrap block">
      <form class="panel narrow" id="print-form">
        <h2>פרטי הזמנה</h2>
        <label>חוברת<select name="product_id" id="print-product" required></select></label>
        <label>כמות<input name="qty" type="number" min="1" max="500" value="1" required></label>
        <label>שם מלא<input name="name" required autocomplete="name"></label>
        <label>טלפון<input name="phone" type="tel" required minlength="7" autocomplete="tel" dir="ltr"></label>
        <label>כתובת למשלוח<input name="address" required autocomplete="street-address"></label>
        <label>עיר<input name="city" required autocomplete="address-level2"></label>
        <p class="total">סה״כ: <b id="print-total">-</b></p>
        <button class="btn" type="submit">המשך לתשלום</button>
        <p class="form-msg"></p>
        <!-- עריכה: זמן משלוח -->
        <p class="muted small">ההזמנה מטופלת ידנית ונשלחת אליכם תוך כ־10 ימי עסקים.</p>
      </form>
    </section>""")

PAGES["pay.html"] = ("תשלום", """    <section class="wrap block">
      <div class="panel narrow" id="pay-box"><p class="muted">טוען…</p></div>
    </section>""")

PAGES["account.html"] = ("הגדרות חשבון", """    <section class="wrap block settings-page" id="settings" hidden>
      <h1>הגדרות חשבון</h1>
      <div class="settings-grid">
        <form class="panel" id="profile-form">
          <h2>פרטים אישיים</h2>
          <label>שם מלא<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label>
          <label>דוא״ל<input name="email" type="email" required dir="ltr" autocomplete="email"></label>
          <label id="email-pw" hidden>סיסמה נוכחית (לאישור שינוי הדוא״ל)<input name="current_password" type="password" dir="ltr" autocomplete="current-password"></label>
          <button class="btn" type="submit">שמירה</button>
          <p class="form-msg"></p>
        </form>
        <form class="panel" id="password-form">
          <h2>שינוי סיסמה</h2>
          <label>סיסמה נוכחית<input name="current_password" type="password" required dir="ltr" autocomplete="current-password"></label>
          <label>סיסמה חדשה (8 תווים לפחות)<input name="new_password" type="password" required minlength="8" dir="ltr" autocomplete="new-password"></label>
          <button class="btn" type="submit">עדכון סיסמה</button>
          <p class="form-msg"></p>
        </form>
      </div>
      <div class="panel" id="sub-panel"><h2>המנוי שלי</h2><div id="sub-body"></div></div>
      <div class="panel" id="purchases-panel"><h2>הרכישות שלי</h2><div id="purchases-body"></div></div>
      <div class="panel danger-zone">
        <h2>יציאה ומחיקה</h2>
        <p class="actions"><button class="btn ghost" id="logout-btn">יציאה מהחשבון</button></p>
        <details>
          <summary>מחיקת החשבון</summary>
          <form id="delete-form" class="inline">
            <p class="muted small">הפרטים האישיים נמחקים והגישה לכל הרכישות מסתיימת. לא ניתן לשחזר.</p>
            <label>סיסמה לאישור<input name="password" type="password" required dir="ltr" autocomplete="current-password"></label>
            <button class="btn danger" type="submit">מחיקת החשבון לצמיתות</button>
            <p class="form-msg"></p>
          </form>
        </details>
      </div>
    </section>""")

PAGES["reset.html"] = ("סיסמה חדשה", """    <section class="wrap block">
      <form class="panel narrow" id="reset-form">
        <h2>בחירת סיסמה חדשה</h2>
        <label>סיסמה חדשה (8 תווים לפחות)<input name="password" type="password" required minlength="8" autocomplete="new-password" dir="ltr"></label>
        <button class="btn" type="submit">שמירה וכניסה</button>
        <p class="form-msg"></p>
      </form>
    </section>""")

# Legal drafts. [square brackets] = details to fill in. Review with a lawyer before launch.
PAGES["terms.html"] = ("תנאי שימוש", """    <section class="wrap block legal">
      <!-- טיוטה: יש להשלים את הפרטים בסוגריים ולבדוק עם עורך דין לפני השקה -->
      <h1>תנאי שימוש</h1>
      <p class="muted">עדכון אחרון: [תאריך]</p>
      <h2>1. כללי</h2>
      <p>האתר "חומרים מאירים" (להלן: "האתר") מופעל על ידי [שם העסק], [ע.מ./ח.פ.], [כתובת] (להלן: "אנחנו"). השימוש באתר, ההרשמה אליו ורכישה בו מהווים הסכמה לתנאים אלה.</p>
      <h2>2. חשבון משתמש</h2>
      <p>ההרשמה דורשת שם, כתובת דוא״ל וסיסמה. החשבון אישי ואין להעבירו או לשתף את פרטי הכניסה. חשבון פעיל במכשיר אחד בכל רגע; כניסה ממכשיר חדש מנתקת את הקודם. אנו רשאים להשעות חשבון שנעשה בו שימוש בניגוד לתנאים.</p>
      <h2>3. רישיון שימוש בחומרים</h2>
      <p>כל החומרים באתר מוגנים בזכויות יוצרים. רכישה או מנוי מעניקים רישיון אישי, לא בלעדי ולא ניתן להעברה, לצפייה בחומרים דרך האתר ולהקרנתם בכיתה. אין להוריד, להעתיק, לצלם מסך, להדפיס, להפיץ או לפרסם את החומרים. כל עמוד מסומן בפרטי המשתמש לצורך זיהוי שימוש לא מורשה.</p>
      <h2>4. מנוי בית ספר</h2>
      <p>המנוי שנתי ומחושב לפי מספר מקומות (מינימום כמפורט באתר). רכז המנוי מקבל קוד לתלמידים וקוד נפרד למורים, ואחראי להעבירם רק למשתמשים מורשים. מספר המשתמשים לא יעלה על מספר המקומות שנרכשו. בתום השנה הגישה נחסמת עד לחידוש.</p>
      <h2>5. רכישה ומחירים</h2>
      <p>המחירים באתר בשקלים וכוללים מע״מ [לבדוק: עוסק פטור/מורשה]. התשלום מתבצע בהעברה בנקאית לחשבון המופיע בדף התשלום. המנוי והעותק הדיגיטלי נפתחים בחשבון לאחר שההעברה התקבלה ואושרה, בדרך כלל תוך יום עסקים.</p>
      <h2>6. חוברות מודפסות</h2>
      <p>הזמנות מודפסות נשלחות לכתובת שהוזנה, תוך כ־10 ימי עסקים מאישור התשלום. אחריות לנכונות הכתובת על המזמין.</p>
      <h2>7. ביטול עסקה</h2>
      <p>ביטול עסקה בהתאם לחוק הגנת הצרכן, התשמ״א־1981 ותקנותיו. חוברת מודפסת: ניתן לבטל תוך 14 יום מקבלתה, בהחזרתה במצבה המקורי, בניכוי דמי ביטול של 5% או 100 ₪, הנמוך מביניהם. חומר דיגיטלי ומנוי: [לבדוק עם עורך דין את תחולת החריג למידע דיגיטלי ואת מדיניות ההחזרים הרצויה]. לבקשת ביטול: [דוא״ל ליצירת קשר].</p>
      <h2>8. אחריות</h2>
      <p>החומרים מוצעים כפי שהם (AS IS). איננו אחראים לנזק עקיף הנובע מהשימוש באתר או מתקלות זמניות בזמינותו.</p>
      <h2>9. דין וסמכות שיפוט</h2>
      <p>על תנאים אלה יחול הדין הישראלי. סמכות השיפוט לבתי המשפט ב[עיר].</p>
      <h2>10. יצירת קשר</h2>
      <p>[דוא״ל ליצירת קשר] · [טלפון]</p>
    </section>""")

PAGES["privacy.html"] = ("מדיניות פרטיות", """    <section class="wrap block legal">
      <!-- טיוטה: יש להשלים את הפרטים בסוגריים ולבדוק עם עורך דין לפני השקה -->
      <h1>מדיניות פרטיות</h1>
      <p class="muted">עדכון אחרון: [תאריך]</p>
      <h2>1. מי אנחנו</h2>
      <p>[שם העסק], [ע.מ./ח.פ.], [כתובת], הוא האחראי על המידע הנאסף באתר "חומרים מאירים".</p>
      <h2>2. איזה מידע נאסף</h2>
      <ul>
        <li>פרטי חשבון: שם, דוא״ל, סיסמה (נשמרת מוצפנת בגיבוב, לא כטקסט), שיוך לבית ספר ותפקיד.</li>
        <li>רכישות והזמנות: מה נרכש, סכום ותאריך. בהזמנה מודפסת: שם, טלפון וכתובת למשלוח.</li>
        <li>מנוי בית ספר: שם בית הספר, מספר המקומות ותוקף.</li>
        <li>התשלום מתבצע בהעברה בנקאית; איננו מקבלים ואיננו שומרים פרטי כרטיס אשראי.</li>
      </ul>
      <h2>3. למה אנו משתמשים במידע</h2>
      <p>לניהול החשבון והגישה לחומרים, לביצוע הזמנות ומשלוחים, לשליחת הודעות שירות (כגון איפוס סיסמה), ולהגנה על החומרים: כתובת הדוא״ל מוטבעת בכל עמוד מוצג כדי לזהות העתקה. איננו שולחים דיוור שיווקי ללא הסכמה ואיננו מוכרים מידע.</p>
      <h2>4. עוגיות</h2>
      <p>האתר משתמש בעוגיית התחברות אחת בלבד, הנדרשת לתפעולו. אין עוגיות פרסום או מעקב.</p>
      <h2>5. העברת מידע לצדדים שלישיים</h2>
      <p>המידע נשמר בשירותי הענן של Microsoft Azure (מרכזי נתונים באיחוד האירופי). דוא״ל נשלח דרך Azure Communication Services. פרטי משלוח מועברים לספק ההדפסה והמשלוח לצורך ביצוע ההזמנה בלבד. מידע יימסר לרשויות רק כנדרש בדין.</p>
      <h2>6. קטינים</h2>
      <p>חלק מהמשתמשים הם תלמידים. הרשמת תלמידים במסגרת מנוי בית ספר נעשית באחריות בית הספר; [לבדוק עם עורך דין: הסכמת הורים לתלמידים מתחת לגיל 18]. מתלמידים נאסף רק המינימום הדרוש: שם, דוא״ל וסיסמה.</p>
      <h2>7. שמירת מידע ואבטחה</h2>
      <p>המידע נשמר כל עוד החשבון פעיל ולתקופה הנדרשת לפי דין (למשל רשומות חשבונאיות). התקשורת מוצפנת (HTTPS), הגישה לנתונים מוגבלת, ונעשים גיבויים סדורים.</p>
      <h2>8. הזכויות שלכם</h2>
      <p>לפי חוק הגנת הפרטיות, התשמ״א־1981, ניתן לעיין במידע שלכם, לבקש לתקנו או למחוק את החשבון. פנו אלינו: [דוא״ל ליצירת קשר].</p>
    </section>""")

PAGES["admin.html"] = ("ניהול", """    <section class="admin-head">
      <div class="wrap">
        <p class="kicker">אזור ניהול</p>
        <h1>שלום מאיר</h1>
      </div>
    </section>

    <section class="wrap block admin" id="admin">
      <form class="panel narrow" id="admin-login" hidden>
        <h2>כניסת מנהל</h2>
        <label>דוא״ל<input name="email" type="email" required dir="ltr"></label>
        <label>סיסמה<input name="password" type="password" required dir="ltr"></label>
        <button class="btn" type="submit">כניסה</button>
        <p class="form-msg"></p>
      </form>
      <div id="admin-app" hidden>
        <div class="tabs" role="tablist">
          <button class="tab on" data-tab="overview">סקירה</button>
          <button class="tab" data-tab="products">מוצרים ומחירים</button>
          <button class="tab" data-tab="print">הזמנות הדפסה</button>
          <button class="tab" data-tab="users">משתמשים</button>
          <button class="tab" data-tab="schools">בתי ספר</button>
          <button class="tab" data-tab="coupons">קופונים</button>
          <button class="tab" data-tab="videos">סרטונים והגדרות</button>
        </div>

        <div class="tab-panel" id="overview"></div>

        <div class="tab-panel" id="products" hidden>
          <form class="panel" id="add-product">
            <h2>הוספת חוברת או דף עבודה</h2>
            <div class="form-grid">
              <label>שם<input name="title" required placeholder="למשל: חנוכה"></label>
              <label>שורה שנייה<input name="subtitle" placeholder="למשל: אור ושמחה"></label>
              <label>סוג<select name="kind"><option value="booklet">חוברת לתלמידים</option><option value="teacher">חומר למורה</option><option value="extra">תוספת</option></select></label>
              <label>כיתות<input name="grades" placeholder="ב׳–ד׳"></label>
              <label>מחיר מודפס (₪, כולל עותק דיגיטלי)<input name="print_price" type="number" min="0" value="45"></label>
              <label>צבע<select name="color"><option value="c1">צהוב</option><option value="c2">סגול</option><option value="c3">ורוד</option><option value="c4">ירוק</option><option value="c5">תכלת</option><option value="c6">כתום</option></select></label>
              <label>קובץ (PDF או תמונה)<input name="file" type="file" accept=".pdf,image/*" required></label>
            </div>
            <label class="check"><input type="checkbox" name="in_sub" checked> כלול במנוי בתי ספר</label>
            <label class="check"><input type="checkbox" name="published" checked> לפרסם מיד</label>
            <button class="btn" type="submit">הוספה</button>
            <p class="form-msg"></p>
            <p class="muted small">הקובץ נשמר כעמודי תמונה מוגנים ומוצג רק בתוך האתר, לעולם לא כקישור להורדה.</p>
          </form>
          <div id="product-table"></div>
        </div>

        <div class="tab-panel" id="print" hidden></div>
        <div class="tab-panel" id="users" hidden></div>
        <div class="tab-panel" id="schools" hidden></div>

        <div class="tab-panel" id="coupons" hidden>
          <form class="panel coupon-gen" id="coupon-gen">
            <h2>יצירת קופונים</h2>
            <div class="form-grid">
              <label>סוג הנחה<select name="kind"><option value="percent">אחוזים (%)</option><option value="fixed">סכום קבוע (₪)</option></select></label>
              <label>גובה ההנחה<input name="value" type="number" min="1" required value="10"></label>
              <label>תקף עבור<select name="applies"><option value="all">כל הרכישות</option><option value="print">חוברות מודפסות</option><option value="subscription">מנוי בית ספר ומקומות</option></select></label>
              <label>כמות קודים<input name="count" type="number" min="1" max="200" value="1"></label>
              <label>שימושים לכל קוד <span class="muted">(ריק = ללא הגבלה)</span><input name="max_uses" type="number" min="1" value="1"></label>
              <label>בתוקף עד <span class="muted">(ריק = תמיד)</span><input name="expires" type="date"></label>
              <label>קידומת <span class="muted">(למשל PURIM)</span><input name="prefix" dir="ltr" maxlength="12"></label>
              <label>או קוד מסוים <span class="muted">(לקוד אחד)</span><input name="code" dir="ltr" maxlength="40"></label>
              <label>הערה<input name="note" maxlength="120" placeholder="למשל: כנס מורים"></label>
            </div>
            <button class="btn" type="submit">יצירה</button>
            <p class="form-msg"></p>
            <textarea class="new-codes" id="new-codes" readonly hidden></textarea>
          </form>
          <div id="coupon-table"></div>
        </div>

        <div class="tab-panel" id="videos" hidden>
          <form class="settings" id="settings-form">
            <label>מחיר למורה לשנה (₪)<input name="seat_price" type="number" min="1"></label>
            <label>מינימום מקומות<input name="min_seats" type="number" min="1"></label>
            <fieldset class="bank-fields"><legend>חשבון בנק לקבלת תשלומים</legend>
              <label>שם המוטב<input name="bank_holder" maxlength="200"></label>
              <label>בנק<input name="bank_name" maxlength="200" placeholder="לאומי (10)"></label>
              <label>סניף<input name="bank_branch" maxlength="200" dir="ltr"></label>
              <label>מספר חשבון<input name="bank_account" maxlength="200" dir="ltr"></label>
              <label>הערה לקונים (לא חובה)<input name="bank_note" maxlength="200" placeholder="אפשר גם ב־Bit למספר ..."></label>
            </fieldset>
            <button class="btn" type="submit">שמירה</button>
          </form>
          <form class="panel" id="add-video">
            <h2>הוספת סרטון פרשה</h2>
            <div class="form-grid">
              <label>שם<input name="title" required placeholder="פרשת וישלח: ..."></label>
              <label>קישור YouTube (לא רשום)<input name="youtube_id" required dir="ltr" placeholder="https://youtu.be/..."></label>
              <label>דקות<input name="minutes" type="number" min="0"></label>
            </div>
            <button class="btn" type="submit">הוספה</button>
          </form>
          <div id="video-table"></div>
        </div>
      </div>
    </section>""", ("admin.js",))

for f, spec in PAGES.items():
    t, b, *rest = spec
    (OUT / f).write_text(page(f, t, b, *rest), encoding="utf-8")
print("ok", len(PAGES))
