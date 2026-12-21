"""HTML for the payment pages the bot serves: the invoice (name, phone,
agreement, timer), the page EdfaPay sends the customer back to, and the
terms / refund policy. Everything the customer typed is escaped."""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime
from decimal import Decimal

from .money import CENT

# Change it whenever the wording of a policy changes; each invoice keeps the
# version its customer agreed to.
POLICY_VERSION = "2026-11-29.2"
POLICY_UPDATED = "29 نوفمبر 2026"
PRIVACY_UPDATED = "20 ديسمبر 2026"

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-.][^\W\d_]+)*$")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


# The payment pages' only script (served at /s/pay.js): no script is written into a page,
# so their Content-Security-Policy allows scripts from this site alone.
PAY_JS = """(function () {
  // the invoice: the time left, and one tap on «إتمام الدفع»
  var box = document.getElementById("timer"), go = document.getElementById("go"), f = document.getElementById("f");
  if (box && go && f) {
    var left = parseInt(box.getAttribute("data-left"), 10) || 0, el = document.getElementById("left");
    var tick = function () {
      if (left <= 0) {
        el.textContent = "00:00"; box.className = "timer over"; box.firstChild.textContent = "⏱ انتهت المدة ";
        go.disabled = true; go.textContent = "انتهت صلاحية الفاتورة"; return;
      }
      var m = Math.floor(left / 60), s = left % 60;
      el.textContent = (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s; left--;
      setTimeout(tick, 1000);
    };
    tick();
    f.addEventListener("submit", function () { go.disabled = true; go.textContent = "جاري التحويل لصفحة الدفع..."; });
  }
  // back from paying: ask every 3 s until the payment is confirmed
  var m = document.getElementById("m"), t = document.getElementById("t"), sp = document.getElementById("spin");
  var url = m && m.getAttribute("data-state");
  if (url && t && sp) {
    var n = 0;
    var check = function () {
      n++;
      fetch(url, { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.status === "paid") {
          sp.style.display = "none"; t.textContent = "✅ تم شحن محفظتك";
          m.textContent = "انضاف " + d.amount + " ر.س لرصيدك، ووصلك إشعار في البوت"; return;
        }
        if (n < 40) setTimeout(check, 3000);
        else {
          sp.style.display = "none"; t.textContent = "⏳ التأكيد متأخر شوي";
          m.textContent = "إذا تمت عملية الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في البوت";
        }
      }).catch(function () { if (n < 40) setTimeout(check, 3000); });
    };
    check();
  }
})();
"""
PAY_JS_VERSION = hashlib.sha1(PAY_JS.encode()).hexdigest()[:10]
PAY_SCRIPT = f'<script src="/s/pay.js?v={PAY_JS_VERSION}" defer></script>'
# Pages that only show text (the policies, the messages) and the invoice: styles are written
# into the page, scripts come only from this site. No form-action: the invoice's form is sent
# on to EdfaPay, which may pass the customer through its bank's pages.
PAGE_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; object-src 'none'")


def short_amount(amount: Decimal) -> str:
    """50 for 50.00, 12.5 for 12.50."""
    text = f"{amount.quantize(CENT)}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def item_name(amount: Decimal) -> str:
    return f"بطاقة رصيد {short_amount(amount)}"


# -- what the customer types -----------------------------------------------------
def clean_name(raw: str) -> tuple[str, str]:
    """(name, "") or ("", error)."""
    name = " ".join((raw or "").split())
    if not 3 <= len(name) <= 60 or not _NAME_RE.match(name):
        return "", "اكتب اسمك الكامل بالحروف (3 إلى 60 حرف)"
    return name, ""


# (code, flag, name, dial code, national digits min, max, mobile first digits)
COUNTRIES = [
    ("SA", "🇸🇦", "السعودية", "966", 9, 9, "5"),
    ("AE", "🇦🇪", "الإمارات", "971", 9, 9, "5"),
    ("KW", "🇰🇼", "الكويت", "965", 8, 8, "569"),
    ("QA", "🇶🇦", "قطر", "974", 8, 8, "3567"),
    ("BH", "🇧🇭", "البحرين", "973", 8, 8, "36"),
    ("OM", "🇴🇲", "عُمان", "968", 8, 8, "79"),
    ("YE", "🇾🇪", "اليمن", "967", 9, 9, "7"),
    ("IQ", "🇮🇶", "العراق", "964", 10, 10, "7"),
    ("JO", "🇯🇴", "الأردن", "962", 9, 9, "7"),
    ("SY", "🇸🇾", "سوريا", "963", 9, 9, "9"),
    ("LB", "🇱🇧", "لبنان", "961", 7, 8, "378"),
    ("PS", "🇵🇸", "فلسطين", "970", 9, 9, "5"),
    ("EG", "🇪🇬", "مصر", "20", 10, 10, "1"),
    ("SD", "🇸🇩", "السودان", "249", 9, 9, "19"),
    ("LY", "🇱🇾", "ليبيا", "218", 9, 9, "9"),
    ("TN", "🇹🇳", "تونس", "216", 8, 8, "2459"),
    ("DZ", "🇩🇿", "الجزائر", "213", 9, 9, "567"),
    ("MA", "🇲🇦", "المغرب", "212", 9, 9, "67"),
    ("MR", "🇲🇷", "موريتانيا", "222", 8, 8, "234"),
    ("SO", "🇸🇴", "الصومال", "252", 7, 9, "679"),
    ("DJ", "🇩🇯", "جيبوتي", "253", 8, 8, "7"),
    ("KM", "🇰🇲", "جزر القمر", "269", 7, 7, "34"),
    ("TR", "🇹🇷", "تركيا", "90", 10, 10, "5"),
    ("GB", "🇬🇧", "بريطانيا", "44", 10, 10, "7"),
    ("US", "🇺🇸", "أمريكا / كندا", "1", 10, 10, "23456789"),
]
_COUNTRY = {c[0]: c for c in COUNTRIES}
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@(?:[A-Za-z0-9\-]{1,63}\.)+[A-Za-z]{2,24}$")


def clean_mobile(country: str, raw: str) -> tuple[str, str]:
    """(+<dial><number>, "") for a mobile number of the chosen country, else ("", error).
    The leading 0 people write at home (05…, 010…) is dropped."""
    c = _COUNTRY.get(country or "")
    if c is None:
        return "", "اختر رمز الدولة"
    _, _, name, dial, low, high, starts = c
    number = re.sub(r"[\s\-()]", "", (raw or "").translate(_AR_DIGITS))
    if number.startswith("+") or number.startswith("00"):
        number = number.lstrip("+")
        number = number[2:] if number.startswith("00") else number
        if not number.startswith(dial):
            return "", f"الرقم ما يطابق رمز الدولة (+{dial})"
        number = number[len(dial):]
    number = number.lstrip("0")
    if not number.isdigit() or not low <= len(number) <= high or number[0] not in starts:
        return "", f"اكتب رقم جوال صحيح من {name} (+{dial})"
    return f"+{dial}{number}", ""


def split_mobile(phone: str) -> tuple[str, str]:
    """("SA", "05…") from "+9665…", to fill the form again; ("SA", "") if unknown."""
    digits = (phone or "").lstrip("+")
    for c in sorted(COUNTRIES, key=lambda c: -len(c[3])):
        if digits.startswith(c[3]) and digits[len(c[3]):].isdigit():
            national = digits[len(c[3]):]
            return c[0], ("0" + national if c[0] == "SA" else national)
    return "SA", ""


def clean_email(raw: str) -> tuple[str, str]:
    email = (raw or "").strip()
    if len(email) > 120 or not _EMAIL_RE.match(email) or ".." in email:
        return "", "اكتب إيميل صحيح، مثل name@gmail.com"
    local, _, domain = email.rpartition("@")
    return f"{local}@{domain.lower()}", ""


# -- layout -------------------------------------------------------------------
_CSS = """
:root{--bg:#FCF9F3;--surface:#FFFFFF;--sunk:#F6EFE3;--ink:#2A1E16;--ink-2:#5A4636;--muted:#76604E;--line:#ECE2D3;--line-2:#DCCBB4;
  --primary:#A5522A;--primary-press:#86401F;--primary-tint:#F7E8DB;--accent:#F07A1F;--ok:#2A7045;--ok-bg:#E5F0E7;
  --warn:#9A5B0B;--warn-bg:#FAEED8;--bad:#B23A2C;--bad-bg:#FAE6E1;
  --f-text:"IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;--f-head:var(--f-text)}
*{box-sizing:border-box}
body{margin:0;font:400 16px/26px var(--f-text);background:var(--bg);color:var(--ink);-webkit-font-smoothing:antialiased}
.wrap{max-width:460px;margin:0 auto;padding:22px 16px 44px}
.card{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:22px;padding:24px 22px;
  box-shadow:0 1px 0 rgba(42,30,22,.04),0 10px 26px -14px rgba(90,58,30,.28)}
.brand{display:flex;align-items:center;justify-content:center;gap:10px;margin-bottom:16px;font:700 18px/1 var(--f-head);color:var(--ink)}
.brand i{position:relative;display:grid;place-items:center;width:34px;height:34px;border-radius:50%;font:700 12px/1 var(--f-text);
  font-style:normal;color:#FFF6EC;background:radial-gradient(circle at 35% 30%,#C9743F,var(--primary) 55%,#7A3A1A)}
.brand i::after{content:"";position:absolute;inset:3px;border-radius:50%;border:1px solid rgba(255,236,214,.55)}
h1{font:700 23px/34px var(--f-head);margin:0 0 4px}
.amount{font:700 34px/44px var(--f-text);font-variant-numeric:tabular-nums;margin:14px 0 2px;padding-top:14px;border-top:1.5px dashed var(--line-2)}
.muted{color:var(--muted);font-size:14px}
.timer{display:inline-flex;align-items:center;gap:6px;margin:12px 0 4px;background:var(--warn-bg);color:var(--warn);border-radius:999px;
  padding:6px 14px;font-weight:700;font-size:15px;font-variant-numeric:tabular-nums}
.timer.over{background:var(--bad-bg);color:var(--bad)}
label.f{display:block;font-weight:600;margin:18px 0 6px;font-size:14px;color:var(--ink-2)}
input[type=text],input[type=tel],input[type=email],select{width:100%;height:52px;padding:0 14px;border:1.5px solid var(--line-2);
  border-radius:12px;font-size:16px;background:var(--surface);color:inherit;font-family:inherit;transition:border-color .15s,box-shadow .15s}
input:hover,select:hover{border-color:#C8B394}
input:focus,select:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.phone{display:flex;gap:8px;direction:ltr}
.phone select{width:auto;flex:none;padding:0 8px;direction:ltr}
.phone input{flex:1;min-width:0;text-align:left}
.lines{margin:16px 0 4px}
.line{display:flex;justify-content:space-between;gap:12px;padding:11px 0;border-bottom:1px solid var(--line)}
.line:first-child{border-top:1px solid var(--line)}
.line b{display:block;font-size:15px;font-weight:600}
.line small{display:block;color:var(--muted);font-size:13px;margin-top:2px;word-break:break-all}
.line span{white-space:nowrap;font-weight:700;font-variant-numeric:tabular-nums}
.check{display:flex;gap:10px;align-items:flex-start;margin:14px 0 0;font-size:14.5px;line-height:1.6}
.check input{width:20px;height:20px;margin-top:3px;flex:none;accent-color:var(--primary)}
a{color:var(--primary);font-weight:600}
.btn{display:flex;align-items:center;justify-content:center;width:100%;min-height:54px;margin-top:22px;padding:0 16px;border:1px solid var(--primary);
  border-radius:14px;background:var(--primary);color:#FFF8F1;font:700 17px/1.2 var(--f-text);text-align:center;text-decoration:none;cursor:pointer;
  box-shadow:0 1px 0 rgba(255,255,255,.18) inset,0 6px 16px -8px rgba(134,64,31,.7);transition:background-color .15s}
.btn:hover{background:var(--primary-press)}
.btn[disabled]{background:#D9BFAE;border-color:#D9BFAE;box-shadow:none;cursor:not-allowed}
.btn.alt{background:var(--surface);color:var(--ink);border-color:var(--line-2);box-shadow:none}
.btn+.btn{margin-top:10px}
.error{display:flex;gap:8px;background:var(--bad-bg);color:var(--bad);border-radius:12px;padding:11px 14px;margin:14px 0 0;font-size:14.5px}
.note{margin-top:18px;font-size:13px;color:var(--muted);line-height:1.8;text-align:center}
.big{display:grid;place-items:center;width:78px;height:78px;margin:4px auto 14px;border-radius:50%;font-size:36px;background:var(--primary-tint);
  box-shadow:0 0 0 8px color-mix(in srgb,var(--primary-tint) 55%,transparent)}
.center{text-align:center}
.policy h2{font:700 18px/28px var(--f-head);margin:24px 0 6px}
.policy p,.policy li{line-height:1.9;font-size:15px;color:var(--ink-2)}
.spin{width:40px;height:40px;border:4px solid var(--primary-tint);border-top-color:var(--primary);border-radius:50%;
  margin:12px auto;animation:s 1s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.spin{animation-duration:3s}}
"""


_FONTS = ('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;600;700'
          '&display=swap">')


def page(title: str, body: str, store: str = "") -> str:
    first = store.split()[0] if store.split() else ""
    mark = (first[:2].upper() if first.isascii() else first[:1]) if first else ""
    brand = (f'<div class="brand"><i dir="ltr" aria-hidden="true">{esc(mark)}</i><span dir="auto">{esc(store)}</span></div>'
             if store else "")
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"theme-color\" content=\"#FCF9F3\">"
            "<meta name=\"robots\" content=\"noindex\">" + _FONTS +
            f"<title>{esc(title)}</title><style>{_CSS}</style></head>"
            f"<body><div class=\"wrap\">{brand}<div class=\"card\">{body}</div></div></body></html>")


def _back(bot_username: str, label: str = "الرجوع للبوت") -> str:
    if not bot_username:
        return ""
    return f'<a class="btn" href="https://t.me/{esc(bot_username)}">{esc(label)}</a>'


def _labelled(text: str) -> str:
    """"التسليم إلى: Ahmed · 539…" with the value kept left-to-right."""
    label, sep, value = text.partition(": ")
    if not sep:
        return esc(text)
    return f'{esc(label)}: <bdi dir="ltr">{esc(value)}</bdi>'


# -- pages ------------------------------------------------------------------------
def invoice_page(*, topup_id: str, amount: Decimal, seconds_left: int, store: str,
                 name: str = "", phone: str = "", country: str = "SA", email: str = "",
                 error: str = "", agreed: bool = False, lines: list[dict] | None = None) -> str:
    """lines: what a website order pays for ({"title", "subtitle", "amount"}, and "id" and
    "player": the player ID and the name kept from the check, each on its own line);
    none for a wallet top-up."""
    item = "طلب من المتجر" if lines else item_name(amount)
    checked = " checked" if agreed else ""
    err = f'<div class="error">{esc(error)}</div>' if error else ""
    options = "".join(
        f'<option value="{code}"{" selected" if code == country else ""} title="{esc(cname)}">'
        f'{flag} +{dial}</option>' for code, flag, cname, dial, *_ in COUNTRIES)
    listed = ""
    if lines:
        listed = '<div class="lines">' + "".join(
            f'<div class="line"><div><b>{esc(li["title"])}</b>'
            + ((f'<small>الآيدي: <bdi dir="ltr">{esc(li["id"])}</bdi></small>'
                + (f'<small>اسم اللاعب: <bdi>{esc(li["player"])}</bdi></small>' if li.get("player") else ""))
               if li.get("id") else (f'<small>{_labelled(li["subtitle"])}</small>' if li.get("subtitle") else ""))
            + f'</div><span>{esc(li["amount"])}</span></div>' for li in lines) + "</div>"
    kind = "الدفع للطلب" if lines else "شحن محفظة"
    after = ("بعد الدفع يتنفذ طلبك تلقائياً ويوصلك إشعار في تيليجرام" if lines
             else "بعد الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في تيليجرام")
    body = f"""
<h1>{esc(item)}</h1>
<div class="muted">{kind}</div>
{listed}
<div class="amount">{esc(amount.quantize(CENT))} ر.س</div>
<div class="timer" id="timer" data-left="{max(0, int(seconds_left))}">⏱ متبقي <span id="left">--:--</span></div>
{err}
<form method="post" action="/p/{esc(topup_id)}/pay" id="f">
  <label class="f" for="name">الاسم</label>
  <input type="text" id="name" name="name" value="{esc(name)}" maxlength="60" autocomplete="name" required>
  <label class="f" for="phone">الجوال</label>
  <div class="phone">
    <select name="cc" aria-label="رمز الدولة" autocomplete="tel-country-code">{options}</select>
    <input type="tel" id="phone" name="phone" value="{esc(phone)}" maxlength="20" placeholder="05xxxxxxxx"
      autocomplete="tel-national" inputmode="tel" required>
  </div>
  <label class="f" for="email">الإيميل</label>
  <input type="email" id="email" name="email" value="{esc(email)}" maxlength="120" placeholder="name@gmail.com"
    autocomplete="email" inputmode="email" dir="ltr" style="text-align:left" required>
  <label class="check"><input type="checkbox" name="agree_terms" value="1"{checked} required>
    <span>أوافق على <a href="/terms" target="_blank">الشروط والأحكام</a></span></label>
  <label class="check"><input type="checkbox" name="agree_refund" value="1"{checked} required>
    <span>أوافق على <a href="/refund" target="_blank">سياسة الاسترداد</a></span></label>
  <button class="btn" id="go" type="submit">إتمام الدفع</button>
</form>
<div class="note">الدفع عبر EdfaPay: مدى · Apple Pay · فيزا · ماستركارد<br>
{after}</div>
{PAY_SCRIPT}"""
    return page(item, body, store)


def message_page(*, icon: str, title: str, text: str, bot_username: str, store: str = "",
                 extra: str = "") -> str:
    body = (f'<div class="big">{icon}</div><h1 class="center">{esc(title)}</h1>'
            f'<p class="center muted" style="line-height:1.8">{esc(text)}</p>{extra}'
            f"{_back(bot_username)}")
    return page(title, body, store)


def paid_page(amount: Decimal, bot_username: str, store: str = "") -> str:
    return message_page(icon="✅", title="تم شحن محفظتك",
                        text=f"انضاف {amount.quantize(CENT)} ر.س لرصيدك، ووصلك إشعار في البوت",
                        bot_username=bot_username, store=store)


def expired_page(bot_username: str, store: str = "") -> str:
    return message_page(icon="⌛", title="انتهت صلاحية الفاتورة",
                        text="ما انخصم منك شي. سوّ فاتورة جديدة من صفحة شحن الرصيد في الموقع",
                        bot_username=bot_username, store=store)


def failed_page(topup_id: str, can_retry: bool, bot_username: str, store: str = "") -> str:
    retry = (f'<a class="btn alt" href="/p/{esc(topup_id)}">المحاولة مرة ثانية</a>'
             if can_retry else "")
    return message_page(icon="❌", title="لم تكتمل عملية الدفع",
                        text="ما انخصم شي من بطاقتك. تقدر تحاول مرة ثانية بنفس الفاتورة",
                        bot_username=bot_username, store=store, extra=retry)


def waiting_page(topup_id: str, bot_username: str, store: str = "") -> str:
    """Shown while the payment notice has not arrived yet; checks every 3 s."""
    body = f"""
<div class="spin" id="spin"></div>
<h1 class="center" id="t">⏳ جاري التأكيد...</h1>
<p class="center muted" id="m" style="line-height:1.8" data-state="/p/{esc(topup_id)}/state">نتأكد من عملية الدفع، لحظات بس</p>
{_back(bot_username)}
{PAY_SCRIPT}"""
    return page("جاري التأكيد", body, store)


# -- policies (draft: the owner reviews the wording) --------------------------------
TERMS = """
<h2>1. الخدمة</h2>
<p>يقدّم البوت شحن رصيد داخل محفظة العميل في البوت، ويُستخدم الرصيد لشراء المنتجات الرقمية المعروضة فيه
(مثل شحن الألعاب). الرصيد ليس نقداً ولا يمكن سحبه أو تحويله لحساب بنكي.</p>
<h2>2. الدفع</h2>
<p>يتم الدفع بالريال السعودي عبر بوابة الدفع EdfaPay (مدى، Apple Pay، فيزا، ماستركارد).
لا نطّلع على بيانات بطاقتك ولا نحفظها. يُضاف الرصيد تلقائياً بعد تأكيد البوابة لعملية الدفع.</p>
<h2>3. الفاتورة</h2>
<p>لكل فاتورة مدة صلاحية تظهر في صفحة الدفع. إذا انتهت المدة دون دفع تُلغى الفاتورة، ويمكنك إنشاء فاتورة جديدة من البوت.</p>
<h2>4. مسؤولية العميل</h2>
<ul>
<li>إدخال اسم ورقم جوال صحيحين.</li>
<li>التأكد من بيانات الطلب (مثل آيدي اللاعب) قبل الشراء من البوت؛ الطلبات المنفذة على بيانات خاطئة أدخلها العميل لا يمكن استرجاعها.</li>
<li>عدم استخدام بطاقة لا يملكها أو غير مصرّح له باستخدامها.</li>
</ul>
<h2>5. إساءة الاستخدام</h2>
<p>يحق لنا إيقاف الحساب أو تجميد الرصيد عند الاشتباه في احتيال أو استخدام بطاقة مسروقة أو مخالفة هذه الشروط،
مع إبلاغ الجهات المختصة عند الحاجة.</p>
<h2>6. البيانات</h2>
<p>نحفظ اسمك ورقم جوالك مشفّرين لتسهيل الدفعات القادمة وللرجوع إليها عند أي نزاع، ولا نشاركها إلا مع بوابة الدفع
لإتمام العملية أو عند طلب جهة رسمية.</p>
<h2>7. التعديل</h2>
<p>قد نعدّل هذه الشروط، ويسري التعديل على الفواتير الجديدة فقط.</p>
"""

REFUND = """
<h2>1. قبل استخدام الرصيد</h2>
<p>يمكنك طلب استرداد مبلغ الشحن خلال 48 ساعة من الدفع إذا لم يُستخدم أي جزء منه، بالتواصل مع الدعم من داخل البوت.
يُعاد المبلغ إلى نفس وسيلة الدفع، وقد يستغرق ظهوره من 5 إلى 14 يوم عمل حسب البنك.</p>
<h2>2. بعد استخدام الرصيد</h2>
<p>الرصيد المستخدم في شراء منتجات رقمية منفّذة غير قابل للاسترداد، لأن المنتج يُسلَّم فوراً.
إذا استُخدم جزء من الرصيد، لا يمكن استرداد الجزء المتبقي.</p>
<h2>3. الطلبات المرفوضة</h2>
<p>إذا رُفض طلب من المزوّد يعود مبلغه تلقائياً إلى محفظتك في البوت.</p>
<h2>4. خصم مبلغ دون شحن الرصيد</h2>
<p>إذا خُصم المبلغ من بطاقتك ولم يُشحن رصيدك خلال ساعة، تواصل مع الدعم وأرسل رقم العملية أو صورة الإيصال،
وسنراجعها ونشحن الرصيد أو نعيد المبلغ.</p>
<h2>5. العمليات المشبوهة</h2>
<p>لا يُسترد أي مبلغ عن طريق رصيد البوت في حالات الاحتيال أو الاعتراض على عملية سليمة، ويحق لنا خصم الرصيد
المقابل لأي مبلغ يُسترد عبر البنك.</p>
"""


PRIVACY = """
<h2>1. البيانات اللي نحفظها</h2>
<ul>
<li>بيانات حسابك في تيليجرام: الآيدي والاسم واسم المستخدم، وصورة الحساب إذا كانت ظاهرة للبوتات، وتنجلب لما ترسل /start.</li>
<li>بيانات طلباتك: اللعبة والباقة وآيدي اللاعب اللي تكتبه واسم اللاعب الظاهر، ومبلغ كل طلب ونتيجته.</li>
<li>محفظتك: الرصيد وكل حركة عليه، مثل الشحن والشراء والاسترجاع والتحويل.</li>
<li>بيانات الدفع: الاسم ورقم الجوال والبريد الإلكتروني اللي تكتبها في صفحة الدفع. بيانات بطاقتك تُدخل في صفحة بوابة الدفع، ولا نطّلع عليها ولا نحفظها.</li>
<li>استخدام الموقع: جلسات الدخول ونوع الجهاز والمتصفح، وسجل مختصر لعمليات الدخول والخروج والتحويل، والآيديات اللي تحفظها بنفسك.</li>
<li>بيانات تقنية: عنوان IP في سجلات الخادم، لحماية المتجر من الإساءة وتحديد عدد المحاولات.</li>
</ul>
<h2>2. ليش نستخدمها</h2>
<ul>
<li>تنفيذ طلباتك وإيصال الشحن للآيدي اللي تكتبه.</li>
<li>إدارة محفظتك وإصدار الإيصالات والتحقق منها.</li>
<li>تسجيل دخولك وحماية حسابك، مثل تنبيهك في البوت بكل دخول جديد.</li>
<li>منع الاحتيال وإساءة الاستخدام.</li>
<li>الرد عليك لما تتواصل مع الدعم.</li>
</ul>
<h2>3. مع من نشاركها</h2>
<ul>
<li>مزوّد الشحن: آيدي اللاعب والباقة فقط، لإتمام الشحن.</li>
<li>بوابة الدفع <bdi dir="ltr">EdfaPay</bdi>: بيانات الدفع، لإتمام العملية.</li>
<li>تيليجرام: لإرسال الرسائل والتنبيهات وأكواد الدخول لك.</li>
<li>مزوّدو الاستضافة وقاعدة البيانات اللي يعمل عليها المتجر.</li>
<li>الجهات الرسمية عند طلب نظامي.</li>
</ul>
<p>لا نبيع بياناتك ولا نستخدمها للإعلانات.</p>
<h2>4. حمايتها</h2>
<p>نشفّر بياناتك قبل حفظها في قاعدة البيانات، مثل الآيدي والاسم والرصيد وآيدي اللاعب وبيانات الدفع، ويتم الاتصال بالموقع بشكل مشفّر (HTTPS).
كود الدخول يوصلك في تيليجرام فقط، ولا يُحفظ كما هو.</p>
<h2>5. مدة الاحتفاظ</h2>
<ul>
<li>جلسة الدخول في الموقع تنتهي بعد 30 يوماً، أو متى ما سجّلت الخروج.</li>
<li>سجلات النشاط وسجل التحقق من الإيصالات تُحذف تلقائياً بعد مدة محددة.</li>
<li>الطلبات وحركات المحفظة نحتفظ بها ما دام حسابك موجوداً، للرجوع إليها عند أي نزاع ولأغراض المحاسبة.</li>
</ul>
<h2>6. ما يُحفظ على جهازك</h2>
<p>يحفظ الموقع ملف تعريف ارتباط (كوكي) لإبقائك مسجّلاً الدخول، ويحفظ في متصفحك محتوى السلة وخيار إخفاء الرصيد.
لا نستخدم ملفات تعريف ارتباط للإعلانات أو التتبع. ويحمّل الموقع خطوطه من خدمة <bdi dir="ltr">Google Fonts</bdi>.</p>
<h2>7. حقوقك</h2>
<ul>
<li>تشوف طلباتك وكشف حسابك والأجهزة الداخلة على حسابك من «حسابي» في الموقع.</li>
<li>تقدر تطلّع أي جهاز من صفحة «الأمان»، وتحذف آيدياتك المحفوظة من «آيدياتي المحفوظة».</li>
<li>تقدر تطلب حذف بياناتك من الدعم، ونحتفظ فقط بما يلزمنا نظاماً مثل سجلات المدفوعات.</li>
</ul>
<h2>8. التعديل</h2>
<p>قد نعدّل هذه السياسة، ونحدّث تاريخها أعلى الصفحة.</p>
"""


def policy_page(kind: str, store: str = "") -> str:
    title, text = {"terms": ("الشروط والأحكام", TERMS), "refund": ("سياسة الاسترداد", REFUND),
                   "privacy": ("سياسة الخصوصية", PRIVACY)}[kind]
    updated = PRIVACY_UPDATED if kind == "privacy" else POLICY_UPDATED
    body = (f"<h1>{title}</h1><div class=\"muted\">آخر تحديث: {updated}</div>"
            f"<div class=\"policy\">{text}</div>")
    return page(title, body, store)


def seconds_left(expires_at: datetime | None, now: datetime) -> int:
    if expires_at is None:
        return 0
    return max(0, int((expires_at - now).total_seconds()))
